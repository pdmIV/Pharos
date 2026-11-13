from contextlib import asynccontextmanager
from pathlib import Path
import logging
import time
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.config import ROOT, Settings
from app.database import database
from app.documents.storage import get_document, save_document
from app.models import AnalysisResult, ChangeEvent, Policy, PolicyVersion, Service
from app.providers.archive import SnapshotProvider
from app.schemas import AnalysisRecord, AnalysisRequest, DocumentImportRequest, DocumentImportResult, PolicyDocument, PolicyVersionMetadata, ReplayReport, ReplayRequest
from app.services.acquisition import DocumentAcquisition
from app.services.pipeline import analyze_report, replay
from app.services.settings import LLMSettingsUpdate, LLMSettingsView, SettingsStore, is_configured, origin


def create_app(settings: Settings | None = None, analysis_provider=None, settings_path: Path | None = None, document_acquisition=None) -> FastAPI:
    if settings is None and settings_path is None:
        settings_path = ROOT / "data" / "llm-settings.json"
    settings = settings or Settings()
    runtime_settings = SettingsStore(settings, settings_path)
    (ROOT / "data").mkdir(exist_ok=True)
    engine, sessions = database(settings.database_url)
    acquisition = document_acquisition or DocumentAcquisition()

    @asynccontextmanager
    async def lifespan(app):
        # Offline and idempotent: startup never reaches the network or an LLM.
        provider = SnapshotProvider()
        with sessions.begin() as db:
            for policy in provider.list_policies():
                for version in provider.list_versions(policy.policy_id):
                    save_document(db, provider.get_version(policy.policy_id, version.version_id))
        yield
        engine.dispose()

    app = FastAPI(title="Terms Observatory", version="0.1.0", lifespan=lifespan)
    app.state.sessions = sessions
    app.state.settings = settings
    app.state.settings_store = runtime_settings

    def session():
        with sessions.begin() as db:
            yield db

    def local_write(request: Request):
        supplied_origin = request.headers.get("origin")
        try:
            cross_origin = supplied_origin and origin(supplied_origin) != origin(str(request.url))
        except ValueError:
            cross_origin = True
        if request.headers.get("sec-fetch-site") == "cross-site" or cross_origin:
            raise HTTPException(403, "Make this change from the application's own page.")
        if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
            raise HTTPException(415, "Send requests as application/json.")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_, exc):
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": f"http_{exc.status_code}", "message": str(exc.detail)}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(_, exc):
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request", "message": "; ".join(e["msg"] for e in exc.errors())}})

    @app.exception_handler(LookupError)
    async def missing(_, exc):
        return JSONResponse(status_code=404, content={"error": {"code": "not_found", "message": str(exc)}})

    @app.exception_handler(ValueError)
    async def invalid(_, exc):
        return JSONResponse(status_code=400, content={"error": {"code": "invalid_operation", "message": str(exc)}})

    @app.exception_handler(Exception)
    async def unexpected(_, exc):
        logging.getLogger(__name__).exception("Unhandled API error")
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "The operation failed. Check the local backend log."}})

    @app.get("/api/health")
    def health():
        current = runtime_settings.snapshot()
        return {"status": "ok", "ai_enabled": current.ai_enabled, "ai_configured": is_configured(current), "model": current.llm_model or None, "mode": "local_research_prototype"}

    @app.get("/api/settings/llm", response_model=LLMSettingsView)
    def get_llm_settings(response: Response):
        response.headers["Cache-Control"] = "no-store"
        return runtime_settings.view()

    @app.post("/api/settings/llm", response_model=LLMSettingsView)
    def save_llm_settings(update: LLMSettingsUpdate, request: Request, response: Response):
        local_write(request)
        response.headers["Cache-Control"] = "no-store"
        return runtime_settings.save(update)

    @app.get("/api/services")
    def services(db=Depends(session)):
        return [{"id": s.id, "name": s.name} for s in db.scalars(select(Service).order_by(Service.name))]

    @app.get("/api/policies")
    def policies(db=Depends(session)):
        return [p.metadata_json for p in db.scalars(select(Policy).order_by(Policy.id))]

    @app.get("/api/archive/documents")
    def archive_documents():
        return acquisition.catalog()

    @app.post("/api/documents/import", response_model=DocumentImportResult, dependencies=[Depends(local_write)])
    def import_document(body: DocumentImportRequest, db=Depends(session)):
        return acquisition.import_document(db, body)

    @app.post("/api/policies/{policy_id}/refresh", response_model=DocumentImportResult, dependencies=[Depends(local_write)])
    def refresh_document(policy_id: str, db=Depends(session)):
        policy = db.get(Policy, policy_id)
        if not policy:
            raise LookupError("Policy not found.")
        metadata = policy.metadata_json
        if metadata.get("repository") == "https://github.com/OpenTermsArchive/genai-contrib-versions":
            body = DocumentImportRequest(source="archive", archive_path=metadata.get("document_path"))
        elif metadata.get("provenance") == "live_website":
            body = DocumentImportRequest(source="web", source_url=metadata.get("source_url"), service_name=metadata.get("service_name"), policy_type=metadata.get("policy_type"))
        else:
            raise ValueError("This source cannot be checked online. Add its policy URL instead.")
        return acquisition.import_document(db, body)

    @app.get("/api/policies/{policy_id}/versions", response_model=list[PolicyVersionMetadata])
    def versions(policy_id: str, db=Depends(session)):
        if not db.get(Policy, policy_id):
            raise LookupError("Policy not found.")
        rows = db.scalars(select(PolicyVersion).where(PolicyVersion.policy_id == policy_id))
        return sorted([PolicyVersionMetadata.model_validate(r.document) for r in rows], key=lambda v: v.timestamp.isoformat() if v.timestamp else "")

    @app.get("/api/policies/{policy_id}/versions/{version_id}", response_model=PolicyDocument)
    def document(policy_id: str, version_id: str, db=Depends(session)):
        return get_document(db, policy_id, version_id)

    @app.get("/api/policies/{policy_id}/changes", response_model=list[ReplayReport])
    def changes(policy_id: str, db=Depends(session)):
        if not db.get(Policy, policy_id):
            raise LookupError("Policy not found.")
        return [ReplayReport.model_validate(r.report) for r in db.scalars(select(ChangeEvent).where(ChangeEvent.policy_id == policy_id).order_by(ChangeEvent.created_at.desc()).limit(50))]

    @app.get("/api/changes", response_model=list[ReplayReport])
    def recent_changes(db=Depends(session)):
        return [ReplayReport.model_validate(r.report) for r in db.scalars(select(ChangeEvent).order_by(ChangeEvent.created_at.desc()).limit(50))]

    @app.post("/api/replay", response_model=ReplayReport)
    def run_replay(request: ReplayRequest, db=Depends(session)):
        return replay(db, request, runtime_settings.snapshot(), analysis_provider)

    @app.get("/api/replay/{replay_id}", response_model=ReplayReport)
    def get_replay(replay_id: str, db=Depends(session)):
        event = db.get(ChangeEvent, replay_id)
        if not event:
            raise LookupError("Replay report not found.")
        return ReplayReport.model_validate(event.report)

    @app.post("/api/analysis", response_model=ReplayReport)
    def run_analysis(request: AnalysisRequest, db=Depends(session)):
        event = db.get(ChangeEvent, request.replay_id)
        if not event:
            raise LookupError("Replay report not found.")
        started = time.perf_counter()
        report = analyze_report(db, ReplayReport.model_validate(event.report), runtime_settings.snapshot(), analysis_provider)
        report.latency_ms += round((time.perf_counter()-started)*1000, 2)
        event.report = report.model_dump(mode="json")
        return report

    @app.get("/api/analysis/{analysis_id}", response_model=AnalysisRecord)
    def get_analysis(analysis_id: str, db=Depends(session)):
        record = db.get(AnalysisResult, analysis_id)
        if not record:
            raise LookupError("Analysis not found.")
        return AnalysisRecord.model_validate(record.record)

    dist = ROOT / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()

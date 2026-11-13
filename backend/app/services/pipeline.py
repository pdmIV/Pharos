import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
import httpx
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.analysis.diff import DIFF_VERSION, clauses, compare
from app.analysis.interpreter import ADAPTER_VERSION, AnalysisProvider, ChatCompletionsProvider, PROMPT_VERSION, SYSTEM_PROMPT, ProviderRequestError, request_parameters
from app.analysis.validator import validate_evidence
from app.config import Settings
from app.documents.normalizer import NORMALIZER_VERSION
from app.documents.storage import get_document
from app.services.settings import is_configured
from app.models import AnalysisResult, ChangeEvent, ChangeItem as ChangeRow
from app.schemas import AnalysisRecord, Interpretation, PolicyMetadata, PolicyVersionMetadata, ReplayReport, ReplayRequest


def interpretation(db: Session, old, new, change, settings: Settings, provider: AnalysisProvider) -> AnalysisRecord:
    payload = {"policy": PolicyMetadata.model_validate(old.model_dump()).model_dump(mode="json"), "change_id": change.change_id, "change_type": change.change_type, "categories": [c.value for c in change.categories], "old": [{"side": "old", "version_id": old.version_id, "clause_id": cid, "quote": clauses(old)[cid]} for cid in change.old_clause_ids], "new": [{"side": "new", "version_id": new.version_id, "clause_id": cid, "quote": clauses(new)[cid]} for cid in change.new_clause_ids], "context": change.context}
    config = {"model": settings.llm_model, "endpoint": settings.llm_endpoint, "temperature": 0, "max_tokens": 3000, "prompt_version": PROMPT_VERSION, "normalizer_version": NORMALIZER_VERSION, "diff_version": DIFF_VERSION, "old_hash": old.content_hash, "new_hash": new.content_hash, "input_price": settings.llm_input_price_per_million, "output_price": settings.llm_output_price_per_million}
    inputs = {"payload": payload, "configuration": config, "system_prompt": SYSTEM_PROMPT, "output_schema": Interpretation.model_json_schema()}
    config["settings_revision"] = settings.llm_settings_revision
    config.pop("temperature")
    config.pop("max_tokens")
    config["request_parameters"] = request_parameters(settings)
    config["adapter_version"] = ADAPTER_VERSION
    key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    cached = db.scalar(select(AnalysisResult).where(AnalysisResult.cache_key == key))
    if cached:
        return AnalysisRecord.model_validate(cached.record)
    started = time.perf_counter()
    errors, attempts, usage = [], [], {}
    result = None
    status = "unavailable"
    failure_kind = None
    if len(json.dumps(payload)) > settings.llm_max_input_chars:
        errors.append("Changed excerpt exceeds the configured AI input budget; deterministic evidence remains available.")
        status = "skipped"
        failure_kind = "budget"
    else:
        for _ in range(2):
            raw = None
            try:
                raw = provider.analyze(payload, errors[-1] if errors else None)
                if not isinstance(raw, dict):
                    raise ValueError("LLM response must be a JSON object.")
                reported_usage = raw.get("usage") or {}
                if not isinstance(reported_usage, dict):
                    raise ValueError("LLM token usage must be a JSON object.")
                for name, value in reported_usage.items():
                    if isinstance(value, int) and value >= 0:
                        usage[name] = usage.get(name, 0) + value
                result = Interpretation.model_validate_json(raw["choices"][0]["message"]["content"])
                validate_evidence(result, change, old, new)
                attempts.append({"response": raw, "validation": "valid"})
                status = "valid"
                failure_kind = None
                break
            except (ValidationError, ValueError, KeyError, IndexError, TypeError, httpx.HTTPError) as exc:
                result = None
                # Do not persist exception URLs or headers that might contain secrets.
                failure_kind = "provider" if isinstance(exc, httpx.HTTPError) else "validation"
                if isinstance(exc, ProviderRequestError):
                    error = str(exc)
                elif isinstance(exc, httpx.TimeoutException):
                    error = "The AI provider request timed out. Try again or increase the configured request timeout."
                elif isinstance(exc, httpx.HTTPError):
                    error = "The AI provider connection failed. Check network connectivity and the configured endpoint."
                else:
                    error = str(exc)[:2000]
                errors.append(error)
                attempts.append({"response": raw, "validation": "invalid", "error": error})
                if isinstance(exc, ProviderRequestError) and not exc.retryable:
                    break
    cost = None
    if "prompt_tokens" in usage and "completion_tokens" in usage and settings.llm_input_price_per_million is not None and settings.llm_output_price_per_million is not None:
        cost = (usage["prompt_tokens"] * settings.llm_input_price_per_million + usage["completion_tokens"] * settings.llm_output_price_per_million) / 1_000_000
    record = AnalysisRecord(id=str(uuid.uuid4()), change_id=change.change_id, status=status, model=settings.llm_model, prompt_version=PROMPT_VERSION, timestamp=datetime.now(timezone.utc), latency_ms=round((time.perf_counter()-started)*1000, 2), usage=usage, estimated_cost_usd=cost, result=result, errors=errors, failure_kind=failure_kind)
    db.add(AnalysisResult(id=record.id, cache_key=key, policy_id=old.policy_id, record=record.model_dump(mode="json"), inputs=inputs, attempts=attempts))
    db.flush()
    return record


def analyze_report(db: Session, report: ReplayReport, settings: Settings, provider: AnalysisProvider | None = None) -> ReplayReport:
    # No-change short circuit happens before any configuration or provider call.
    if not report.changes:
        return report
    if not is_configured(settings):
        report.errors = ["AI interpretation is unavailable. Open Settings to enable AI and configure the model connection."]
        report.status = "partial"
        return report
    old = get_document(db, report.policy.policy_id, report.old_version.version_id)
    new = get_document(db, report.policy.policy_id, report.new_version.version_id)
    provider = provider or ChatCompletionsProvider(settings)
    report.analyses = []
    report.errors = []
    for change in report.changes[:settings.llm_max_changes]:
        record = interpretation(db, old, new, change, settings, provider)
        report.analyses.append(record)
        if record.failure_kind == "provider":
            report.errors.append(record.errors[-1])
            remaining = len(report.changes) - len(report.analyses)
            if remaining:
                report.errors.append(f"Stopped AI requests after a provider failure; {remaining} remaining change(s) retain their textual evidence.")
            break
    if len(report.changes) > settings.llm_max_changes:
        report.errors.append("AI change budget reached; additional textual changes remain available without interpretation.")
    if any(a.status != "valid" and a.failure_kind != "provider" for a in report.analyses):
        report.errors.append("Some interpretations failed validation or exceeded input limits. Inspect the original textual evidence.")
    report.status = "partial" if report.errors else "completed"
    return report


def replay(db: Session, request: ReplayRequest, settings: Settings, provider: AnalysisProvider | None = None) -> ReplayReport:
    started = time.perf_counter()
    old = get_document(db, request.policy_id, request.old_version_id)
    new = get_document(db, request.policy_id, request.new_version_id)
    if old.timestamp and new.timestamp and old.timestamp > new.timestamp:
        raise ValueError("The updated version must be newer than the previous version.")
    changes = compare(old, new)
    report = ReplayReport(id=str(uuid.uuid4()), status="completed", created_at=datetime.now(timezone.utc), policy=PolicyMetadata.model_validate(old.model_dump()), old_version=PolicyVersionMetadata.model_validate(old.model_dump()), new_version=PolicyVersionMetadata.model_validate(new.model_dump()), changes=changes, analyses=[], errors=[], latency_ms=0)
    if request.analysis_mode == "llm":
        report = analyze_report(db, report, settings, provider)
    report.latency_ms = round((time.perf_counter()-started)*1000, 2)
    db.add(ChangeEvent(id=report.id, policy_id=request.policy_id, report=report.model_dump(mode="json")))
    db.flush()
    for c in changes:
        db.add(ChangeRow(event_id=report.id, change_id=c.change_id, evidence=c.model_dump(mode="json")))
    return report

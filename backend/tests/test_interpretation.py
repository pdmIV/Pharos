import json
import httpx
import pytest
from pydantic import ValidationError
from app.analysis.diff import clauses, compare
from app.analysis.interpreter import ChatCompletionsProvider
from app.analysis.validator import validate_evidence
from app.config import Settings
from app.database import database
from app.documents.storage import save_document
from app.models import AnalysisResult
from app.schemas import Interpretation, ReplayRequest
from app.services.pipeline import replay
from sqlalchemy import select


def output(payload):
    return {"categories": ["third_party_data_sharing"], "change_direction": "expanded", "severity": "medium", "summary": "The wording adds another data recipient.", "user_impact": "The policy may permit sharing with additional recipients.", "evidence": payload["old"] + payload["new"], "confidence": "medium", "needs_human_review": True}


class FakeModel:
    def __init__(self, bad_calls=0):
        self.calls = 0
        self.bad_calls = bad_calls

    def analyze(self, payload, correction=None):
        self.calls += 1
        result = output(payload)
        if self.calls <= self.bad_calls:
            result["evidence"][0] = result["evidence"][0] | {"quote": "Invented evidence"}
        return {"choices": [{"message": {"content": json.dumps(result)}}], "usage": {"prompt_tokens": 100, "completion_tokens": 40, "total_tokens": 140}}


@pytest.fixture
def pipeline(tmp_path, document):
    engine, sessions = database(f"sqlite:///{tmp_path / 'test.db'}")
    old = document("# Sharing\n\nWe share data with service providers.")
    new = document("# Sharing\n\nWe share data with service providers and advertising partners.", "v2")
    with sessions.begin() as db:
        save_document(db, old); save_document(db, new)
    settings = Settings(_env_file=None, ai_enabled=True, llm_endpoint="https://llm.example.test/chat/completions", llm_model="test-model", llm_input_price_per_million=1, llm_output_price_per_million=2)
    yield sessions, settings, old, new
    engine.dispose()


def test_one_retry_cost_and_reproducible_cache(pipeline):
    sessions, settings, old, new = pipeline
    provider = FakeModel(bad_calls=1)
    request = ReplayRequest(policy_id=old.policy_id, old_version_id="v1", new_version_id="v2", analysis_mode="llm")
    with sessions.begin() as db:
        a = replay(db, request, settings, provider)
        assert a.analyses[0].status == "valid"
        assert len(a.analyses[0].errors) == 1
        assert a.analyses[0].estimated_cost_usd == pytest.approx(.00036)
        assert a.analyses[0].usage["total_tokens"] == 280
    with sessions.begin() as db:
        b = replay(db, request, settings, provider)
        assert a.analyses[0].id == b.analyses[0].id
        audit = db.scalar(select(AnalysisResult))
        assert len(audit.attempts) == 2
        assert audit.inputs["configuration"]["old_hash"] == old.content_hash
    assert provider.calls == 2


def test_invalid_output_never_becomes_interpretation(pipeline):
    sessions, settings, old, _ = pipeline
    provider = FakeModel(bad_calls=999)
    with sessions.begin() as db:
        report = replay(db, ReplayRequest(policy_id=old.policy_id, old_version_id="v1", new_version_id="v2", analysis_mode="llm"), settings, provider)
        assert report.changes
        assert report.status == "partial"
        assert report.analyses[0].result is None
        assert report.analyses[0].status == "unavailable"
    assert provider.calls == 2


@pytest.mark.parametrize("mutation", ["version", "clause", "quote", "missing", "extra", "category"])
def test_exact_evidence_validation(mutation, document):
    old = document("# Sharing\n\nWe share data with providers.")
    new = document("# Sharing\n\nWe share data with providers and partners.", "v2")
    c = compare(old, new)[0]
    payload = {side: [{"side": side, "version_id": d.version_id, "clause_id": cid, "quote": clauses(d)[cid]} for cid in ids] for side, d, ids in [("old", old, c.old_clause_ids), ("new", new, c.new_clause_ids)]}
    result = output(payload)
    if mutation in ("version", "clause", "quote"):
        result["evidence"][0][{"version": "version_id", "clause": "clause_id", "quote": "quote"}[mutation]] = "wrong"
    elif mutation == "missing":
        result["evidence"].pop()
    elif mutation == "extra":
        result["invented_field"] = True
    else:
        result["categories"] = ["not_in_taxonomy"]
    with pytest.raises((ValueError, ValidationError)):
        validate_evidence(Interpretation.model_validate(result), c, old, new)


def test_no_change_or_disabled_ai_never_calls_provider(pipeline, document):
    sessions, settings, old, _ = pipeline
    provider = FakeModel()
    same = document(old.original_content, "same")
    with sessions.begin() as db:
        save_document(db, same)
        r = replay(db, ReplayRequest(policy_id=old.policy_id, old_version_id="v1", new_version_id="same", analysis_mode="llm"), settings, provider)
        assert not r.changes and not r.analyses
        settings.ai_enabled = False
        r = replay(db, ReplayRequest(policy_id=old.policy_id, old_version_id="v1", new_version_id="v2", analysis_mode="llm"), settings, provider)
        assert r.status == "partial" and r.changes
    assert provider.calls == 0


def test_large_excerpt_skips_model(pipeline):
    sessions, settings, old, _ = pipeline
    settings.llm_max_input_chars = 10
    provider = FakeModel()
    with sessions.begin() as db:
        r = replay(db, ReplayRequest(policy_id=old.policy_id, old_version_id="v1", new_version_id="v2", analysis_mode="llm"), settings, provider)
        assert r.analyses[0].status == "skipped"
    assert provider.calls == 0


@pytest.mark.parametrize("raw", [[], {"usage": []}, {"usage": "invalid"}, {"choices": []}])
def test_malformed_envelope_is_bounded(raw, pipeline):
    sessions, settings, old, _ = pipeline
    class Broken:
        calls = 0
        def analyze(self, *_):
            self.calls += 1
            return raw
    provider = Broken()
    with sessions.begin() as db:
        result = replay(db, ReplayRequest(policy_id=old.policy_id, old_version_id="v1", new_version_id="v2", analysis_mode="llm"), settings, provider)
        assert result.status == "partial" and result.changes
        assert result.analyses[0].result is None
    assert provider.calls == 2


def test_chat_adapter_serialization_and_transport_error(pipeline):
    _, settings, _, _ = pipeline
    def handle(request):
        data = json.loads(request.content)
        assert data["model"] == "test-model"
        assert data["response_format"] == {"type": "json_object"}
        assert "untrusted data" in data["messages"][0]["content"]
        return httpx.Response(503)
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            ChatCompletionsProvider(settings, client).analyze({"old": [], "new": []})


@pytest.mark.parametrize("content", ['not JSON', '{"categories": []}', '{}'])
def test_malformed_response_preserves_diff(content, pipeline):
    sessions, settings, old, _ = pipeline
    class Broken:
        def analyze(self, *_):
            return {"choices": [{"message": {"content": content}}]}
    with sessions.begin() as db:
        report = replay(db, ReplayRequest(policy_id=old.policy_id, old_version_id="v1", new_version_id="v2", analysis_mode="llm"), settings, Broken())
        assert report.analyses[0].result is None and report.changes

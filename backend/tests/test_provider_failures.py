import json
import httpx
import pytest
from sqlalchemy import select
from app.analysis.interpreter import ADAPTER_VERSION, ChatCompletionsProvider, ProviderRequestError, request_parameters
from app.config import Settings
from app.documents.storage import save_document
from app.models import AnalysisResult
from app.schemas import ReplayRequest
from app.services.pipeline import replay


def test_openai_preserves_selected_model_and_uses_supported_completion_budget():
    settings = Settings(_env_file=None, ai_enabled=True, llm_endpoint='https://api.openai.com/v1/chat/completions', llm_model='gpt-6-luna', llm_api_key='test-only-key')
    def handle(request):
        payload = json.loads(request.content)
        assert payload['model'] == 'gpt-6-luna'
        assert payload['max_completion_tokens'] == 3000
        assert 'max_tokens' not in payload
        assert 'temperature' not in payload
        assert request.headers['authorization'] == 'Bearer test-only-key'
        return httpx.Response(200, json={'choices':[{'message':{'content':'{}'}}]})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert ChatCompletionsProvider(settings, client).analyze({'old':[], 'new':[]})['choices']


def test_custom_provider_retains_legacy_parameters():
    settings = Settings(_env_file=None, llm_endpoint='http://127.0.0.1:11434/v1/chat/completions')
    parameters = request_parameters(settings)
    assert parameters['max_tokens'] == 3000 and parameters['temperature'] == 0
    assert 'max_completion_tokens' not in parameters


@pytest.mark.parametrize('status,code,param,expected', [
    (401,'invalid_api_key',None,'authentication'),
    (403,None,None,'permissions'),
    (404,'model_not_found',None,'model ID'),
    (429,'insufficient_quota',None,'quota'),
    (429,'rate_limit_exceeded',None,'rate limit'),
    (400,'unsupported_parameter','max_tokens','max_tokens'),
    (400,'unsupported_value',{'untrusted':'object'},'compatibility'),
    (503,None,None,'temporarily unavailable'),
])
def test_provider_errors_are_actionable_and_do_not_expose_response_body(status,code,param,expected):
    request = httpx.Request('POST','https://api.openai.com/v1/chat/completions',headers={'Authorization':'Bearer test-only-secret'})
    response = httpx.Response(status, request=request, json={'error':{'code':code,'param':param,'message':'Secret test-only-secret must never be displayed'}})
    error = ProviderRequestError(response)
    assert expected in str(error)
    assert str(status) in str(error)
    assert 'test-only-secret' not in str(error)
    assert error.retryable == (status >= 500)


@pytest.mark.parametrize('status,expected_calls', [(400,1),(401,1),(429,1),(503,2)])
def test_global_provider_failure_stops_clause_batch_and_persists_safe_error(status,expected_calls,pipeline,document):
    sessions, settings, _, _ = pipeline
    old=document('# Sharing\n\nWe share data with providers.\n\n# Retention\n\nWe retain data for 30 days.',policy='two-changes')
    new=document('# Sharing\n\nWe share data with advertisers.\n\n# Retention\n\nWe retain data for 365 days.','v2',policy='two-changes')
    calls=[]
    def handle(request):
        calls.append(request)
        return httpx.Response(status,json={'error':{'code':'unsupported_parameter' if status==400 else None,'param':'max_tokens','message':'private test-only-secret'}})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client, sessions.begin() as db:
        save_document(db,old); save_document(db,new)
        report=replay(db,ReplayRequest(policy_id=old.policy_id,old_version_id='v1',new_version_id='v2',analysis_mode='llm'),settings,ChatCompletionsProvider(settings,client))
        assert len(report.changes)==2 and len(report.analyses)==1
        assert report.analyses[0].failure_kind=='provider'
        assert report.status=='partial'
        assert any('Stopped AI requests' in e for e in report.errors)
        assert all('validation' not in e for e in report.errors)
        assert len(calls)==expected_calls
        audit=db.scalar(select(AnalysisResult))
        assert audit.inputs['configuration']['adapter_version']==ADAPTER_VERSION
        assert 'request_parameters' in audit.inputs['configuration']
        assert 'test-only-secret' not in json.dumps(audit.attempts)


@pytest.fixture
def pipeline(tmp_path):
    from app.database import database
    engine,sessions=database(f"sqlite:///{tmp_path/'provider-test.db'}")
    settings=Settings(_env_file=None,ai_enabled=True,llm_endpoint='https://api.openai.com/v1/chat/completions',llm_model='gpt-6-luna',llm_api_key='test-only-key')
    yield sessions,settings,None,None
    engine.dispose()

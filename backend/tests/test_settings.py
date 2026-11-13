import json
import os
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.services.settings import LLMSettingsUpdate, OPENAI_ENDPOINT, SettingsStore


@pytest.fixture
def initial(tmp_path):
    return Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'settings-test.db'}", ai_enabled=False,
                    llm_endpoint=OPENAI_ENDPOINT, llm_model="", llm_api_key="")


def change(**overrides):
    return LLMSettingsUpdate(**({"enabled": True, "endpoint": OPENAI_ENDPOINT, "model": "configured-model", "api_key": "test-key-not-a-real-secret"} | overrides))


def test_key_is_never_returned_and_preferences_survive_restart(tmp_path, initial):
    path = tmp_path / 'llm-settings.json'
    with TestClient(create_app(initial, settings_path=path)) as client:
        assert client.get('/api/settings/llm').json()['api_key_configured'] is False
        saved = client.post('/api/settings/llm', json=change().model_dump(mode='json') | {'api_key':'test-key-not-a-real-secret'})
        assert saved.status_code == 200
        assert saved.headers['cache-control'] == 'no-store'
        assert saved.json() == {'enabled':True, 'endpoint':OPENAI_ENDPOINT, 'model':'configured-model', 'api_key_configured':True, 'ready':True}
        assert 'test-key-not-a-real-secret' not in saved.text
        assert 'test-key-not-a-real-secret' not in client.get('/api/settings/llm').text
        assert 'test-key-not-a-real-secret' not in client.get('/api/health').text
        assert client.get('/api/health').json()['model'] == 'configured-model'
    assert json.loads(path.read_text())['llm_api_key'] == 'test-key-not-a-real-secret'
    if os.name != 'nt':
        assert path.stat().st_mode & 0o777 == 0o600
    with TestClient(create_app(initial, settings_path=path)) as client:
        assert client.get('/api/health').json()['ai_configured'] is True
        assert client.get('/api/settings/llm').json()['model'] == 'configured-model'


def test_blank_preserves_key_and_removal_overrides_environment(tmp_path, initial):
    initial.llm_api_key = 'environment-key'
    store = SettingsStore(initial, tmp_path / 'settings.json')
    store.save(change(api_key=''))
    assert store.snapshot().llm_api_key == 'environment-key'
    store.save(change(api_key=None, clear_api_key=True, enabled=False))
    assert not store.view().api_key_configured
    assert not SettingsStore(initial, tmp_path / 'settings.json').snapshot().llm_api_key


def test_switching_origins_requires_explicit_new_key(tmp_path, initial):
    store = SettingsStore(initial, tmp_path / 'settings.json')
    store.save(change())
    with pytest.raises(ValueError, match='switching API origins'):
        store.save(change(endpoint='https://another.example/chat/completions', api_key=None))
    assert store.snapshot().llm_endpoint == OPENAI_ENDPOINT
    store.save(change(endpoint='https://another.example/chat/completions', api_key='different-test-key'))
    assert store.snapshot().llm_api_key == 'different-test-key'


@pytest.mark.parametrize('fields', [
    {'endpoint':'https://user:secret@example.test/chat'},
    {'endpoint':'http://remote.example/chat'},
    {'endpoint':'https://example.test/chat?api_key=secret'},
    {'model':'invalid model id'},
    {'model':'', 'enabled':True},
    {'clear_api_key':True},
])
def test_invalid_preferences_are_rejected(fields):
    with pytest.raises(ValueError):
        change(**fields)


def test_openai_requires_key_but_local_provider_may_be_keyless(initial):
    store = SettingsStore(initial, None)
    with pytest.raises(ValueError, match='OpenAI API key'):
        store.save(change(api_key=None))
    assert store.save(change(api_key=None, endpoint='http://127.0.0.1:11434/v1/chat/completions')).ready


def test_failed_atomic_write_leaves_current_and_saved_configuration_intact(monkeypatch, tmp_path, initial):
    path = tmp_path / 'settings.json'
    store = SettingsStore(initial, path)
    store.save(change())
    previous = path.read_bytes()
    def denied(*args):
        raise OSError('test disk failure')
    monkeypatch.setattr('app.services.settings.os.replace', denied)
    with pytest.raises(ValueError, match='could not be saved'):
        store.save(change(model='different-model', api_key='replacement-test-key'))
    assert path.read_bytes() == previous
    assert store.view().model == 'configured-model'
    assert list(tmp_path.glob('.llm-settings-*.tmp')) == []


def test_cross_site_writes_are_rejected(initial):
    with TestClient(create_app(initial)) as client:
        payload = {'enabled':False, 'endpoint':OPENAI_ENDPOINT, 'model':'test'}
        for headers in [{'Origin':'https://unrelated.example'}, {'Sec-Fetch-Site':'cross-site'}, {'Origin':'http://testserver:9999'}]:
            assert client.post('/api/settings/llm', json=payload, headers=headers).status_code == 403
        assert client.post('/api/settings/llm', json=payload, headers={'Origin':'http://testserver'}).status_code == 200


def test_updated_model_drives_analysis_and_rotation_avoids_failed_cache(monkeypatch, tmp_path, initial):
    observed = []
    class Provider:
        def __init__(self, settings):
            observed.append(settings)
        def analyze(self, payload, correction=None):
            result = {'categories':[], 'change_direction':'ambiguous', 'severity':'informational', 'summary':'Review the changed text.', 'user_impact':'Human assessment is needed.', 'evidence':payload['old'] + payload['new'], 'confidence':'low', 'needs_human_review':True}
            return {'choices':[{'message':{'content':json.dumps(result)}}]}
    monkeypatch.setattr('app.services.pipeline.ChatCompletionsProvider', Provider)
    with TestClient(create_app(initial, settings_path=tmp_path / 'settings.json')) as client:
        versions = client.get('/api/policies/copilot-privacy/versions').json()
        replay = client.post('/api/replay', json={'policy_id':'copilot-privacy', 'old_version_id':versions[0]['version_id'], 'new_version_id':versions[1]['version_id']}).json()
        payload = {'enabled':True, 'endpoint':OPENAI_ENDPOINT, 'model':'new-model', 'api_key':'test-key-one'}
        assert client.post('/api/settings/llm', json=payload).status_code == 200
        first = client.post('/api/analysis', json={'replay_id':replay['id']}).json()
        assert first['analyses'][0]['model'] == 'new-model'
        assert observed[-1].llm_api_key == 'test-key-one'
        assert client.post('/api/settings/llm', json=payload | {'api_key':'test-key-two'}).status_code == 200
        second = client.post('/api/analysis', json={'replay_id':replay['id']}).json()
        assert first['analyses'][0]['id'] != second['analyses'][0]['id']
        assert observed[-1].llm_api_key == 'test-key-two'
        assert 'test-key-' not in json.dumps(second)


def test_loading_invalid_settings_does_not_disclose_file_content(tmp_path, initial):
    path = tmp_path / 'settings.json'
    path.write_text('invalid-json-secret-data')
    with pytest.raises(ValueError) as error:
        SettingsStore(initial, path)
    assert 'secret-data' not in str(error.value)

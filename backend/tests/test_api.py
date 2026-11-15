from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.database import database
from app.documents.storage import get_document, save_document
from app.models import PolicyVersion
import pytest
from sqlalchemy import select
import json


def test_real_replay_end_to_end_and_restart(tmp_path):
    settings = Settings(_env_file=None, seed_examples=False, database_url=f"sqlite:///{tmp_path / 'api.db'}", ai_enabled=False)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get('/api/health').json()['ai_enabled'] is False
        assert len(client.get('/api/services').json()) == 2
        policies = client.get('/api/policies').json()
        assert len(policies) == 3
        p = 'claude-terms'
        versions = client.get(f'/api/policies/{p}/versions').json()
        request = {'policy_id': p, 'old_version_id': versions[0]['version_id'], 'new_version_id': versions[1]['version_id']}
        response = client.post('/api/replay', json=request)
        assert response.status_code == 200, response.text
        report = response.json()
        assert report['changes'] and not report['analyses']
        assert any('Our use of Materials.' in (c['new_text'] or '') for c in report['changes'])
        assert client.get('/api/replay/' + report['id']).json() == report
        assert client.get(f'/api/policies/{p}/changes').json()[0]['id'] == report['id']
        document = client.get(f'/api/policies/{p}/versions/' + versions[0]['version_id']).json()
        assert document['original_content'] and document['sections']
        assert client.post('/api/analysis', json={'replay_id':report['id']}).json()['status'] == 'partial'
        assert client.get('/api/analysis/missing').status_code == 404
        bad = client.post('/api/replay', json=request | {'new_version_id':request['old_version_id']})
        assert bad.status_code == 422 and bad.json()['error']['message']
        assert client.post('/api/replay', json=request | {'old_version_id':'missing'}).status_code == 404
        assert client.post('/api/replay', json=request | {'old_version_id':request['new_version_id'], 'new_version_id':request['old_version_id']}).status_code == 400
        assert client.get('/api/policies/missing/versions').status_code == 404
    with TestClient(create_app(settings)) as client:
        assert client.get('/api/replay/' + report['id']).status_code == 200
        assert len(client.get(f'/api/policies/{p}/versions').json()) == len(versions)


def test_immutable_storage_keeps_identical_versions(tmp_path, document):
    engine, sessions = database(f"sqlite:///{tmp_path / 'store.db'}")
    old = document('Hello policy')
    with sessions.begin() as db:
        save_document(db, old)
        save_document(db, old)
        assert len(list(db.scalars(select(PolicyVersion)))) == 1
        changed = document('Different policy')
        with pytest.raises(ValueError, match='Immutable'):
            save_document(db, changed)
        assert get_document(db, old.policy_id, old.version_id).original_content == 'Hello policy'
    engine.dispose()


def test_api_validated_model_interpretation_and_audit_retrieval(tmp_path):
    settings = Settings(_env_file=None, seed_examples=False, database_url=f"sqlite:///{tmp_path / 'llm-api.db'}", ai_enabled=True, llm_endpoint="https://model.example.test/chat/completions", llm_model="controlled-model")
    class Model:
        calls = 0
        def analyze(self, payload, correction=None):
            self.calls += 1
            result = {"categories": [], "change_direction": "ambiguous", "severity": "informational", "summary": "The wording has changed; review the exact clauses.", "user_impact": "Implications need human assessment.", "evidence": payload['old'] + payload['new'], "confidence": "low", "needs_human_review": True}
            return {"choices": [{"message": {"content": json.dumps(result)}}]}
    provider = Model()
    with TestClient(create_app(settings, provider)) as client:
        versions = client.get('/api/policies/copilot-privacy/versions').json()
        report = client.post('/api/replay', json={'policy_id':'copilot-privacy', 'old_version_id':versions[0]['version_id'], 'new_version_id':versions[1]['version_id']}).json()
        interpreted = client.post('/api/analysis', json={'replay_id':report['id']})
        assert interpreted.status_code == 200
        data = interpreted.json()
        assert data['analyses'][0]['status'] == 'valid'
        analysis_id = data['analyses'][0]['id']
        assert client.get('/api/analysis/' + analysis_id).json()['model'] == 'controlled-model'
        calls = provider.calls
        assert client.post('/api/analysis', json={'replay_id':report['id']}).status_code == 200
        assert provider.calls == calls

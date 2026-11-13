import socket

import httpx
import pytest
from sqlalchemy import func, select

from app.database import database
from app.documents.normalizer import normalize
from app.documents.storage import save_document
from app.models import Policy, PolicyVersion
from app.schemas import DocumentImportRequest, PolicyMetadata, PolicyVersionMetadata
from app.services.acquisition import COLLECTIONS_URL, DocumentAcquisition, github_repository

GENAI = {'id': 'genai-contrib', 'name': 'Generative AI Contrib', 'versions': 'https://github.com/OpenTermsArchive/genai-contrib-versions'}
CONTRIB = {'id': 'contrib', 'name': 'Contrib', 'versions': 'https://github.com/OpenTermsArchive/contrib-versions'}


@pytest.fixture
def sessions(tmp_path):
    engine, factory = database(f"sqlite:///{tmp_path / 'acquisition.db'}")
    yield factory
    engine.dispose()


def archive_client(fail_latest=False, collections=None, fail_collection=None):
    def handle(request):
        path = request.url.path
        if str(request.url) == COLLECTIONS_URL:
            return httpx.Response(200, json=collections if collections is not None else [GENAI])
        if fail_collection and f'/{fail_collection}-versions/' in path:
            return httpx.Response(503)
        if '/git/trees/' in path:
            return httpx.Response(200, json={'tree': [
                {'path': 'Example/Privacy Policy.md', 'type': 'blob'},
                {'path': 'README.md', 'type': 'blob'},
            ], 'truncated': False})
        if path.endswith('/commits'):
            assert request.url.params['path'] == 'Example/Privacy Policy.md'
            return httpx.Response(200, json=[{'sha': c * 40, 'commit': {'committer': {'date': date}}} for c, date in [('b', '2025-02-01T00:00:00Z'), ('a', '2025-01-01T00:00:00Z')]])
        if fail_latest and 'b' * 40 in path:
            return httpx.Response(503)
        return httpx.Response(200, text='# Privacy\n\nWe keep your data for ' + ('365' if 'b' * 40 in path else '30') + ' days.')
    return httpx.Client(transport=httpx.MockTransport(handle))


def test_archive_catalog_import_and_repeat_are_persistent(sessions):
    with archive_client() as client:
        acquisition = DocumentAcquisition(client)
        catalog = acquisition.catalog()
        assert catalog['errors'] == []
        assert catalog['documents'] == [{'path': 'Example/Privacy Policy.md', 'service_name': 'Example', 'policy_type': 'Privacy Policy', 'collection_id': 'genai-contrib', 'collection_name': 'Generative AI Contrib'}]
        request = DocumentImportRequest(source='archive', archive_path='Example/Privacy Policy.md')
        with sessions.begin() as db:
            result = acquisition.import_document(db, request)
            assert result.added_versions == result.total_versions == 2
            assert result.policy.provenance == 'real_archive'
        with sessions.begin() as db:
            repeated = acquisition.import_document(db, request)
            assert repeated.added_versions == 0 and repeated.total_versions == 2
            rows = list(db.scalars(select(PolicyVersion)))
            assert {r.document['timestamp'] for r in rows} == {'2025-01-01T00:00:00Z', '2025-02-01T00:00:00Z'}
            assert all(r.original_content and r.document['raw_url'] for r in rows)


def test_failed_archive_batch_leaves_no_partial_import(sessions):
    with archive_client(fail_latest=True) as client, sessions.begin() as db:
        with pytest.raises(ValueError, match='could not return'):
            DocumentAcquisition(client).import_document(db, DocumentImportRequest(source='archive', archive_path='Example/Privacy Policy.md'))
        assert db.scalar(select(func.count()).select_from(Policy)) == 0
        assert db.scalar(select(func.count()).select_from(PolicyVersion)) == 0


def test_import_requires_catalog_path(sessions):
    with archive_client() as client, sessions.begin() as db:
        with pytest.raises(ValueError, match='available archive'):
            DocumentAcquisition(client).import_document(db, DocumentImportRequest(source='archive', archive_path='../secrets.md'))


def test_archive_reuses_an_existing_policy_identity(sessions):
    metadata = PolicyMetadata(policy_id='already-saved', service_name='Example', policy_type='Privacy Policy', repository='https://github.com/OpenTermsArchive/genai-contrib-versions', document_path='Example/Privacy Policy.md')
    with sessions.begin() as db:
        save_document(db, normalize('# Privacy\n\nEarlier policy wording.', metadata, PolicyVersionMetadata(policy_id=metadata.policy_id, version_id='older')))
    with archive_client() as client, sessions.begin() as db:
        result = DocumentAcquisition(client).import_document(db, DocumentImportRequest(source='archive', archive_path=metadata.document_path))
        assert result.policy.policy_id == metadata.policy_id
        assert result.total_versions == 3
        assert db.scalar(select(func.count()).select_from(Policy)) == 1


def test_registry_handles_rate_limits_and_invalid_responses():
    for status, payload, message in [(429, {}, 'request limit'), (200, {}, 'unreadable collection'), (200, [{'id': 'invalid/id', 'name': 'Invalid'}], 'invalid collection')]:
        with httpx.Client(transport=httpx.MockTransport(lambda _, s=status, p=payload: httpx.Response(s, json=p))) as client:
            with pytest.raises(ValueError, match=message):
                DocumentAcquisition(client).catalog()


def test_all_collections_are_listed_even_when_one_is_unavailable():
    with archive_client(collections=[GENAI, CONTRIB], fail_collection='contrib') as client:
        result = DocumentAcquisition(client).catalog()
        assert {c['id'] for c in result['collections']} == {'genai-contrib', 'contrib'}
        assert [d['collection_id'] for d in result['documents']] == ['genai-contrib']
        assert result['errors'][0]['collection_id'] == 'contrib'


def test_same_path_in_different_collections_imports_as_distinct_policies(sessions):
    with archive_client(collections=[GENAI, CONTRIB]) as client:
        acquisition = DocumentAcquisition(client)
        assert len(acquisition.catalog()['documents']) == 2
        with sessions.begin() as db:
            first = acquisition.import_document(db, DocumentImportRequest(source='archive', collection_id='genai-contrib', archive_path='Example/Privacy Policy.md'))
            second = acquisition.import_document(db, DocumentImportRequest(source='archive', collection_id='contrib', archive_path='Example/Privacy Policy.md'))
            assert first.policy.policy_id != second.policy.policy_id
            assert first.policy.repository == GENAI['versions']
            assert second.policy.repository == CONTRIB['versions']
            assert second.policy.collection_id == 'contrib'
            assert db.scalar(select(func.count()).select_from(Policy)) == 2
            assert db.scalar(select(func.count()).select_from(PolicyVersion)) == 4
            versions = list(db.scalars(select(PolicyVersion).where(PolicyVersion.policy_id == second.policy.policy_id)))
            assert all('/contrib-versions/' in v.document['raw_url'] for v in versions)
            refreshed = acquisition.refresh_document(db, second.policy.policy_id)
            assert refreshed.policy.policy_id == second.policy.policy_id
            assert refreshed.policy.collection_id == 'contrib'
            assert refreshed.added_versions == 0 and refreshed.total_versions == 2
        assert acquisition.collection_for_repository(second.policy.repository)['id'] == 'contrib'
        assert [d['collection_id'] for d in acquisition.catalog('contrib')['documents']] == ['contrib']


def test_unknown_collection_cannot_select_an_arbitrary_repository(sessions):
    with archive_client() as client, sessions.begin() as db:
        with pytest.raises(ValueError, match='Choose a collection'):
            DocumentAcquisition(client).import_document(db, DocumentImportRequest(source='archive', collection_id='unlisted', archive_path='Example/Privacy Policy.md'))
        with pytest.raises(ValueError, match='not in Open Terms Archive'):
            DocumentAcquisition(client).collection_for_repository('https://github.com/Untrusted/policies')


@pytest.mark.parametrize('repository', ['http://github.com/Org/repo', 'https://github.com.evil.test/Org/repo', 'https://user@github.com/Org/repo', 'https://github.com/Org/repo/../../secret', 'https://github.com/Org/repo?override=x'])
def test_repository_must_be_a_github_repository_root(repository):
    with pytest.raises(ValueError):
        github_repository(repository)


def test_truncated_tree_walks_service_directories_instead_of_omitting_documents():
    calls = []
    def handle(request):
        calls.append(str(request.url))
        if str(request.url) == COLLECTIONS_URL:
            return httpx.Response(200, json=[GENAI])
        if 'recursive' in request.url.params:
            return httpx.Response(200, json={'tree': [], 'truncated': True})
        if request.url.path.endswith('/HEAD'):
            return httpx.Response(200, json={'tree': [{'type': 'tree', 'path': 'Example', 'sha': 'c' * 40}], 'truncated': False})
        return httpx.Response(200, json={'tree': [{'type': 'blob', 'path': 'Privacy Policy.md'}], 'truncated': False})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = DocumentAcquisition(client).catalog()
        assert result['errors'] == []
        assert result['documents'][0]['path'] == 'Example/Privacy Policy.md'
        assert len(calls) == 4


def test_catalog_caches_successes_and_retries_failed_collections():
    calls = []
    failing = {'value': True}
    def handle(request):
        calls.append(str(request.url))
        if str(request.url) == COLLECTIONS_URL:
            return httpx.Response(200, json=[GENAI, CONTRIB])
        if 'contrib-versions' in request.url.path and 'genai-contrib' not in request.url.path and failing['value']:
            return httpx.Response(503)
        return httpx.Response(200, json={'tree': [{'type':'blob', 'path':'Example/Privacy Policy.md'}], 'truncated':False})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        acquisition = DocumentAcquisition(client)
        assert len(acquisition.catalog()['errors']) == 1
        failing['value'] = False
        assert len(acquisition.catalog()['documents']) == 2
        assert calls.count(COLLECTIONS_URL) == 1
        assert sum('genai-contrib-versions/git/trees' in url for url in calls) == 1


def test_unsupported_collection_is_explicit_without_fetching_its_url():
    calls = []
    def handle(request):
        calls.append(str(request.url))
        return httpx.Response(200, json=[{'id':'other', 'name':'Other', 'versions':'https://private.example/repository'}])
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = DocumentAcquisition(client).catalog()
        assert result['collections'][0]['supported'] is False
        assert result['errors'][0]['collection_id'] == 'other'
        assert calls == [COLLECTIONS_URL]


def test_live_policy_refresh_deduplicates_and_preserves_old_versions(sessions, monkeypatch):
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', 443))])
    state = {'days': 30, 'wrapper': 'main'}
    def handle(_):
        text = f'We keep your personal data for {state["days"]} days. ' * 12
        return httpx.Response(200, text=f'<html><{state["wrapper"]}><h1>Privacy Policy</h1><p>{text}</p></{state["wrapper"]}></html>', headers={'content-type': 'text/html'})
    request = DocumentImportRequest(source='web', source_url='https://example.test/privacy', service_name='Example')
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        acquisition = DocumentAcquisition(client)
        with sessions.begin() as db:
            first = acquisition.import_document(db, request)
            assert first.total_versions == 1 and 'Check this source again' in first.message
        state['wrapper'] = 'article'
        with sessions.begin() as db:
            assert acquisition.import_document(db, request).added_versions == 0
        state['days'] = 365
        with sessions.begin() as db:
            result = acquisition.import_document(db, request)
            assert result.total_versions == 2 and result.added_versions == 1


def test_live_private_url_never_makes_request(sessions, monkeypatch):
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 443))])
    def unexpected(_):
        pytest.fail('A private URL must never be fetched')
    with httpx.Client(transport=httpx.MockTransport(unexpected)) as client, sessions.begin() as db:
        with pytest.raises(ValueError, match='public'):
            DocumentAcquisition(client).import_document(db, DocumentImportRequest(source='web', source_url='https://localhost/privacy', service_name='Local'))


def test_request_validation():
    for values in [dict(source='web'), dict(source='archive'), dict(source='archive', archive_path='Example/Privacy.md', version_limit=11), dict(source='web', source_url='https://example.test', service_name='   ')]:
        with pytest.raises(ValueError):
            DocumentImportRequest(**values)

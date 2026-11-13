"""Explicit, bounded document acquisition. Never invoked on startup."""
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath
from urllib.parse import quote, urlsplit

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.documents.normalizer import normalize
from app.documents.storage import save_document
from app.models import Policy, PolicyVersion
from app.providers.live_web import LiveWebsiteProvider
from app.schemas import DocumentImportRequest, DocumentImportResult, PolicyMetadata, PolicyVersionMetadata

REPOSITORY = "OpenTermsArchive/genai-contrib-versions"
REPOSITORY_URL = f"https://github.com/{REPOSITORY}"
API_URL = f"https://api.github.com/repos/{REPOSITORY}"
COLLECTIONS_URL = "https://opentermsarchive.org/collections.json"
CACHE_SECONDS = 300


def github_repository(url: str) -> str:
    """Only GitHub repository roots from OTA's registry become fetch targets."""
    parts = urlsplit(url)
    path = parts.path.rstrip('/').removesuffix('.git')
    if parts.scheme != 'https' or parts.netloc.lower() != 'github.com' or parts.query or parts.fragment or not re.fullmatch(r'/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', path):
        raise ValueError("This collection does not provide a supported GitHub versions repository.")
    if any(part in ('.', '..') for part in path.split('/')[1:]):
        raise ValueError("Invalid archive repository.")
    return path.lstrip('/')


class DocumentAcquisition:
    def __init__(self, client: httpx.Client | None = None):
        self.client = client
        self._collections = None
        self._collections_at = 0.0
        self._catalogs = {}

    def _read(self, url: str, *, limit: int = 2_000_000) -> bytes:
        client = self.client or httpx.Client(timeout=20, follow_redirects=False, trust_env=False)
        try:
            with client.stream("GET", url, headers={"User-Agent": "Pharos-research/0.1"}, timeout=20, follow_redirects=False) as response:
                if response.status_code in (403, 429):
                    raise ValueError("The archive request limit was reached. Try again later, or add a policy by URL.")
                if response.status_code != 200:
                    raise ValueError("The archive could not return this document. Try again or choose another document.")
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > limit:
                        raise ValueError("The archive response is too large to import.")
                    chunks.append(chunk)
                return b"".join(chunks)
        except httpx.HTTPError as exc:
            raise ValueError("Could not reach the archive. Check your connection and try again.") from exc
        finally:
            if self.client is None:
                client.close()

    def _json(self, url: str, *, limit: int = 2_000_000):
        try:
            return json.loads(self._read(url, limit=limit))
        except (ValueError, UnicodeError) as exc:
            # Preserve our actionable retrieval errors, but not malformed responses.
            if not isinstance(exc, (json.JSONDecodeError, UnicodeError)):
                raise
            raise ValueError("The archive returned an unreadable response. Try again later.") from exc

    def collections(self) -> list[dict]:
        if self._collections is not None and time.monotonic() - self._collections_at < CACHE_SECONDS:
            return self._collections
        rows = self._json(COLLECTIONS_URL)
        if not isinstance(rows, list) or not rows:
            raise ValueError("The archive returned an unreadable collection list. Try again later.")
        collections = []
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]*', row['id']) or not isinstance(row.get('name'), str) or not row['name'].strip() or row['id'] in seen:
                raise ValueError("The archive returned an invalid collection list.")
            seen.add(row['id'])
            repository = row.get('versions')
            supported = True
            try:
                if not isinstance(repository, str):
                    raise ValueError('Missing versions repository')
                repository = f"https://github.com/{github_repository(repository)}"
            except ValueError:
                supported = False
            collections.append({'id': row['id'], 'name': row['name'], 'repository': repository if supported else None, 'supported': supported})
        self._collections = sorted(collections, key=lambda c: c['name'].casefold())
        self._collections_at = time.monotonic()
        return self._collections

    def collection(self, collection_id: str) -> dict:
        result = next((c for c in self.collections() if c['id'] == collection_id), None)
        if result is None:
            raise ValueError("Choose a collection from the available archive list.")
        if not result['supported']:
            raise ValueError("This collection does not provide a supported GitHub versions repository.")
        return result

    def collection_for_repository(self, repository: str) -> dict:
        canonical = f"https://github.com/{github_repository(repository)}"
        result = next((c for c in self.collections() if c['repository'] and c['repository'].casefold() == canonical.casefold()), None)
        if result is None:
            raise ValueError("This policy's repository is not in Open Terms Archive's collection list.")
        return result

    def _tree(self, url: str) -> dict:
        result = self._json(url, limit=8_000_000)
        if not isinstance(result, dict) or not isinstance(result.get('tree'), list):
            raise ValueError("The archive document list is incomplete. Try again later.")
        if any(not isinstance(entry, dict) or not isinstance(entry.get('path'), str) for entry in result['tree']):
            raise ValueError("The archive returned an unreadable document list.")
        return result

    def _collection_documents(self, collection: dict) -> list[dict]:
        if not collection['supported']:
            raise ValueError("This collection does not provide a supported GitHub versions repository.")
        repository = github_repository(collection['repository'])
        cached = self._catalogs.get(repository)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return [dict(d, collection_id=collection['id'], collection_name=collection['name']) for d in cached[1]]
        api_url = f"https://api.github.com/repos/{repository}"
        tree = self._tree(f"{api_url}/git/trees/HEAD?recursive=1")
        if tree.get('truncated'):
            # Large repositories can exceed GitHub's recursive-tree limit.
            # Walk the root and each service directory instead of omitting terms.
            root = self._tree(f"{api_url}/git/trees/HEAD")
            if root.get('truncated'):
                raise ValueError("The archive document list is incomplete. Try again later.")
            entries = []
            for entry in root['tree']:
                path, sha = entry.get('path', ''), entry.get('sha', '')
                if entry.get('type') != 'tree' or path.startswith('.'):
                    continue
                if not isinstance(sha, str) or not re.fullmatch(r'[a-f0-9]{40}', sha):
                    raise ValueError("The archive returned an invalid directory identifier.")
                subtree = self._tree(f"{api_url}/git/trees/{sha}")
                if subtree.get('truncated'):
                    raise ValueError("The archive document list is incomplete. Try again later.")
                entries.extend(dict(child, path=f"{path}/{child.get('path', '')}") for child in subtree['tree'])
            tree = {'tree': entries}
        documents = []
        for entry in tree["tree"]:
            if not isinstance(entry, dict):
                raise ValueError("The archive returned an unreadable document list.")
            path = entry.get("path", "")
            if not isinstance(path, str):
                raise ValueError("The archive returned an invalid document path.")
            parts = PurePosixPath(path).parts
            if entry.get("type") == "blob" and len(parts) == 2 and path.endswith(".md") and not path.startswith("."):
                documents.append({"path": path, "service_name": parts[0], "policy_type": parts[1][:-3]})
        documents.sort(key=lambda d: (d['service_name'].casefold(), d['policy_type'].casefold()))
        self._catalogs[repository] = (time.monotonic(), documents)
        return [dict(d, collection_id=collection['id'], collection_name=collection['name']) for d in documents]

    def catalog(self, collection_id: str | None = None) -> dict:
        collections = self.collections()
        selected = [self.collection(collection_id)] if collection_id else collections
        def load(collection):
            try:
                return self._collection_documents(collection), None
            except ValueError as exc:
                return [], {'collection_id': collection['id'], 'collection_name': collection['name'], 'message': str(exc)}
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(load, selected))
        documents = [d for batch, _ in results for d in batch]
        documents.sort(key=lambda d: (d['service_name'].casefold(), d['policy_type'].casefold(), d['collection_name'].casefold()))
        return {'collections': collections, 'documents': documents, 'errors': [error for _, error in results if error]}

    def refresh_document(self, db: Session, policy_id: str) -> DocumentImportResult:
        policy = db.get(Policy, policy_id)
        if not policy:
            raise LookupError("Policy not found.")
        metadata = policy.metadata_json
        if metadata.get('repository') and metadata.get('document_path'):
            collection = self.collection_for_repository(metadata['repository'])
            request = DocumentImportRequest(source='archive', collection_id=collection['id'], archive_path=metadata['document_path'])
        elif metadata.get('provenance') == 'live_website':
            request = DocumentImportRequest(source='web', source_url=metadata.get('source_url'), service_name=metadata.get('service_name'), policy_type=metadata.get('policy_type'))
        else:
            raise ValueError("This source cannot be checked online. Add its policy URL instead.")
        return self.import_document(db, request)

    def import_document(self, db: Session, request: DocumentImportRequest) -> DocumentImportResult:
        if request.source == "archive":
            collection = self.collection(request.collection_id)
            repository = github_repository(collection['repository'])
            repository_url = collection['repository']
            api_url = f"https://api.github.com/repos/{repository}"
            match = next((d for d in self._collection_documents(collection) if d["path"] == request.archive_path), None)
            if match is None:
                raise ValueError("Choose a document from the available archive list.")
            identity = match['path'] if repository_url == REPOSITORY_URL else f"{repository_url}:{match['path']}"
            policy_id = "archive-" + hashlib.sha256(identity.encode()).hexdigest()[:24]
            # Reuse the bundled policy identity when the same archive is selected.
            existing = next((p for p in db.scalars(select(Policy)) if p.metadata_json.get("repository") == repository_url and p.metadata_json.get("document_path") == match["path"]), None)
            metadata = PolicyMetadata.model_validate(existing.metadata_json) if existing else PolicyMetadata(policy_id=policy_id, service_name=match["service_name"], policy_type=match["policy_type"], repository=repository_url, document_path=match["path"], provenance="real_archive")
            metadata.collection_id = collection['id']
            metadata.collection_name = collection['name']
            commits = self._json(f"{api_url}/commits?path={quote(match['path'], safe='')}&per_page={request.version_limit}")
            if not isinstance(commits, list) or not commits:
                raise ValueError("No historical versions were found for this document.")
            documents = []
            for commit in reversed(commits):
                if not isinstance(commit, dict):
                    raise ValueError("The archive returned an unreadable version list.")
                sha = commit.get("sha", "")
                if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
                    raise ValueError("The archive returned an invalid version identifier.")
                try:
                    timestamp = commit["commit"]["committer"]["date"]
                except (KeyError, TypeError) as exc:
                    raise ValueError("The archive did not provide a capture date for this version.") from exc
                raw_url = f"https://raw.githubusercontent.com/{repository}/{sha}/{quote(match['path'], safe='/')}"
                version = PolicyVersionMetadata(policy_id=metadata.policy_id, version_id=sha, commit_hash=sha, timestamp=timestamp, source_url=metadata.source_url, raw_url=raw_url)
                documents.append(normalize(self._read(raw_url).decode("utf-8"), metadata, version))
        else:
            policy_id = "web-" + hashlib.sha256(request.source_url.encode()).hexdigest()[:24]
            existing = next((p for p in db.scalars(select(Policy)) if p.metadata_json.get("provenance") == "live_website" and p.metadata_json.get("source_url") == request.source_url), None)
            metadata = PolicyMetadata.model_validate(existing.metadata_json) if existing else PolicyMetadata(policy_id=policy_id, service_name=request.service_name, policy_type=request.policy_type, source_url=request.source_url, provenance="live_website")
            try:
                # This manual request approves this exact URL for this fetch only.
                documents = [LiveWebsiteProvider([metadata], [request.source_url], self.client).fetch(metadata.policy_id)]
            except httpx.HTTPError as exc:
                raise ValueError("Could not download the policy. Check the URL and connection. If it redirects, paste the final page URL.") from exc

        before = db.scalar(select(func.count()).select_from(PolicyVersion).where(PolicyVersion.policy_id == metadata.policy_id))
        for document in documents:
            # Live versions are identified by cleaned content. A markup-only edit
            # should neither create a duplicate nor conflict with the original.
            if request.source == "web" and db.scalar(select(PolicyVersion).where(PolicyVersion.policy_id == metadata.policy_id, PolicyVersion.version_id == document.version_id)):
                continue
            save_document(db, document)
        stored = db.get(Policy, metadata.policy_id)
        if stored and request.source == 'archive':
            stored.metadata_json = metadata.model_dump(mode='json')
        after = db.scalar(select(func.count()).select_from(PolicyVersion).where(PolicyVersion.policy_id == metadata.policy_id))
        added = after - before
        message = f"Saved {added} new version{'s' if added != 1 else ''}." if added else "No new versions found. Your saved documents are up to date."
        if after == 1:
            message += " One version is saved. Check this source again later to compare changes."
        return DocumentImportResult(policy=metadata, added_versions=added, total_versions=after, message=message)

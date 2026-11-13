"""Explicit, bounded document acquisition. Never invoked on startup."""
import hashlib
import json
import re
import time
from pathlib import PurePosixPath
from urllib.parse import quote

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


class DocumentAcquisition:
    def __init__(self, client: httpx.Client | None = None):
        self.client = client
        self._catalog = None
        self._catalog_at = 0.0

    def _read(self, url: str, *, limit: int = 2_000_000) -> bytes:
        client = self.client or httpx.Client(timeout=20, follow_redirects=False, trust_env=False)
        try:
            with client.stream("GET", url, headers={"User-Agent": "ToS-Tracker-research/0.1"}, timeout=20, follow_redirects=False) as response:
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

    def _json(self, url: str):
        try:
            return json.loads(self._read(url))
        except (ValueError, UnicodeError) as exc:
            # Preserve our actionable retrieval errors, but not malformed responses.
            if not isinstance(exc, (json.JSONDecodeError, UnicodeError)):
                raise
            raise ValueError("The archive returned an unreadable response. Try again later.") from exc

    def catalog(self) -> list[dict]:
        if self._catalog is not None and time.monotonic() - self._catalog_at < 300:
            return self._catalog
        tree = self._json(f"{API_URL}/git/trees/HEAD?recursive=1")
        if not isinstance(tree, dict) or not isinstance(tree.get("tree"), list) or tree.get("truncated"):
            raise ValueError("The archive document list is incomplete. Try again later or add a policy by URL.")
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
        self._catalog = sorted(documents, key=lambda d: (d["service_name"].casefold(), d["policy_type"].casefold()))
        self._catalog_at = time.monotonic()
        return self._catalog

    def import_document(self, db: Session, request: DocumentImportRequest) -> DocumentImportResult:
        if request.source == "archive":
            match = next((d for d in self.catalog() if d["path"] == request.archive_path), None)
            if match is None:
                raise ValueError("Choose a document from the available archive list.")
            policy_id = "archive-" + hashlib.sha256(match["path"].encode()).hexdigest()[:24]
            # Reuse the bundled policy identity when the same archive is selected.
            existing = next((p for p in db.scalars(select(Policy)) if p.metadata_json.get("repository") == REPOSITORY_URL and p.metadata_json.get("document_path") == match["path"]), None)
            metadata = PolicyMetadata.model_validate(existing.metadata_json) if existing else PolicyMetadata(policy_id=policy_id, service_name=match["service_name"], policy_type=match["policy_type"], repository=REPOSITORY_URL, document_path=match["path"], provenance="real_archive")
            commits = self._json(f"{API_URL}/commits?path={quote(match['path'], safe='')}&per_page={request.version_limit}")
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
                raw_url = f"https://raw.githubusercontent.com/{REPOSITORY}/{sha}/{quote(match['path'], safe='/')}"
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
        after = db.scalar(select(func.count()).select_from(PolicyVersion).where(PolicyVersion.policy_id == metadata.policy_id))
        added = after - before
        message = f"Saved {added} new version{'s' if added != 1 else ''}." if added else "No new versions found. Your saved documents are up to date."
        if after == 1:
            message += " One version is saved. Check this source again later to compare changes."
        return DocumentImportResult(policy=metadata, added_versions=added, total_versions=after, message=message)

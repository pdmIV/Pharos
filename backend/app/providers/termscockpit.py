"""Adapter for the verified Terms Cockpit 1.0.3 API; installation is optional.

Accept an initialized client so construction never silently clones a multi-GB
repository. The CLI owns explicit initialization and cleanup.
"""
from datetime import datetime, timezone
from pathlib import PurePosixPath
import hashlib
from app.documents.normalizer import normalize
from app.schemas import PolicyMetadata, PolicyVersionMetadata


class TermsCockpitProvider:
    def __init__(self, client):
        for method in ("list_all_documents", "list_document_changes", "get_document_content"):
            if not callable(getattr(client, method, None)):
                raise ValueError(f"Incompatible Terms Cockpit API: missing {method}.")
        self.client = client
        self.policies = {}
        for path in client.list_all_documents():
            posix = path.replace("\\", "/")
            p = PurePosixPath(posix)
            if p.suffix.lower() not in (".html", ".md", ".txt") or len(p.parts) < 2:
                continue
            policy_id = "cockpit-" + hashlib.sha256(posix.encode()).hexdigest()[:16]
            self.policies[policy_id] = PolicyMetadata(policy_id=policy_id, service_name=p.parts[0], policy_type=p.stem, repository=client.repo_url, document_path=path)

    def list_policies(self):
        return list(self.policies.values())

    def _policy(self, policy_id):
        if policy_id not in self.policies:
            raise LookupError("Policy not found in Terms Cockpit repository.")
        return self.policies[policy_id]

    def list_versions(self, policy_id):
        p = self._policy(policy_id)
        try:
            return [PolicyVersionMetadata(policy_id=policy_id, version_id=r[0], commit_hash=r[0], timestamp=datetime.fromtimestamp(r[2], timezone.utc)) for r in self.client.list_document_changes(p.document_path)]
        except (RuntimeError, OSError, ValueError) as exc:
            raise LookupError("Terms Cockpit history is unavailable; check indexing and repository completeness.") from exc

    def get_version(self, policy_id, version_id):
        p = self._policy(policy_id)
        version = next((v for v in self.list_versions(policy_id) if v.version_id == version_id), None)
        if version is None:
            raise LookupError("Version not found in Terms Cockpit history.")
        try:
            raw = self.client.get_document_content(p.document_path, commit_hash=version_id)
        except (OSError, RuntimeError) as exc:
            raise LookupError("Terms Cockpit could not retrieve the historical document.") from exc
        return normalize(raw, p, version)

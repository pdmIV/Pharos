"""Minimal fallback over an explicitly configured local archive checkout."""
import hashlib
import re
import subprocess
from pathlib import Path, PurePosixPath
from app.documents.normalizer import normalize
from app.schemas import PolicyMetadata, PolicyVersionMetadata


class GitArchiveProvider:
    def __init__(self, repository: Path, documents: list[PolicyMetadata]):
        self.repository = repository.resolve()
        self.policies = {p.policy_id: p for p in documents}
        self._git("rev-parse", "--git-dir")
        for p in documents:
            path = PurePosixPath(p.document_path or "")
            if path.is_absolute() or ".." in path.parts or ":" in str(path) or str(path).startswith("-"):
                raise ValueError("Document path must be a repository-relative path.")

    def _git(self, *args):
        try:
            return subprocess.run(["git", "-C", str(self.repository), *args], check=True, capture_output=True, timeout=30, encoding="utf-8").stdout
        except (subprocess.SubprocessError, OSError) as exc:
            raise LookupError("Archive Git operation failed; check the checkout and available history.") from exc

    def list_policies(self):
        return list(self.policies.values())

    def _policy(self, policy_id):
        if policy_id not in self.policies:
            raise LookupError("Unknown configured archive policy.")
        return self.policies[policy_id]

    def list_versions(self, policy_id):
        p = self._policy(policy_id)
        rows = self._git("log", "--reverse", "--format=%H|%cI", "--", p.document_path).splitlines()
        return [PolicyVersionMetadata(policy_id=policy_id, version_id=sha, commit_hash=sha, timestamp=date) for sha, date in (r.split("|", 1) for r in rows)]

    def get_version(self, policy_id, version_id):
        if not re.fullmatch(r"[0-9a-f]{40}", version_id):
            raise ValueError("A complete Git commit hash is required.")
        p = self._policy(policy_id)
        version = next((v for v in self.list_versions(policy_id) if v.version_id == version_id), None)
        if version is None:
            raise LookupError("Commit is not in the document history.")
        return normalize(self._git("show", f"{version_id}:{p.document_path}"), p, version)

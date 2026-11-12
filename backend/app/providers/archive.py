"""Immutable, offline archive bundle with original complete source documents."""
import hashlib
import json
from pathlib import Path
from app.config import ROOT
from app.documents.normalizer import normalize
from app.schemas import PolicyDocument, PolicyMetadata, PolicyVersionMetadata


class SnapshotProvider:
    def __init__(self, directory: Path = ROOT / "data" / "snapshots"):
        self.directory = directory
        self.manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))

    def _policy(self, policy_id: str) -> dict:
        for policy in self.manifest:
            if policy["policy_id"] == policy_id:
                return policy
        raise LookupError("Policy is not present in the configured archive.")

    def list_policies(self) -> list[PolicyMetadata]:
        return [PolicyMetadata.model_validate(p) for p in self.manifest]

    def list_versions(self, policy_id: str) -> list[PolicyVersionMetadata]:
        p = self._policy(policy_id)
        return [PolicyVersionMetadata(policy_id=policy_id, source_url=p["source_url"], **{k: v for k, v in row.items() if k in PolicyVersionMetadata.model_fields}) for row in p["versions"]]

    def get_version(self, policy_id: str, version_id: str) -> PolicyDocument:
        p = self._policy(policy_id)
        row = next((r for r in p["versions"] if r["version_id"] == version_id), None)
        if row is None:
            raise LookupError("Historical version is not available in this archive.")
        path = (self.directory / row["file"]).resolve()
        if not path.is_relative_to(self.directory.resolve()):
            raise ValueError("Invalid archive snapshot path.")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["raw_sha256"]:
            raise ValueError("Archive snapshot failed its integrity check.")
        v = next(v for v in self.list_versions(policy_id) if v.version_id == version_id)
        return normalize(raw.decode("utf-8"), PolicyMetadata.model_validate(p), v)

"""Manual, bounded fetches of exact operator-approved policy URLs only."""
import hashlib
import ipaddress
import socket
from datetime import datetime, timezone
from urllib.parse import urlsplit
import httpx
from app.documents.normalizer import normalize
from app.schemas import PolicyMetadata, PolicyVersionMetadata


def validate_public_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.port not in (None, 443) or parts.fragment:
        raise ValueError("A public HTTPS policy URL without credentials or fragments is required.")
    try:
        addresses = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("Policy hostname could not be resolved.") from exc
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Policy host must resolve exclusively to public addresses.")


class LiveWebsiteProvider:
    def __init__(self, policies: list[PolicyMetadata], trusted_urls: list[str], client: httpx.Client | None = None):
        self.policies = {p.policy_id: p for p in policies}
        self.trusted_urls = set(trusted_urls)
        self.client = client
        self.versions = {}

    def list_policies(self):
        return list(self.policies.values())

    def list_versions(self, policy_id):
        return [PolicyVersionMetadata.model_validate(d.model_dump()) for (pid, _), d in self.versions.items() if pid == policy_id]

    def get_version(self, policy_id, version_id):
        try:
            return self.versions[policy_id, version_id]
        except KeyError as exc:
            raise LookupError("Live version has not been fetched in this session.") from exc

    def fetch(self, policy_id):
        if policy_id not in self.policies:
            raise LookupError("Live policy is not configured.")
        p = self.policies[policy_id]
        if p.source_url not in self.trusted_urls:
            raise ValueError("Policy URL is not in the operator's exact URL allowlist.")
        validate_public_url(p.source_url)
        client = self.client or httpx.Client(timeout=20, follow_redirects=False, trust_env=False, limits=httpx.Limits(max_connections=2))
        try:
            with client.stream("GET", p.source_url, headers={"User-Agent": "ToS-Tracker-research/0.1", "Accept": "text/html,text/plain"}, timeout=20, follow_redirects=False) as r:
                r.raise_for_status()
                if r.status_code != 200 or not any(t in r.headers.get("content-type", "") for t in ("text/html", "text/plain")):
                    raise ValueError("Policy source did not return a successful text document.")
                chunks, size = [], 0
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > 2_000_000:
                        raise ValueError("Policy response exceeds the 2 MB retrieval limit.")
                    chunks.append(chunk)
                raw = b"".join(chunks).decode(r.encoding or "utf-8", errors="strict")
        finally:
            if self.client is None:
                client.close()
        v = PolicyVersionMetadata(policy_id=policy_id, version_id="pending", source_url=p.source_url, timestamp=datetime.now(timezone.utc))
        d = normalize(raw, p, v)
        # A short login/error/challenge page is never interpreted as policy removal.
        if len(d.normalized_text) < 300 or any(s in d.normalized_text.lower() for s in ("verify you are human", "access denied", "enable javascript and cookies", "just a moment...")):
            raise ValueError("Response does not appear to contain a complete legal policy.")
        d.version_id = d.content_hash
        self.versions.setdefault((policy_id, d.version_id), d)
        return self.versions[policy_id, d.version_id]

import hashlib
import json
import socket
import subprocess
from pathlib import Path
from types import SimpleNamespace
import httpx
import pytest
from app.analysis.diff import compare
from app.providers.archive import SnapshotProvider
from app.providers.termscockpit import TermsCockpitProvider
from app.providers.git_archive import GitArchiveProvider
from app.providers.live_web import LiveWebsiteProvider, validate_public_url
from app.schemas import PolicyMetadata


def test_bundled_real_archives_and_exact_augmentation():
    provider = SnapshotProvider()
    assert len(provider.list_policies()) == 3
    total = 0
    for p in provider.list_policies():
        versions = provider.list_versions(p.policy_id)
        assert len(versions) >= 2
        documents = [provider.get_version(p.policy_id, v.version_id) for v in versions]
        old, new = documents[:2]
        assert old.provenance == "real_archive" and old.original_content
        assert len(old.commit_hash) == 40
        assert compare(old, new)
        total += len(versions)
    assert total == 10
    versions = provider.list_versions("claude-terms")
    old, new = [provider.get_version("claude-terms", v.version_id) for v in versions[:2]]
    # Independent expectations read from the immutable source, not generated
    # explanations. We verify the historical amendment has this actual wording.
    assert "training our models" in new.normalized_text.lower()
    assert any("Our use of Materials." in (c.new_text or "") for c in compare(old, new))
    with pytest.raises(LookupError):
        provider.get_version("claude-terms", "missing")


def test_snapshot_checkout_preserves_bytes_with_windows_autocrlf(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init")
    git("config", "core.autocrlf", "true")
    root = Path(__file__).resolve().parents[2]
    (tmp_path / ".gitattributes").write_bytes((root / ".gitattributes").read_bytes())
    snapshot = tmp_path / "data" / "snapshots" / "example.md"
    snapshot.parent.mkdir(parents=True)
    original = b"# Privacy\n\nOriginal archive bytes.\n"
    snapshot.write_bytes(original)
    git("add", ".gitattributes", "data/snapshots/example.md")
    snapshot.unlink()
    git("checkout-index", "--all", "--force")
    assert snapshot.read_bytes() == original


def test_archive_integrity_is_enforced(tmp_path):
    p = SnapshotProvider()
    row = p.manifest[0]
    (tmp_path / "manifest.json").write_text(json.dumps([row]))
    (tmp_path / row["versions"][0]["file"]).write_text("Tampered source")
    with pytest.raises(ValueError, match="integrity"):
        SnapshotProvider(tmp_path).get_version(row["policy_id"], row["versions"][0]["version_id"])


def test_termscockpit_verified_api_contract():
    sha = "a" * 40
    calls = []
    fake = SimpleNamespace(repo_url="https://example.test/archive.git", list_all_documents=lambda: ["Example/Privacy Policy.md"], list_document_changes=lambda path: [(sha, "Archivist", 1700000000, 3, 1, "blob")], get_document_content=lambda path, commit_hash: calls.append((path, commit_hash)) or "# Privacy\n\nA complete historical policy.")
    p = TermsCockpitProvider(fake)
    policy = p.list_policies()[0]
    assert p.list_versions(policy.policy_id)[0].commit_hash == sha
    assert p.get_version(policy.policy_id, sha).normalized_text
    assert calls == [("Example/Privacy Policy.md", sha)]
    with pytest.raises(ValueError):
        TermsCockpitProvider(SimpleNamespace())


def test_minimal_git_adapter_real_git_history(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, encoding="utf-8").stdout.strip()
    git("init")
    (tmp_path / "policy.md").write_text("# Privacy\n\nWe retain your data for 30 days.")
    git("add", "policy.md")
    git("-c", "user.name=Test", "-c", "user.email=test@example.test", "commit", "-m", "Old policy")
    (tmp_path / "policy.md").write_text("# Privacy\n\nWe retain your data for 365 days.")
    git("add", "policy.md")
    git("-c", "user.name=Test", "-c", "user.email=test@example.test", "commit", "-m", "New policy")
    p = GitArchiveProvider(tmp_path, [PolicyMetadata(policy_id="test", service_name="Synthetic", policy_type="Privacy", document_path="policy.md", provenance="synthetic")])
    versions = p.list_versions("test")
    assert len(versions) == 2
    assert compare(*[p.get_version("test", v.version_id) for v in versions])[0].new_text.endswith("365 days.")
    with pytest.raises(ValueError):
        p.get_version("test", "--help")


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))])
    url = "https://example.test/privacy"
    policy = PolicyMetadata(policy_id="example", service_name="Synthetic", policy_type="Privacy", source_url=url)
    return url, policy


def test_live_cleaning_duplicates_and_allowlist(live):
    url, policy = live
    text = "We collect personal information for specific purposes. " * 10
    response = f"<html><body><nav>Ignore navigation</nav><main><h1>Privacy Policy</h1><p>{text}</p><script>Ignore script</script></main></body></html>"
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=response, headers={"Content-Type": "text/html"}))) as client:
        p = LiveWebsiteProvider([policy], [url], client)
        d = p.fetch("example")
        assert "Ignore" not in d.normalized_text
        assert p.fetch("example") is d
        assert len(p.list_versions("example")) == 1
        with pytest.raises(ValueError, match="allowlist"):
            LiveWebsiteProvider([policy], [], client).fetch("example")


@pytest.mark.parametrize("status,content_type,text", [(404, "text/html", "missing"), (302, "text/html", "redirect"), (200, "application/json", "{}"), (200, "text/html", "Access denied"), (200, "text/html", "x" * 2_000_001)])
def test_live_invalid_response_is_not_deleted_policy(live, status, content_type, text):
    url, policy = live
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(status, text=text, headers={"Content-Type": content_type}))) as client:
        p = LiveWebsiteProvider([policy], [url], client)
        with pytest.raises((ValueError, httpx.HTTPError)):
            p.fetch("example")
        assert p.list_versions("example") == []


@pytest.mark.parametrize("url", ["http://example.test/policy", "https://user:pass@example.test/privacy", "https://example.test:444/policy", "file:///policy"])
def test_live_invalid_urls_rejected(url):
    with pytest.raises(ValueError):
        validate_public_url(url)


def test_live_private_dns_rejected(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))])
    with pytest.raises(ValueError, match="public"):
        validate_public_url("https://example.test/policy")

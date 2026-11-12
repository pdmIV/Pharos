"""Refresh the bundled research examples explicitly (never runs on app startup)."""
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REPO = "OpenTermsArchive/genai-contrib-versions"
POLICIES = [
    ("claude-privacy", "Claude.ai", "Privacy Policy", "https://www.anthropic.com/legal/privacy"),
    ("claude-terms", "Claude.ai", "Terms of Service", "https://www.anthropic.com/legal/consumer-terms"),
    ("copilot-privacy", "GitHub Copilot", "Privacy Policy", "https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement"),
]
HISTORICAL_COMMITS = {
    "claude-privacy": ["691572eb6a8ced6405903440c66c69d43e6e5f9b", "e59bf71c68398878e7d12ccdf99d89af5f0984ed"],
    "claude-terms": ["8f977d4aa5d313245f0efa1aed195c673fec8eda", "d8d25b3cb0d2f407bab36bf11fbb44cca1bcdb94"],
}


def read(url: str) -> bytes:
    with urlopen(Request(url, headers={"User-Agent": "ToS-Tracker-research/0.1"}), timeout=30) as response:
        return response.read()


def main() -> None:
    dest = ROOT / "data" / "snapshots"
    dest.mkdir(parents=True, exist_ok=True)
    policies = []
    for policy_id, service, policy_type, source_url in POLICIES:
        path = f"{service}/{policy_type}.md"
        commits = json.loads(read(f"https://api.github.com/repos/{REPO}/commits?path={quote(path)}&per_page=2&until=2026-11-12T23:59:59Z"))
        commits.extend(json.loads(read(f"https://api.github.com/repos/{REPO}/commits/{sha}")) for sha in HISTORICAL_COMMITS.get(policy_id, []))
        commits.sort(key=lambda c: c["commit"]["committer"]["date"])
        if len(commits) < 2:
            raise RuntimeError(f"Insufficient archive history: {path}")
        versions = []
        for c in commits:
            sha = c["sha"]
            raw_url = f"https://raw.githubusercontent.com/{REPO}/{sha}/{quote(path)}"
            content = read(raw_url)
            filename = f"{policy_id}-{sha}.md"
            (dest / filename).write_bytes(content)
            versions.append({"version_id": sha, "commit_hash": sha, "timestamp": c["commit"]["committer"]["date"], "file": filename, "raw_url": raw_url, "raw_sha256": hashlib.sha256(content).hexdigest(), "commit_url": f"https://github.com/{REPO}/commit/{sha}"})
        policies.append({"policy_id": policy_id, "service_name": service, "policy_type": policy_type, "source_url": source_url, "repository": f"https://github.com/{REPO}", "document_path": path, "provenance": "real_archive", "versions": versions})
    (dest / "manifest.json").write_text(json.dumps(policies, indent=2), encoding="utf-8")
    print(f"Saved {sum(len(p['versions']) for p in policies)} complete real snapshots.")


if __name__ == "__main__":
    main()

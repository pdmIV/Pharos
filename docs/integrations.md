# Historical source investigation

Inspected on November 12, 2026:

- [Terms Cockpit README](https://github.com/cruzlorite/termscockpit): install via `pip install termscockpit`; optional `[server]` and `[lexglue]` extras.
- [Package metadata](https://github.com/cruzlorite/termscockpit/blob/main/pyproject.toml): source declares version 1.0.3, Python >=3.9, core dependencies tqdm, GitPython and platformdirs. Classifier extras require transformers/torch, which are excluded here.
- [Actual client implementation](https://github.com/cruzlorite/termscockpit/blob/main/termscockpit/termscockpit.py): `TermsCockpit(track_changes=True, repo_url=...)`, `list_all_documents()`, `list_document_changes(document)`, `get_document_content(document, commit_hash=...)`, and `close()`.
- History tuples contain `(commit_hash, author, timestamp, insertions, deletions, blob_sha)` and are documented oldest first. The adapter retains available commits and capture timestamps; repository and document paths stay in policy metadata.
- Known repositories include OTA community, GenAI, regional/topic archives and ToS;DR. The default constant points at `OpenTermsArchive/contrib-snapshots`; the current GenAI normalized Markdown version archive used here is [genai-contrib-versions](https://github.com/OpenTermsArchive/genai-contrib-versions).

The client constructor clones or pulls a whole repository into its platform cache and can delete a partial clone on repeated failures. This is a poor default for a small offline prototype and its large archives. We therefore do not initialize it at application startup. The optional adapter was tested against the inspected method contract using a controlled client; an actual full Terms Cockpit archive clone/classifier run has not been tested. API compatibility must be checked again when upgrading its optional dependency.

The default executable path uses `SnapshotProvider`, complete real OTA documents and a commit-pinned manifest, verified from the remote archive during implementation. No fragments or generated summaries replace the original agreements. The bundle contains four captures each for Claude.ai Privacy Policy and Terms of Service, and two for GitHub Copilot's general Privacy Policy. The Copilot agreement is the general GitHub privacy statement archived under GitHub Copilot; it is not a separate Copilot-specific privacy document.

August 2025 Claude pairs include changed training/model language. November 2026 pairs include administrative/navigation/download-link edits, which must not be presumed harmful. Capture time differs from effective date: some August documents announce September effectiveness. Every capture includes raw GitHub URL, full commit SHA, commit timestamp and raw SHA-256 in `data/snapshots/manifest.json`. Preserve policy authors' rights and source attribution; these public agreements are third-party source material, not this prototype's original prose.

`scripts/fetch_examples.py` performs an explicit, bounded GitHub download to refresh the example bundle. Runtime startup never downloads. It preserves selected fixed historical commits and requests the most recent two captures up to November 12, 2026; the written manifest pins the resulting source state. GitHub API rate limits/network errors abort refresh rather than fabricating missing captures.

The minimal local Git fallback was tested against an actual temporary two-commit repository. It does not clone or update repositories. The live provider was tested with mocked public DNS and HTTP transports for extraction, duplicate handling, denied URLs, redirects, invalid content and size bounds. A live website request is a manual CLI action and never part of replay startup. No generic fetch endpoint is exposed in the local web UI.

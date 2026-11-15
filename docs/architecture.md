# Architecture

The application is a local modular monolith: FastAPI, synchronous SQLAlchemy sessions, SQLite, and a React/TypeScript/Vite/Tailwind interface. It deliberately has no scheduler, external notifications, authentication service, worker queue, or distributed infrastructure.

## Reproducible installation

The Vite build records a SHA-256 fingerprint of frontend source, public assets, and build configuration in `dist/build-info.json`, and exposes the same build ID in the app footer. Fingerprinting normalizes text line endings for Windows/Linux parity. `scripts/check_install.py` independently verifies the fingerprint, the current Pharos HTML title, and all referenced assets. Launchers run these checks, reject an occupied port, print the checkout path/revision/build ID, and explicitly select their own `backend` directory. HTML entry documents are served with `Cache-Control: no-store`.

New browser profiles default to dark liquid glass; saved appearance preferences still win. A checksum-verified public example workspace supplies nineteen versions across seven policies and five services, seven saved comparisons, and forty-eight citation-checked explanations. It seeds an empty database or upgrades the untouched original ten-snapshot workspace. Other existing workspaces are preserved. `SEED_EXAMPLES=false` disables this seed. Model credentials, settings, cached provider payloads, and raw request/response audits are excluded from the fixture. Seeded explanations have explicit bundled-example provenance in their audit metadata and do not occupy the live provider cache namespace.

## Processing boundary

```mermaid
flowchart TD
    A[Snapshot bundle / optional Terms Cockpit / local Git / approved live URL] --> B[Normalize visible sections and paragraphs]
    B --> C[Immutable source versions in SQLite]
    C --> D[Hash check and deterministic section/paragraph diff]
    D --> E[Rule-based old/new topic classification]
    E --> F{Explicit AI request and textual changes?}
    F -->|No| I[Persist textual report]
    F -->|Yes| G[Provider adapter: focused excerpts and JSON schema]
    G --> H[Validate exact quotes, IDs, versions and taxonomy]
    H -->|Valid| I
    H -->|Invalid| J[One retry; retain diff if still invalid]
    J --> I
    I --> K[REST API and React dashboard]
```

`PolicyVersionProvider` isolates acquisition. `SnapshotProvider` verifies raw SHA-256 against the bundled manifest, then normalizes complete commit-pinned source documents. Its default startup path is offline. `TermsCockpitProvider` accepts an explicitly initialized library client. `GitArchiveProvider` reads a configured local checkout without shell interpolation or network operations. `LiveWebsiteProvider` accepts only exact operator-approved HTTPS URLs, rejects private DNS addresses and redirects, bounds time and bytes, and deduplicates normalized content. Explicit CLI imports send all these sources through the same store and replay pipeline.

## Persistence and evidence

`DocumentAcquisition` adds an explicit web UI acquisition boundary: `GET /api/archive/documents` discovers all collections from `https://opentermsarchive.org/collections.json` and lists Markdown policies from their declared GitHub versions repositories, `POST /api/documents/import` saves a selected archive document or manually approved public URL, and `POST /api/policies/{policy_id}/refresh` checks the stored source. Archive imports fetch at most ten commit-pinned versions, validate selection against the catalog, and complete all downloads before writing the batch. The response contains `collections`, `documents`, and per-collection `errors`. The optional `collection_id` query parameter scopes document loading. Imports pass `collection_id` alongside `archive_path`; repository roots must come from the registry. Up to four collection catalogs load concurrently, and individual failures leave the others available. Truncated GitHub trees are retried by walking service directories. Existing bundled policy identities are reused; other archive identities include their repository to prevent cross-collection collisions. Source refresh resolves the stored repository back to its collection. The catalog has a five-minute in-memory cache, and downloads have 20-second per-request and 2 MB document/registry response bounds, with an 8 MB bound for GitHub tree listings. The UI combines collection and text filters and labels matching documents with their collection. Import and refresh writes require same-origin JSON browser requests. Startup does not use this acquisition service.

SQLite contains `Service`, `Policy`, `PolicyVersion`, `ChangeEvent`, `ChangeItem`, and `AnalysisResult`. Source versions have a unique `(policy_id, version_id)` identity and cannot be overwritten with different source content. Original content, raw hash, normalized hash, complete sections, paragraph positions, retrieval time, capture time, and available repository/commit metadata are retained. Identical text at distinct historical commits is preserved as separate historical evidence; repeated live fetches deduplicate by normalized hash.

Section IDs derive from headings with occurrence suffixes; paragraph IDs use their position inside that version's section. **A clause reference is only meaningful together with its policy and version ID.** Headings also have citation identifiers ending in `-heading`. Paragraph insertions can renumber subsequent clause IDs; the report always includes both version-specific identifiers.

The comparator anchors matching headings, disambiguates repeated headings with text similarity, aligns remaining sections above a fixed similarity threshold, and uses `SequenceMatcher` opcodes within each matched section. Adjacent replaced paragraphs form a single change item, preserving all their exact evidence IDs. Neighboring paragraphs provide context. It handles added, removed, renamed, and reordered sections without assigning legal significance.

## Interpretation and cost controls

The Settings tab uses `GET/POST /api/settings/llm` to view safe configuration and update AI enablement, model, endpoint and API key. The response exposes only a key-present flag. Preferences are atomically persisted in Git-ignored `data/llm-settings.json`, with owner-only permissions on POSIX, and apply immediately. They override the initial environment defaults; keys remain plaintext on the local backend. Blank key input preserves the current key, and removal is explicit. A different API origin requires replacing or removing the existing key. Cross-origin browser writes and non-JSON submissions are rejected. Bind this unauthenticated prototype to loopback.

Each analysis takes a configuration snapshot so in-flight work is unaffected by a later save. A saved-settings revision participates in the cache key, including when a key is rotated, allowing intentional retries while retaining historical audit records. The credential itself is excluded from public responses, analysis configuration and cache keys. Saving preferences never calls a model or verifies provider account access.

AI is off by default. No API credentials or model names are hardcoded. A chat-completions-compatible provider consumes focused excerpts and a strict output schema. A separate LLM-produced category list allows comparison with lexical classification. The analysis provider contract can be implemented for another API without changing detection or storage.

The `privacy-reader-v2` prompt targets readers without legal or technical training: a short summary, practical privacy implications in 2–3 sentences, and a next step only when supported by the excerpt. Prompt identity participates in the existing cache key. The interface maps taxonomy values to everyday labels. Category filters use the union of lexical and valid AI categories while retaining both original lists in storage. Reports sort by document position, category label, or estimated AI impact, with unassessed changes last. Overview comparisons can be ranked by the count of changes matching a selected category.

Outputs must cite every changed clause on both sides with exact quotes, valid IDs, and the correct versions. Invalid schema, categories, evidence or transport responses receive at most one retry. Invalid interpretations remain unavailable, never dashboard claims. Referential validity does not establish that a model's conclusions logically follow from the evidence.

Audit storage includes full submitted excerpts, actual system prompt, output schema, model and endpoint identity (without credentials), algorithm and prompt versions, configuration, raw attempt responses, validation failures, timestamps, aggregate token usage, latency and configured cost estimates. Failed responses count toward reported token costs where usage is available. Cache keys include inputs, hashes, model, endpoint, prompt/schema and relevant configuration. Both successful and unavailable results are cached to prevent repeated charges for unchanged experiments.

Per-change input limits, a per-report change count limit, request timeout, response token limit and one retry bound resource use. Reports run synchronously, sequentially, and are intended for local research. Large replays may take time; scheduling and background execution are future work.

## API

The OpenAI Chat Completions adapter uses `max_completion_tokens` and the selected model's sampling/reasoning defaults; other providers retain `max_tokens` and temperature zero. Actual request parameters and the adapter version are included in audit inputs and cache keys, so compatibility fixes do not reuse incompatible failed results. Public error messages classify provider authentication, permission, model/endpoint, quota, rate-limit and parameter failures without copying raw provider bodies or credentials. Non-retryable HTTP failures stop immediately; temporary transport/server failures receive at most one retry. A provider failure stops remaining clause requests and preserves all textual evidence. Schema/evidence failures remain clause-specific and receive the bounded validation retry.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Safe runtime/AI capability status |
| `GET /api/settings/llm` | Model preferences and key-present status, never the key |
| `POST /api/settings/llm` | Persist model preferences and apply without restarting |
| `GET /api/services` | Imported services |
| `GET /api/policies` | Policy identity and provenance |
| `GET /api/policies/{id}/versions` | Chronological capture metadata |
| `GET /api/policies/{id}/versions/{version}` | Original content and complete normalized evidence |
| `GET /api/policies/{id}/changes` | Up to 50 recent saved comparisons for a policy |
| `GET /api/changes` | Up to 50 recent comparisons across policies |
| `POST /api/replay` | Persist a deterministic or LLM-assisted replay |
| `GET /api/replay/{id}` | Retrieve a persisted report |
| `POST /api/analysis` | Analyze an existing report; body `{"replay_id":"..."}` |
| `GET /api/analysis/{id}` | Retrieve one per-change interpretation audit record |

Replay responses contain source versions, deterministic changes, heuristic labels, validated interpretations, errors and timings. `completed` means the requested processing finished; it does not imply that AI was requested or available. `partial` retains useful text evidence when interpretation is unavailable. Errors consistently use `{"error":{"code":"...","message":"..."}}`. OpenAPI at `/docs` describes typed replay/analysis contracts. FastAPI serves the production frontend at `/`; Vite development uses a same-origin API proxy.

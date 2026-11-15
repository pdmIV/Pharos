# Implementation report

November 12, 2026

## November 15 installation parity update

The laptop screenshot matched the earlier Terms Observatory interface in commit `3818799`. The desktop checkout was clean at `62ca8ff`, and a fresh build of that checkout was byte-identical to its served assets. The repository rename alone did not account for the difference; an older checkout, build, cached page, or already-running server remained possible. Live GitHub verification was blocked by this environment's network access.

Added source/build fingerprint checks, explicit backend selection in both launchers, an occupied-port check, cache prevention for entry HTML, a visible frontend build ID, current-main clone instructions, and dark glass defaults for new browser profiles. A sanitized public example fixture recreates the populated desktop dashboard without copying credentials or provider request/response logs. Existing workspaces remain intact.

Tailwind utility detection now scans only the app source. Its previous automatic scan could pick up unrelated workspace files and produce different CSS on different computers.

Verification: 92 backend unit tests and 19 frontend tests passed. An isolated copy seeded five services, seven policies, nineteen versions, seven comparisons, and forty-eight validated explanations, with AI disabled and no copied credentials. Installed frontend dependency versions were checked against the lockfile. A normal production build in the isolated copy produced byte-identical JavaScript and CSS to the desktop build, and both passed the startup asset/fingerprint check. HTTP integration tests remain constrained by this environment's loopback/asyncio socket restrictions.

## Completed functionality

Built a working local vertical slice in the previously empty repository. FastAPI and SQLAlchemy persist complete original/normalized policy versions, source metadata, immutable hashes, change events, clause evidence and interpretation audits. The default offline bundle includes ten real commit-pinned Open Terms Archive captures covering Claude.ai Privacy Policy, Claude.ai Terms of Service and GitHub Copilot's general GitHub Privacy Policy.

Historical replay compares sections/paragraphs deterministically, preserves added/removed/modified wording and context, and classifies contractual/privacy topics on both sides. The React dashboard supports policy/version selection, replay, saved comparisons, search/type filtering, exact highlighted evidence, source links, JSON export, and light/dark responsive layouts. No model is called for unchanged documents or deterministic-only operation.

A provider-neutral analysis contract and configurable chat-completions adapter produce schema-validated explanations, direction/severity estimates and model topic labels. Exact quotations, clause IDs, source versions and complete changed-clause coverage are checked. One retry is permitted. Failed interpretations retain the diff and remain unavailable. Inputs, prompt/schema, attempts, configuration, timing, usage/cost estimates and validation outcomes are stored and cached.

Optional Terms Cockpit and local Git adapters plus manual approved-URL live retrieval feed the same store and replay pipeline. Terms Cockpit's source API and installation requirements were inspected; the default app does not clone large repositories or install model frameworks. Explicit CLI commands document how to add sources. No production notification delivery or scheduler was added.

## Verification

| Check | Observed result |
| --- | --- |
| Backend pytest suite | **81 passed**; one dependency deprecation warning about Starlette's future HTTPX test-client support |
| Frontend Vitest suite | **9 passed** |
| TypeScript check and Vite production build | Passed |
| Dependency audit after patching the test runner | Zero reported npm vulnerabilities |
| Real API replay and persistence after restart | Passed, with complete source and clause evidence |
| Controlled model/API integration | Valid outputs and cache/audit retrieval passed; malformed schema/envelopes, invalid citations, bounded retry, disabled AI and budget skips tested |
| Browser workflow | Real Claude privacy comparison displayed **12 textual changes**; source links, highlights and search verified |
| Responsive/themes | Mobile 390px layout inspected without horizontal overflow; dark replay form inspected |
| Deterministic evaluation | Nine synthetic draft fixtures: exact-change precision/recall 1.0, category agreement 1.0, evidence validity 1.0 |

Evaluation scores describe a small authored regression set, not a validated legal benchmark. All fixture significance/direction expectations await independent human review. External-model explanation accuracy and participant usefulness remain unmeasured. A real `gpt-6-luna` replay of the 12-change Claude privacy pair completed with 12 evidence-validated interpretations. The adapter was corrected to use OpenAI's supported completion-budget parameter and omit incompatible sampling settings; safe provider diagnostics and batch-stop behavior were added. A full Terms Cockpit archive clone was not performed. The live HTTP provider's failure and extraction checks used controlled transports/DNS, rather than claiming reliability across real websites.

The Settings tab now supports persistent model ID, endpoint, enablement and API-key changes without restarting the backend. Secret values are never returned by the API or stored in browser storage. Settings use an atomic, Git-ignored plaintext file on the backend, with owner-only permissions on POSIX. Tests cover key preservation/removal/rotation, origin protection, failed-write recovery and immediate use of the saved model. Saving creates a new cache revision while retaining old audit records and makes no external API call.

## Remaining limitations and next steps

1. Have independent reviewers annotate real version pairs and record source spans, topic labels, direction, significance and disagreements. Replace draft-only evaluation claims with reviewed measurements.
2. Configure one or more real model endpoints and evaluate explanation accuracy, uncertainty, citation coverage, latency and cost, comparing with the deterministic baseline. Inspect validly cited but unsupported conclusions.
3. Conduct the counterbalanced user study described in `research-methodology.md`; measure comprehension and source inspection alongside perceived usefulness.
4. Improve extraction/alignment on real Markdown lists, tables, boilerplate changes and heavily rewritten sections before expanding the corpus.
5. Test a full optional Terms Cockpit archive and additional compatible LLM providers. If live fetching expands beyond trusted operator configuration, add pinned DNS/egress isolation and stronger error-page detection.

Setup, configuration, example replay and reproducible verification commands are in the root README. Detailed architectural and experimental limits are recorded separately. The result is a local research prototype; it does not provide autonomous legal assessments or production monitoring.

# Implementation plan

1. Build typed document normalization, immutable SQLite storage, and a common provider contract. Bundle complete real policy snapshots pinned to Open Terms Archive commits for offline replay; provide optional Terms Cockpit and minimal Git adapters.
2. Compare sections and paragraphs with difflib, retain exact version-specific evidence, and classify old/new wording using an explicit taxonomy.
3. Add a configurable chat-completions adapter, strict JSON and evidence validation, one retry, reproducible audit records and caching. Keep AI disabled by default.
4. Connect a React/TypeScript/Tailwind dashboard, replay form, and evidence detail view to FastAPI.
5. Verify critical processing and failures with pytest, frontend behavior with Vitest, a production build, and a real historical replay. Document evaluation boundaries and setup.

The proposal is research context. The supplied implementation task governs scope; opt-out submissions and production notifications are excluded.

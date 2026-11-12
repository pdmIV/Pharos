# Terms Observatory

A local research prototype for **Automated Solution for Better Visibility of Terms of Service Changes**. Select two real archived policies, inspect deterministic clause changes, and optionally request an evidence-validated AI interpretation.

React + TypeScript + Vite + Tailwind · FastAPI + SQLAlchemy + SQLite · Python difflib · HTTPX + BeautifulSoup.

## Quick start (Windows PowerShell)

Prerequisites: Python 3.11+, Node 24 (or Node 22.12+ within the 22.x line), npm, and Git for the optional Git importer/tests. Verified here with Python 3.14.3 and Node 24.14.0.

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e ./backend
Copy-Item .env.example .env
Set-Location frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
.\scripts\start.ps1
```

Open [the local application](http://127.0.0.1:8000). Interactive API documentation is at [FastAPI docs](http://127.0.0.1:8000/docs). Stop the server with Ctrl+C. If PowerShell blocks the helper script, run the equivalent command directly:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On macOS/Linux, replace `.venv\Scripts\python.exe` with `.venv/bin/python`, use `npm` in place of `npm.cmd`, and start uvicorn directly. `pip install -e './backend[test]'` resolves compatible dependencies instead of using the verified lock. All app commands assume the repository root as working directory.

The app imports **10 complete real captures, 3 policies, 2 services** from the checked-in snapshot bundle. First startup is offline and requires no API key. SQLite is created at `data/tos-monitor.db`. Old versions and reports persist after restart. No synthetic explanations or significance scores appear as historical findings.

## First replay

1. Open **Historical replay** (or choose a policy card).
2. Choose Claude.ai → Terms of Service or Privacy Policy.
3. Use the first two August 2025 versions for a substantive amendment example. Later November captures include administrative edits.
4. Select **Compare versions**. Inspect changed clauses, old/new wording, word highlights, heuristic topics, source links and surrounding context.
5. Optionally configure AI below, restart, and choose **Generate AI interpretation** on a saved comparison. **Export JSON** saves the structured report locally.

Source timestamps indicate archive capture, not a policy's effective date. All source commit hashes and integrity checks are in `data/snapshots/manifest.json`.

## Optional AI

Edit your local `.env` (never commit it):

```dotenv
AI_ENABLED=true
LLM_ENDPOINT=https://your-provider.example/v1/chat/completions
LLM_MODEL=your-configured-model
LLM_API_KEY=your-key-if-required
```

Use any compatible chat-completions JSON endpoint; local `http://127.0.0.1:...` endpoints are supported. The API adapter requires `messages`, `temperature`, `max_tokens` and `response_format: {"type":"json_object"}` support. No model name is assumed. The backend sends only focused changed clauses/context and metadata. Credentials stay server-side. Model requests happen only after explicit interpretation/replay in LLM mode. Disabling AI preserves all deterministic functionality.

Set optional input/output prices per million tokens to record cost estimates. Empty pricing values mean unknown cost. `LLM_MAX_CHANGES`, `LLM_MAX_INPUT_CHARS` and request timeouts bound work. Invalid citations/schema receive one retry, then remain unavailable. Validation establishes exact source references, not factual correctness of conclusions. No authenticated external model was used during implementation verification.

## Development and verification

Run the backend in one terminal and Vite in another:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# In another terminal:
Set-Location frontend
npm.cmd run dev
```

Vite proxies `/api` to port 8000. To serve the UI from FastAPI, rebuild it after changes and restart the backend if `dist` did not exist when it started.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
Set-Location frontend
npm.cmd test
npm.cmd run build
Set-Location ..
.\.venv\Scripts\python.exe scripts/evaluate.py --mode deterministic
```

`backend/requirements.lock` and `frontend/package-lock.json` preserve verified dependencies. In a restricted Windows execution sandbox, API tests may require loopback socket permission because Python's asyncio creates an internal socket pair. This is an environment restriction, not a requirement for external network access.

## Additional sources

Explicitly refresh bundled examples (network access and GitHub API quota required):

```powershell
.\.venv\Scripts\python.exe scripts/fetch_examples.py
```

Import the latest two available versions of a document from an existing local archive checkout:

```powershell
.\.venv\Scripts\python.exe scripts/import_archive.py --provider git --repository C:/archives/genai-contrib-versions --path "Claude.ai/Privacy Policy.md" --policy-id imported-claude-privacy --service Claude.ai --policy-type "Privacy Policy"
```

Optional Terms Cockpit adapter (may clone a large repository into its platform cache):

```powershell
.\.venv\Scripts\python.exe -m pip install -e "./backend[cockpit]"
.\.venv\Scripts\python.exe scripts/import_archive.py --provider cockpit --repository https://github.com/OpenTermsArchive/genai-contrib-versions.git --path "Claude.ai/Privacy Policy.md" --policy-id cockpit-claude-privacy --service Claude.ai
```

If the optional library is incompatible or a repository is incomplete, use the Git provider and inspect available commits. No library patch or fork is required.

For manual live retrieval, put an exact approved HTTPS policy URL in `TRUSTED_POLICY_URLS` as a JSON array in `.env`, then:

```powershell
.\.venv\Scripts\python.exe scripts/import_archive.py --provider live --source-url https://example.com/privacy --policy-id configured-live-policy --service Example --policy-type "Privacy Policy"
```

The example URL is illustrative. Configure a real trusted policy URL yourself. Redirects are rejected; configure its final canonical URL. No arbitrary-fetch API or crawler is exposed. All imports enter the same SQLite store and replay pipeline. CLI errors leave existing stored versions intact.

## Documentation

- [Architecture and API](docs/architecture.md)
- [Integration investigation](docs/integrations.md)
- [Research methodology and evaluation](docs/research-methodology.md)
- [Known limitations](docs/limitations.md)
- [Implementation report](docs/implementation-report.md)

The proposal informs the research objective. The supplied implementation task sets the scope: a local historical replay prototype, with production notifications, autonomous legal advice, automatic opt-outs and continuous monitoring excluded.

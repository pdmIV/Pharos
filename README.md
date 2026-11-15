![Pharos: Your privacy, in focus. Understand changes in the fine print.](docs/assets/pharos-banner.png)

A local research prototype for an **Automated Solution for Better Visibility of Terms of Service Changes**. Select two real archived policies, inspect deterministic clause changes, and optionally request an evidence-validated AI interpretation.

React + TypeScript + Vite + Tailwind · FastAPI + SQLAlchemy + SQLite · Python difflib · HTTPX + BeautifulSoup.

## Quick start (Windows PowerShell)

Prerequisites: Python 3.11+, Node 24 (or Node 22.12+ within the 22.x line), npm, and Git for the optional Git importer/tests. Verified here with Python 3.14.3 and Node 24.14.0.

Clone the current `main` branch, then install from that checkout. Renaming the repository does not change application files; the old **Terms Observatory** interface means an older build or server is being opened.

```powershell
git clone --branch main https://github.com/pdmIV/Pharos.git
Set-Location Pharos
git log -1 --oneline
```

For an existing clone, first stop its running server, then run `git switch main` and `git pull --ff-only`. Preserve any local work before switching branches. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e ./backend
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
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

`pip install -e './backend[test]'` resolves compatible dependencies instead of using the verified lock. All setup and development commands assume the repository root as working directory; the startup scripts find that directory automatically.

New workspaces open with the desktop example dashboard: **7 real policies, 5 services, 19 versions, 7 saved comparisons, 100 textual changes, and 48 evidence-checked explanations**. These are bundled public policy captures and previously saved comparisons, not new AI calls. AI starts disabled and requires your own key for new explanations. First startup is offline. The example pack contains no API key, `.env`, provider request/response logs, or model configuration. Its checksum is in `data/examples/manifest.json`.

SQLite is created at `data/tos-monitor.db`. Existing workspaces are preserved; an untouched older installation containing only the original ten snapshots is upgraded to the example dashboard. Set `SEED_EXAMPLES=false` before first startup if you prefer only the original ten captures across three policies and two services. Old versions and reports persist after restart.

The default appearance is dark liquid glass, with the courtyard lighthouse logo above the sidebar footer and the updated favicon. Existing browser appearance choices are preserved. Change them through **Appearance**.

## Quick start (macOS / Linux)

Install Python 3.11+, Node 24 (or Node 22.12+ within the 22.x line), and npm first. In Terminal, change to this repository and run:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock
.venv/bin/python -m pip install --no-deps -e ./backend
# Copy only if .env does not already exist; preserve existing keys/settings.
if [ ! -f .env ]; then cp .env.example .env; fi
cd frontend
npm ci
npm run build
cd ..
bash scripts/start.sh
```

For a new checkout, use `git clone --branch main https://github.com/pdmIV/Pharos.git` first. The launchers verify that the frontend matches the source, check its assets including the favicon, report the checkout path and build ID, and refuse to launch over an occupied port. Both launchers explicitly load this checkout's backend.

Open [the local application](http://127.0.0.1:8000) and stop it with Ctrl+C. For later launches, run `bash scripts/start.sh`; you do not need to activate the virtual environment. An optional port is accepted, for example `bash scripts/start.sh 8080`. The script works with paths containing spaces, locates the project from its own path, checks for the virtual environment and built frontend, and starts the server on loopback only. It does not install dependencies or change your `.env`.

You can optionally run `chmod +x scripts/start.sh` once and then launch with `./scripts/start.sh`. Use `.venv/bin/python` and `npm` instead of the Windows executable paths in the development/test commands below. Create a fresh virtual environment on each computer; do not copy a Windows `.venv` to macOS. The script's syntax and launch/error paths were checked with Git Bash on Windows; native macOS execution has not been tested here.

## First replay

1. Open **Compare** (or choose a policy card).
2. Choose Claude.ai → Terms of Service or Privacy Policy.
3. Use the first two August 2025 versions for a substantive amendment example. Later November captures include administrative edits.
4. Select **Compare versions**. Inspect changed clauses, old/new wording, word highlights, heuristic topics, source links and surrounding context.
5. Optionally open **Settings** to configure AI, then choose **Explain changes** on a saved comparison. **Export report** saves the structured report locally.

Source timestamps indicate archive capture, not a policy's effective date. All source commit hashes and integrity checks are in `data/snapshots/manifest.json`.

## Add services and documents in the app

Open **Add documents** to choose either source:

- **Browse historical policies**: select **Load available documents**, browse all collections from the [official Open Terms Archive registry](https://opentermsarchive.org/collections.json), narrow the list with the **Collection** dropdown, and search by service or document name, and save up to 2, 5, or 10 recent versions. Choose **Compare saved versions** after import. Collections and document catalogs load only on request and are cached for five minutes. Each available document shows its collection name. A collection that fails to load is reported without hiding documents from other collections. GitHub rate limits can temporarily prevent downloads; no GitHub token or repository clone is required.
- **Add a policy URL**: enter the service name, document type, and final public HTTPS URL. The app saves the current HTML or plain-text policy. One capture lets you read the saved policy; a later changed capture gives you a second version to compare. Login pages, JavaScript-only policies, PDFs, and redirects are not supported.

In **Compare**, choose **Check for newer versions** to manually check the same source again. Unchanged website text and already-imported archive commits do not create duplicate versions. Original documents and capture dates persist in SQLite. Downloads never trigger AI requests, and startup remains offline.

## Personalize the appearance

The app uses a liquid glass theme in light and dark modes. Open **Appearance** at the top of any page to switch modes, choose a preset tint or adjust the **Color tint** slider, and set **Glass opacity** from 20% to 100%. Changes apply immediately and are saved in this browser. **Reset glass** restores the default ocean tint and 62% opacity while keeping your selected light or dark mode. Text stays fully opaque, and browsers without backdrop blur use solid surfaces. The theme honors the operating system's reduced motion and reduced transparency preferences.

## Read and organize changes

Reports offer category filtering, wording search, and sorting by **Document order**, **Category A–Z**, or **Estimated impact first**. Categories use everyday labels such as **Who gets your information**, **Ads and tracking**, and **How long your data is kept**. Categories combine keyword matches with valid AI suggestions; the original classifications remain separate in the saved report and evidence details. Multi-category changes can match any of their categories.

The overview also filters saved comparisons by category and ranks them by the number of matching changes. These controls organize existing comparisons without making AI requests. Impact sorting uses valid AI estimates only, with unexplained changes last; those changes may still matter.

**Explain changes** asks the model for a short account of what changed and what it could mean for your information or choices, using everyday words. It suggests a next step only when supported by the policy excerpt. Exact quotation checks remain required. The updated prompt uses a new cache identity, so requesting explanations again refreshes older reports without deleting their past audits.

## Optional AI

### Connect an OpenAI API key

The **Settings** tab is the easiest way to configure the model:

1. Open **Settings** in the app sidebar.
2. Enter the **Model ID** available to your OpenAI API project and paste your **API key**. The OpenAI Chat Completions endpoint is filled in under **Advanced connection settings**.
3. Switch on **Enable AI explanations**, then select **Save settings**. No backend restart or model request is required for saving.
4. Return to a change report and choose **Explain changes** when you want to send the changed excerpts to the provider. API usage may incur charges.

A blank key field retains the stored credential. To rotate it, enter a replacement; to remove it, check **Remove the stored key when saving** and disable AI if the OpenAI connection no longer has a key. The stored key is never returned by the settings API and is not kept in browser storage. Changing API origins requires a replacement key or explicit removal, so the existing key cannot silently move to another provider.

Preferences persist in `data/llm-settings.json`, which is excluded from Git. This local backend file contains the key in plaintext; it is not an encrypted credential vault. POSIX saves use owner-only file permissions. Keep the workspace private. Saved preferences override environment defaults for the web app. Saving starts a new analysis cache revision, allowing a corrected key/model to retry a previous comparison without deleting its earlier audit records. Existing requests finish with their original configuration.

The status in Settings checks local configuration; it does not verify API key validity or account/model access. Choose a model that supports Chat Completions JSON mode. OpenAI requests use `max_completion_tokens` and omit `temperature` so reasoning models can use their supported defaults. Other compatible providers retain the legacy `max_tokens` and `temperature=0` parameters.

For environment-based configuration instead (before saving any preferences in the app):

1. Create a key for your API project in the [OpenAI API dashboard](https://platform.openai.com/api-keys). Ensure that project has API usage capacity and access to the model you choose. Use an API key, not a ChatGPT sign-in credential. See the [official API quickstart](https://developers.openai.com/api/docs/quickstart).
2. Create `.env` from `.env.example` if it does not already exist, then edit the `.env` in the repository root. Add or update these values:

   ```dotenv
   AI_ENABLED=true
   LLM_ENDPOINT=https://api.openai.com/v1/chat/completions
   LLM_API_KEY=replace-with-your-openai-api-key
   LLM_MODEL=replace-with-a-compatible-model-id
   ```

   Replace both placeholders. Choose an available model from the [OpenAI model catalog](https://developers.openai.com/api/docs/models) that supports Chat Completions and JSON mode. The OpenAI adapter uses `max_completion_tokens` (including any reasoning tokens) and leaves sampling/reasoning settings at the selected model's defaults. This avoids the unsupported legacy `max_tokens` and fixed-temperature parameters on newer models. The [Chat Completions reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) documents those parameters. No model is assumed or silently substituted; `gpt-6-luna` was verified with a real historical replay.
3. Restart the backend: `bash scripts/start.sh` on macOS/Linux, or `.\scripts\start.ps1` on Windows. Refresh the browser. A frontend rebuild is unnecessary when only `.env` changes.
4. Check [the health endpoint](http://127.0.0.1:8000/api/health): `ai_enabled` and `ai_configured` should both be `true`, with your selected model shown. This checks local configuration, not whether OpenAI accepts the key or model.
5. Run a historical comparison, then select **Explain changes**. That action sends the changed public policy excerpts and context to the configured API and can incur usage charges. Start with a small comparison. Validated explanations appear alongside the preserved source evidence.

This application reads **`LLM_API_KEY`**, not `OPENAI_API_KEY`. The latter is the standard name in OpenAI SDK examples; if you already exported it in your shell, you can pass it to this app without duplicating the key in `.env`:

```bash
LLM_API_KEY="$OPENAI_API_KEY" bash scripts/start.sh
```

The remaining settings (`AI_ENABLED`, `LLM_ENDPOINT`, `LLM_MODEL`) must still be configured. Shell environment variables override `.env`; saved app preferences override both. The backend sends the key as a Bearer credential; never put it in React source, a `VITE_` variable or a URL. The Settings password field submits a new key only to the local backend. `.env` is already ignored by Git. Keep it private, consistent with [OpenAI's authentication guidance](https://developers.openai.com/api/reference/overview#authentication). On macOS/Linux, `chmod 600 .env` restricts that file to your user account.

If the interpretation button remains disabled, open **Settings** and check the enabled switch, model and key. If configuration is enabled but interpretation fails, check the API project's key validity, model access, usage/rate limits, and model parameter compatibility in the API dashboard. The current app displays a generic transport error and does not expose provider credentials or request headers. Invalid schema/evidence is retried once; the deterministic diff stays available. After correcting a key or connection problem, save Settings again to retry under a new cache revision. Switch AI off and save to disable interpretation immediately. If you only use environment configuration and have never saved app preferences, set `AI_ENABLED=false` and restart instead.

### Other compatible providers

Use **Advanced connection settings** in the Settings tab to change providers, or configure environment defaults in `.env` (never commit it):

```dotenv
AI_ENABLED=true
LLM_ENDPOINT=https://your-provider.example/v1/chat/completions
LLM_MODEL=your-configured-model
LLM_API_KEY=your-key-if-required
```

Use any compatible chat-completions JSON endpoint; local `http://127.0.0.1:...` endpoints are supported. Non-OpenAI endpoints retain `messages`, `temperature=0`, `max_tokens` and `response_format: {"type":"json_object"}` support. OpenAI uses the modern completion-budget parameter described above. No model name is assumed. The backend sends only focused changed clauses/context and metadata. Credentials stay server-side. Model requests happen only after explicit interpretation/replay in LLM mode. Disabling AI preserves all deterministic functionality.

Set optional input/output prices per million tokens to record cost estimates. Empty pricing values mean unknown cost. `LLM_MAX_CHANGES`, `LLM_MAX_INPUT_CHARS` and request timeouts bound work. Invalid citations/schema receive one retry, then remain unavailable. Provider authentication, access, quota and unsupported-parameter errors are shown with safe diagnostics and are not repeated across every clause. Temporary provider failures get at most one retry before the batch stops. Validation establishes exact source references, not factual correctness of conclusions. A real `gpt-6-luna` replay produced 12 citation-validated interpretations; independent explanation accuracy remains unmeasured.

## Development and verification

### If a fresh install opens an older interface

1. Stop all previous servers using port 8000. A failed new launch can leave you viewing a different server already running there.
2. Confirm this checkout with `git remote -v`, `git branch --show-current`, and `git log -1 --oneline`. Use the current `main` branch of `pdmIV/Pharos`.
3. Rebuild with `cd frontend`, `npm ci`, and `npm run build`, then return to the repository root and start the app.
4. Hard-refresh the browser with Ctrl+Shift+R. If necessary, open a private window. The HTML entry point is now served with `Cache-Control: no-store`.
5. Compare the **Build** identifier at the bottom of the app with the startup output. `python scripts/check_install.py` verifies the source/build match without starting a server.

Built files in `frontend/dist` are generated from tracked source and are intentionally not committed. Your database, AI key, and browser storage are local state. The bundled example workspace reproduces the public desktop dashboard without publishing private settings.

### Run and test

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

The example URL is illustrative. Configure a real trusted policy URL yourself. Redirects are rejected; configure its final canonical URL. The web UI also supports manually approved public policy URLs through Add documents; there is no crawler. All imports enter the same SQLite store and replay pipeline. CLI errors leave existing stored versions intact.

## Documentation

- [Architecture and API](docs/architecture.md)
- [Integration investigation](docs/integrations.md)
- [Research methodology and evaluation](docs/research-methodology.md)
- [Known limitations](docs/limitations.md)
- [Implementation report](docs/implementation-report.md)

The proposal informs the research objective. The supplied implementation task sets the scope: a local historical replay prototype, with production notifications, autonomous legal advice, automatic opt-outs and continuous monitoring excluded.

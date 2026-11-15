param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $taskRoot
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Create the virtual environment first. See README.md.' }
if (-not (Test-Path -LiteralPath (Join-Path $taskRoot 'frontend\dist\index.html'))) { throw 'Build the frontend first: cd frontend; npm ci; npm run build' }
& $taskPython (Join-Path $PSScriptRoot 'check_install.py') --port $Port
if ($LASTEXITCODE -ne 0) { throw 'Pharos startup checks failed. See the message above.' }
Write-Host "Pharos: http://127.0.0.1:$Port"
& $taskPython -m uvicorn app.main:app --app-dir (Join-Path $taskRoot 'backend') --host 127.0.0.1 --port $Port
if ($LASTEXITCODE -ne 0) { throw 'Pharos could not start. Check for an older running server.' }

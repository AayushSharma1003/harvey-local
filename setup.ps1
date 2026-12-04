# Harvey Local — Windows / PowerShell setup.
#
# Usage:
#   .\setup.ps1              # full setup (venv, deps, models, warm cache)
#   .\setup.ps1 -SkipModels  # don't pull ollama models (if already present)
#   .\setup.ps1 -SkipEmbed   # don't warm the sentence-transformers cache

[CmdletBinding()]
param(
    [switch]$SkipModels,
    [switch]$SkipEmbed,
    [string]$Venv = ".venv_local"
)

$ErrorActionPreference = "Stop"

function Section([string]$title) {
    Write-Host ""
    Write-Host "== $title ==" -ForegroundColor Cyan
}

function Ok([string]$msg)  { Write-Host "[ok] $msg" -ForegroundColor Green }
function Info([string]$msg){ Write-Host "[..] $msg" -ForegroundColor Yellow }
function Warn([string]$msg){ Write-Host "[!!] $msg" -ForegroundColor Yellow }
function Bad([string]$msg) { Write-Host "[fail] $msg" -ForegroundColor Red }

Section "1. Python venv"
if (-not (Test-Path $Venv)) {
    Info "creating venv at $Venv"
    python -m venv $Venv
}
$py = Join-Path $Venv "Scripts\python.exe"
$pip = Join-Path $Venv "Scripts\pip.exe"
if (-not (Test-Path $py)) { Bad "venv Python not found at $py"; exit 1 }
Ok "venv ready: $py"

Section "2. Dependencies (requirements_local.txt)"
& $pip install -q -r requirements_local.txt
if ($LASTEXITCODE -ne 0) { Bad "pip install failed"; exit 1 }
Ok "dependencies installed"

Section "3. Ollama check"
try {
    $tags = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -TimeoutSec 5 -UseBasicParsing
    $data = $tags.Content | ConvertFrom-Json
    $names = ($data.models | ForEach-Object { $_.name }) -join ", "
    Ok ("Ollama is up. Models installed: " + $names)
} catch {
    Warn "Ollama is not running at http://localhost:11434"
    Warn "Install from https://ollama.com and start it with 'ollama serve' (or the system tray app)."
    Warn "Then re-run this script to pull the models."
}

Section "4. Pull qwen3 models"
if ($SkipModels) {
    Info "skipping (-SkipModels)"
} else {
    try {
        ollama pull qwen3:8b
        ollama pull qwen3:4b
        Ok "qwen3:4b and qwen3:8b pulled"
    } catch {
        Warn "could not pull models (maybe Ollama is not running?); skipping"
    }
}

Section "5. Warm embeddings cache (sentence-transformers/all-MiniLM-L6-v2)"
if ($SkipEmbed) {
    Info "skipping (-SkipEmbed)"
} else {
    & $py scripts\warm_embeddings.py
    if ($LASTEXITCODE -eq 0) { Ok "embeddings cached under data/models/embeddings/" }
    else { Warn "embeddings warm failed (not fatal — app falls back to token overlap)" }
}

Section "6. Initialise local database"
& $py -m local_agent.cli init
if ($LASTEXITCODE -eq 0) { Ok "SQLite DB at data/local_agent.db" }
else { Bad "DB init failed"; exit 1 }

Section "Done"
Write-Host "Start the dashboard:" -ForegroundColor Cyan
Write-Host "  .\$Venv\Scripts\python.exe -m local_agent"
Write-Host "Run the CLI demo:"
Write-Host "  .\$Venv\Scripts\python.exe -m local_agent.cli demo"
Write-Host ""
Write-Host "Offline acceptance test: docs\OFFLINE_TEST.md"

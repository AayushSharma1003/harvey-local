#!/usr/bin/env bash
# Harvey Local — Linux / macOS setup.
#
# Usage:
#   ./setup.sh               # full setup (venv, deps, models, warm cache)
#   SKIP_MODELS=1 ./setup.sh # don't pull ollama models
#   SKIP_EMBED=1 ./setup.sh  # don't warm the sentence-transformers cache

set -euo pipefail

VENV="${VENV:-.venv_local}"

section() { printf "\n\033[36m== %s ==\033[0m\n" "$*"; }
ok()      { printf "\033[32m[ok]\033[0m %s\n" "$*"; }
info()    { printf "\033[33m[..]\033[0m %s\n" "$*"; }
warn()    { printf "\033[33m[!!]\033[0m %s\n" "$*"; }
bad()     { printf "\033[31m[fail]\033[0m %s\n" "$*"; }

PY_BIN="${PY_BIN:-python3}"
if ! command -v "$PY_BIN" >/dev/null; then PY_BIN=python; fi

section "1. Python venv"
if [ ! -d "$VENV" ]; then
    info "creating venv at $VENV"
    "$PY_BIN" -m venv "$VENV"
fi
PY="$VENV/bin/python"
PIP="$VENV/bin/pip"
ok "venv ready: $PY"

section "2. Dependencies (requirements_local.txt)"
"$PIP" install -q -r requirements_local.txt
ok "dependencies installed"

section "3. Ollama check"
if curl -fsS --max-time 5 http://localhost:11434/api/tags >/tmp/_tags.json; then
    names=$("$PY" -c "import json;print(', '.join(m['name'] for m in json.load(open('/tmp/_tags.json'))['models']))" 2>/dev/null || true)
    ok "Ollama is up. Models installed: ${names:-<none>}"
else
    warn "Ollama is not running at http://localhost:11434"
    warn "Install from https://ollama.com and start it with 'ollama serve'."
fi

section "4. Pull qwen3 models"
if [ "${SKIP_MODELS:-0}" = "1" ]; then
    info "skipping (SKIP_MODELS=1)"
else
    if command -v ollama >/dev/null; then
        ollama pull qwen3:8b || warn "could not pull qwen3:8b (maybe Ollama is not running)"
        ollama pull qwen3:4b || warn "could not pull qwen3:4b"
    else
        warn "ollama CLI not on PATH; skipping model pull"
    fi
fi

section "5. Warm embeddings cache (sentence-transformers/all-MiniLM-L6-v2)"
if [ "${SKIP_EMBED:-0}" = "1" ]; then
    info "skipping (SKIP_EMBED=1)"
else
    if "$PY" scripts/warm_embeddings.py; then
        ok "embeddings cached under data/models/embeddings/"
    else
        warn "embeddings warm failed (not fatal — app falls back to token overlap)"
    fi
fi

section "6. Initialise local database"
"$PY" -m local_agent.cli init
ok "SQLite DB at data/local_agent.db"

section "Done"
cat <<EOF

Start the dashboard:
  $PY -m local_agent

Run the CLI demo:
  $PY -m local_agent.cli demo

Offline acceptance test: docs/OFFLINE_TEST.md
EOF

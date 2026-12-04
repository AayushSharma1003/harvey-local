# Harvey Local — Architecture

Harvey Local is a self-contained FastAPI application built on top of the
Harvey fork. It uses **only** on-machine inference through Ollama. No
OpenAI / Anthropic / Gemini / Claude Code / Codex code paths exist in
the shipped packages. The upstream Harvey code is quarantined under
[`legacy/`](../legacy/) and is not installed by pip.

## Package layout

```
local_agent/              # Local AI core + HTTP/UI layer
  __init__.py
  __main__.py            # `python -m local_agent` launches uvicorn
  app.py                 # FastAPI routes, Pydantic bodies, serves /static
  cli.py                 # `python -m local_agent.cli hardware|init|demo|ollama-check`
  config.py              # env-driven config; .env honoured via python-dotenv
  dataset.py             # loads data/sample_prospects.json into SQLite + search
  db.py                  # SQLite schema + typed helpers for every table
  embeddings.py          # sentence-transformers (MiniLM) + labelled overlap fallback
  features.py            # the 9 sales-agent workflows
  hardware.py            # RAM / CPU / GPU detection + model recommendation
  ollama_client.py       # HTTP client — the only path to an LLM
  prompts.py             # text templates shared by every feature
  queue_runner.py        # drains data/local_agent.db ``task_queue`` when Ollama recovers
  web/                   # static HTML/CSS/JS dashboard (no build step)

web_research/            # Separate: public-web fetching only
  __init__.py
  __main__.py            # `python -m web_research fetch|render|enrich-*`
  fetcher.py             # httpx + robots.txt-aware fetcher
  extract.py             # BeautifulSoup text extraction
  browser.py             # optional Playwright wrapper for JS-heavy pages
  enrich.py              # orchestrator: appends web text to `prospects.raw_snippet`

data/
  sample_prospects.json
  sample_replies.json
  local_agent.db         # created on first run
  models/embeddings/     # cached MiniLM weights (created by setup)
  logs/ollama.log

tests_local/             # Harvey Local's own test suite
  test_features_mocked.py        # end-to-end pipeline with LLM stubbed
  test_hardware.py               # detection + bucket recommendation
  test_local_agent_db.py         # schema + queue round-trip
  test_no_cloud_imports.py       # static guard: no cloud-LLM SDK anywhere
  test_ollama_offline.py         # OllamaUnavailable path
  test_web_research_isolation.py # AI core must not import web_research

legacy/                  # Upstream Harvey code, quarantined. NOT installed.
  README.md              # why it's here, what it contains, how to inspect it
  sellbird/              # the original heartbeat + Claude-Code brain
  harvey/                # compatibility shim for the old name
  prompts/, skills/      # upstream prompt library
  tests/                 # upstream tests (pytest-asyncio, aiosqlite, etc.)
  …

docs/
  ARCHITECTURE.md
  LICENSES.md
  COST_AND_DEPENDENCIES.md
  KNOWN_LIMITATIONS.md
  OFFLINE_TEST.md

scripts/
  smoke_local.py         # end-to-end pipeline against a live Ollama
  warm_embeddings.py     # downloads MiniLM into data/models/embeddings/

setup.ps1 / setup.sh     # one-shot installer (venv, deps, ollama, embeddings, DB)
```

## How Harvey Local extends the original Harvey workflow

Upstream Harvey (now called Sellbird) runs a heartbeat loop in
`legacy/sellbird/main.py` that, every cycle, checks quiet hours, picks
the next sales action (prospect, write, send, handle reply, analyse) and
hands the chosen step to a specialised sub-agent whose LLM backend is
**Claude Code** (or Codex). Each sub-agent is a short prompt + a skill
library under `legacy/skills/`.

Harvey Local keeps that *shape* but replaces the inference path:

| Upstream step                | Upstream module            | Harvey Local equivalent                              |
|------------------------------|----------------------------|------------------------------------------------------|
| Heartbeat tick               | `sellbird/main.py`         | On-demand HTTP endpoints + in-UI *Run pipeline* step |
| Brain / LLM call             | `sellbird/brain.py`        | [`local_agent/ollama_client.py`](../local_agent/ollama_client.py) (Ollama only) |
| State / SQLite               | `sellbird/state.py`        | [`local_agent/db.py`](../local_agent/db.py) — simpler schema, one DB file |
| Business profile + ICP       | `sellbird/trainer.py`      | `generate_business_profile`, `generate_product_icp` |
| Prospect discovery (crawl)   | `sellbird/collectors/…`    | [`web_research/`](../web_research/) (optional) + sample dataset |
| Scout / research             | upstream agent + skills    | `research_prospect` + `classify_signals` + `generate_problem_statement` |
| Writer                       | upstream writer + prompts  | `generate_email` with a tight, local-only prompt     |
| Reply handler                | upstream handler + prompts | `classify_reply` over sample conversations           |
| Human-in-the-loop Outbox     | `sellbird/outbox`          | Drafts are stored on the prospect row; no sender    |

The upstream project also includes a mailbox sender (Gmail / SMTP /
Instantly). We intentionally leave that out: the assignment requires the
agent to *draft* personalised email, not to send it. Removing the sender
also keeps the offline test clean.

## Data flow for a prospect

```
┌───────────────────────┐    POST /api/companies
│ Company + product     │────────────────────────┐
│ config (form)         │                        │
└───────────────────────┘                        ▼
                                           SQLite: companies / products
                                                 │
POST /api/companies/{id}/business_profile ◀──────┘
    │
    ▼
  features.generate_business_profile
    → prompts.BUSINESS_PROFILE
    → ollama_client.generate_json (localhost:11434)
    → db.set_business_profile
    → llm_calls row (model, dur, chars, status='ok')

POST /api/products/{id}/icp
    (same shape, writes icp_json)

POST /api/products/{id}/load_sample
    → dataset.load_sample(product_id)
    → N rows with raw_snippet prefixed "[SAMPLE DATA] ..."

POST /api/web_research/enrich_product/{id}    # optional
    → web_research.enrich.enrich_product
    → for each prospect: fetch website → extract text → append
      "[WEB RESEARCH yyyy-mm-dd] ..." to raw_snippet
    (AI features stay unaware of this step.)

For each prospect:
  /research   → features.research_prospect
  /signals    → features.classify_signals  (array of {code, evidence, confidence})
  /problem    → features.generate_problem_statement
  /score      → features.score_prospect (falls back to deterministic rule if Ollama down)
  /email      → features.generate_email (writes email_subject / email_body)

For each reply:
  POST /api/replies                → inserts row
  POST /api/replies/{id}/classify  → features.classify_reply → classification_json
```

## Model call path

Every LLM call goes through
[`local_agent/ollama_client.py`](../local_agent/ollama_client.py):

1. Build HTTP body, call `POST {OLLAMA_HOST}/api/generate` with `stream=false`.
2. Strip `<think>…</think>` blocks that qwen3 may emit.
3. Record the call in `llm_calls` (model, task label, endpoint, prompt
   chars, response chars, duration, status).
4. If `httpx.HTTPError` or a non-200 response is raised, raise
   `OllamaUnavailable`. **There is no cloud fallback.**

The API endpoint catches `OllamaUnavailable`, enqueues the task into
`task_queue` and returns `503` with the queued task id. The dashboard
shows the queue size on the Queue pill.

`queue_runner.drain` runs when the UI (or a cron job) calls
`POST /api/queue/drain`; it stops on the first new `OllamaUnavailable` so
it never runs the queue in a hot loop.

## Embeddings path

The dashboard ships with `sentence-transformers/all-MiniLM-L6-v2`
(Apache 2.0) as the default backend for prospect similarity. Weights are
cached under `data/models/embeddings/`; the Harvey Local setup scripts
download them once so the app is fully offline thereafter. If
`sentence-transformers` is absent or fails to load, `embeddings.rank`
falls back to a **clearly labelled** token-overlap score (`backend().name
== "overlap"`); the Embeddings pill in the dashboard header shows which
backend is actually in use.

Nothing in `embeddings.py` reaches out to any model API.

## Hardware detection & model selection

[`local_agent/hardware.py`](../local_agent/hardware.py):

- `detect()` returns CPU name, logical cores, RAM in GB, GPU name and
  VRAM when `nvidia-smi` is available.
- `recommend(profile)` picks a bucket:

| Bucket   | RAM free | GPU VRAM | Model     | num_ctx | When this is picked |
|----------|---------:|---------:|-----------|--------:|---------------------|
| high     | ≥16 GB   | or ≥6 GB | qwen3:8b  | 8192    | Workstations, this dev box (RTX 5050 8GB, 16GB RAM). |
| standard | ≥8 GB    | n/a      | qwen3:4b  | 4096    | Ordinary laptops with no GPU. |
| lite     | <8 GB    | n/a      | qwen3:4b  | 2048    | Low-RAM machines — slower, still works. |

The user can override by setting `OLLAMA_MODEL` / `OLLAMA_LOW_RAM_MODEL`
in `.env`. The dashboard always shows which bucket it's in and why.

## Separation of local AI vs public-web research

The two packages are structurally separated:

- `local_agent/` — the AI core and HTTP/UI composition layer. Its *AI
  core* (`features.py`, `ollama_client.py`, `prompts.py`, `db.py`,
  `embeddings.py`, `hardware.py`, `dataset.py`, `config.py`,
  `queue_runner.py`) **never** imports from `web_research`. Enforced by
  [`tests_local/test_web_research_isolation.py`](../tests_local/test_web_research_isolation.py).
- `local_agent/app.py` is the HTTP routing layer. It exposes an
  `/api/web_research/...` bridge endpoint that imports `web_research`
  *inside* the request handler only. The AI features are unaware of the
  bridge. The isolation test asserts the import stays out of
  `app.py`'s module scope.
- `web_research/` — public-web only. Uses `httpx`, BeautifulSoup and
  (optionally) Playwright. It writes enrichment into the same SQLite
  database via `local_agent.db` (one-way dependency: web_research →
  local_agent.db is OK; the reverse is a tested violation).

The offline acceptance test never touches `web_research/`.

## Database schema (SQLite)

- `companies` — one row per company, plus a JSON `business_profile_json`.
- `products` — many per company, plus `icp_json`.
- `prospects` — one per external company we're researching; also stores
  `research_json`, `signals_json`, `problem_statement`, `score`,
  `score_reason`, `email_subject`, `email_body`.
- `replies` — raw body + `classification_json`.
- `llm_calls` — one row per call to Ollama (or `rule-based` fallback).
- `task_queue` — tasks queued while Ollama is down.

The whole schema is defined in `local_agent/db.py` and applied via
`db.init()`. There are no migrations; schema changes happen on
development branches only.

## Dashboard

A single-page static HTML app under `local_agent/web/`. Served at
`http://127.0.0.1:8080/` by FastAPI (`StaticFiles` + an index handler).
No build step, no CDN load, no telemetry.

Layout:

- Top bar with three live status pills — **Ollama**, **Embeddings**,
  **Queue** — each going red/warn/green on current state.
- A sticky sidebar numbering the seven workflow steps. The currently
  visible step highlights; completed steps are checked off.
- Step cards with a status badge (`pending` / `running` / `done` /
  `failed`), one or two actions, and an output panel.
- A live model-call log at the bottom (auto-refresh every 5 s) that
  shows every call's task, model, endpoint, prompt / response size,
  duration and status.

Every button in the UI maps to a documented REST call under
`/api/*`. The OpenAPI docs are at `/docs`.

## What the `legacy/` folder is used for

The upstream `sellbird/` and `harvey/` packages depend on Claude Code
and Codex and are therefore not reachable from `local_agent/`. We keep
them in the tree under `legacy/` only so that the licence, prior art
and ICP fixtures remain inspectable. `pyproject.toml` does not install
them. See [`legacy/README.md`](../legacy/README.md).

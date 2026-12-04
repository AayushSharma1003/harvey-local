# Harvey Local — Architecture

Harvey Local is a self-contained FastAPI application built on top of the
Harvey fork. It uses **only** on-machine inference through Ollama. No
OpenAI / Anthropic / Gemini / Claude Code / Codex code paths exist in the
new package. Legacy Sellbird modules are left untouched for reference but
are **not** imported by `local_agent` and are disabled in the shipped
entry points (see `scripts/disable_legacy_cloud.py`).

## Package layout

```
local_agent/
  __init__.py
  __main__.py          # `python -m local_agent` launches uvicorn
  app.py               # FastAPI routes, Pydantic bodies, serves /static
  cli.py               # `python -m local_agent.cli hardware|init|demo|ollama-check`
  config.py            # env-driven config; .env honoured via python-dotenv
  dataset.py           # loads data/sample_prospects.json into SQLite + search
  db.py                # SQLite schema + typed helpers for every table
  embeddings.py        # sentence-transformers wrapper (falls back to overlap)
  features.py          # the 9 sales-agent workflows
  hardware.py          # RAM / CPU / GPU detection + model recommendation
  ollama_client.py     # HTTP client — the only path to an LLM
  prompts.py           # text templates shared by every feature
  queue_runner.py      # drains data/local_agent.db ``task_queue`` when Ollama recovers
  web/                 # static HTML/CSS/JS dashboard (no build step)
data/
  sample_prospects.json
  sample_replies.json
  local_agent.db       # created on first run
  logs/ollama.log
tests_local/           # tests for the local agent (separate from legacy sellbird tests)
docs/
  ARCHITECTURE.md
  LICENSES.md
  COST_AND_DEPENDENCIES.md
  KNOWN_LIMITATIONS.md
  OFFLINE_TEST.md
```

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

Every LLM call goes through `local_agent.ollama_client.generate` /
`generate_json`:

1. Build HTTP body, call `POST {OLLAMA_HOST}/api/generate` with `stream=false`.
2. Strip `<think>…</think>` blocks that qwen3 may emit.
3. Record the call in `llm_calls` (model, task label, endpoint, prompt
   chars, response chars, duration, status).
4. If `httpx.HTTPError` or a non-200 response is raised, raise
   `OllamaUnavailable`. **There is no cloud fallback.**

The API endpoint catches `OllamaUnavailable`, enqueues the task into
`task_queue` and returns `503` with the queued task id. The dashboard
shows the queue size on the health line.

`queue_runner.drain` runs when the UI (or a cron job) calls
`POST /api/queue/drain`; it stops on the first new `OllamaUnavailable` so
it never runs the queue in a hot loop.

## Hardware detection & model selection

`hardware.detect` returns CPU name, logical cores, RAM in GB, GPU name
and VRAM when `nvidia-smi` is available. `hardware.recommend` picks a
bucket:

| Bucket   | RAM free | GPU VRAM | Model     | num_ctx | When this is picked |
|----------|---------:|---------:|-----------|--------:|---------------------|
| high     | ≥16 GB   | or ≥6 GB | qwen3:8b  | 8192    | Workstations, this dev box (RTX 5050 8GB, 16GB RAM). |
| standard | ≥8 GB    | n/a      | qwen3:4b  | 4096    | Ordinary laptops with no GPU. |
| lite     | <8 GB    | n/a      | qwen3:4b  | 2048    | Low-RAM machines — slower, still works. |

The user can override by setting `OLLAMA_MODEL` / `OLLAMA_LOW_RAM_MODEL`
in `.env`. The dashboard always shows which bucket it's in and why.

## Separation of local AI vs external web research

The required dependency list is deliberately split:

- **Local AI (mandatory):** `httpx`, `fastapi`, `uvicorn`, `pydantic`,
  `python-dotenv`, `psutil` (and optional `sentence-transformers`,
  `numpy`). None of them talks to any LLM endpoint other than
  `OLLAMA_HOST`.
- **Public-web research (optional, isolated):** `beautifulsoup4`,
  `playwright`. These are not imported by `local_agent` core. Any future
  scraper lives in its own module and reads only public pages under the
  user's control.

The offline acceptance test never touches the research layer.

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
No build step, no CDN load, no telemetry. Every button in the UI maps
to a documented REST call.

## What the legacy Harvey code is used for

The forked `sellbird/` package (formerly the `harvey` package) depends
on Claude Code and Codex as inference backends and is therefore not
reachable from `local_agent`. We keep it checked in only so that the
licensing, prior art and ICP fixtures remain inspectable. The shipped
`python -m local_agent` and `python -m local_agent.cli` entry points
never import from `sellbird/*`.

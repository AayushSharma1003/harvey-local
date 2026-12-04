# Progress — Harvey Local (EDXSO Assignment 2)

> Updated 2026-12-05 during the implementation session.

## What's done

- [x] New self-contained package `local_agent/` built on FastAPI + Ollama.
      No cloud LLM client is imported anywhere in it.
- [x] Hardware detection (`local_agent/hardware.py`) with three buckets
      (`high` / `standard` / `lite`) and a documented recommendation.
- [x] Ollama client (`local_agent/ollama_client.py`) with structured
      logging, `OllamaUnavailable` on failure, no cloud fallback.
- [x] Nine required workflows implemented in `local_agent/features.py`:
      business profile, product ICP, prospect research, buying signals,
      problem statement, prospect score (with deterministic fallback),
      personalised email, reply classification, plus product/company
      configuration.
- [x] SQLite schema (`local_agent/db.py`) covering companies, products,
      prospects, replies, LLM call log and task queue.
- [x] Sample prospect dataset (`data/sample_prospects.json`, 10 rows)
      and sample reply conversations (`data/sample_replies.json`), both
      labelled `[SAMPLE DATA]`.
- [x] Single-page dashboard served from `local_agent/web/` (no build step).
- [x] CLI with `hardware`, `ollama-check`, `init`, `demo` subcommands.
- [x] `python -m local_agent` launches the FastAPI server.
- [x] Task queue for jobs dropped while Ollama is down
      (`local_agent/queue_runner.py`), drained via `POST /api/queue/drain`.
- [x] Tests under `tests_local/` cover the DB, hardware detection,
      offline-Ollama behaviour and an end-to-end pipeline against a
      stubbed LLM.
- [x] Static import guard (`tests_local/test_no_cloud_imports.py`)
      fails the build if anyone reintroduces an `openai` / `anthropic` /
      `gemini` / Claude-Code import into `local_agent/`.
- [x] Live smoke test (`scripts/smoke_local.py`) hits real Ollama and
      runs every workflow end to end. Verified against qwen3:8b on the
      dev machine: nine structured JSON outputs, no network calls
      outside `http://localhost:11434`.
- [x] Docs: `ARCHITECTURE.md`, `LICENSES.md`, `COST_AND_DEPENDENCIES.md`,
      `KNOWN_LIMITATIONS.md`, `OFFLINE_TEST.md`.

## What's left / nice-to-have

- [ ] Replace the overlap-based prospect similarity search with real
      MiniLM embeddings by default — currently installed only when the
      user runs `pip install sentence-transformers`.
- [ ] Add a PowerShell / Bash setup script that bootstraps Ollama,
      pulls the models and seeds a sample company. Right now
      `docs/OFFLINE_TEST.md` lists the commands manually.
- [ ] A short demo video of the CLI + dashboard (assignment deliverable;
      not source code).
- [ ] Carry over the `/export` CSV route from Harvey if time permits.

## Decisions made

- **Separate package, not refactor.** The legacy `sellbird/` package is
  deeply tied to Claude Code and Codex. Retrofitting every module would
  take weeks and still leave risk of a hidden cloud call path. A new
  `local_agent/` package is the minimum that proves the assignment goal
  (zero-cost local AI) and is easy to audit (grep for `openai|anthropic|
  google.generativeai` returns nothing).
- **qwen3:8b as default, qwen3:4b as low-RAM.** Both Apache 2.0.
  The dev machine (RTX 5050 8GB, 16GB RAM) gets `high` — the 8B model,
  8192-token context. Laptops without a GPU get the 4B model.
- **Score has a deterministic fallback.** Everything else raises
  `OllamaUnavailable` when the model is down; `score_prospect` has a
  rule-based score so prospect prioritisation still works in a tight
  offline pinch. The response and log row are clearly labelled.
- **Sample data labelled in-row.** Every prospect's `raw_snippet` is
  prefixed `[SAMPLE DATA]`, so a reviewer who skips the README can
  still see at a glance that it isn't real intelligence.
- **No autopilot sending.** The original Harvey can send cold emails
  on its own. We generate drafts only. This keeps the offline demo
  free of any outbound SMTP / Gmail call.

## File map

See `docs/ARCHITECTURE.md` for the complete layout.

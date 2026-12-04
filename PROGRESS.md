# Progress — Harvey Local (EDXSO Assignment 2)

> Updated 2026-12-05 after the overnight autonomy run.

## What's done

- [x] **New `local_agent/` package.** FastAPI backend + Ollama-only AI
      core. No cloud LLM client imported anywhere. The nine required
      workflows (product config, business profile, product ICP, prospect
      research, buying signals, problem statement, scoring, personalised
      email, reply classification) all live in `local_agent/features.py`.
- [x] **Hardware detection** (`local_agent/hardware.py`) with high /
      standard / lite buckets and a documented recommendation. On the
      dev box (RTX 5050 8GB, 16GB RAM) it picks `high` → qwen3:8b.
- [x] **Ollama client** (`local_agent/ollama_client.py`) with structured
      logging, `OllamaUnavailable` on failure, no cloud fallback. A
      task queue in SQLite holds jobs while Ollama is down
      (`local_agent/queue_runner.py`).
- [x] **Local embeddings default** — `sentence-transformers/all-MiniLM-L6-v2`
      (Apache 2.0, dim 384), cached under `data/models/embeddings/`.
      Setup pulls the weights once; nothing hits the network afterwards.
      When the install is missing, `embeddings.backend()` reports
      `overlap` and the dashboard pill goes amber — so the fallback is
      never mistaken for semantic similarity.
- [x] **`web_research/` module.** httpx fetcher with robots.txt check,
      BeautifulSoup extraction, optional Playwright for JS pages,
      orchestrator that appends `[WEB RESEARCH yyyy-mm-dd]` text to
      `prospects.raw_snippet`. CLI: `python -m web_research`.
      Static isolation: AI-core modules never import web_research;
      `local_agent/app.py` bridges to it only inside a request handler,
      enforced by [`tests_local/test_web_research_isolation.py`](tests_local/test_web_research_isolation.py).
- [x] **Legacy quarantine.** The upstream Claude-Code/Codex-dependent
      packages (`sellbird/`, `harvey/`, `prompts/`, `skills/`, `tests/`,
      `sellbird.yaml`, `requirements.txt`, `Dockerfile`,
      `docker-compose.yml`, `CHANGELOG.md`, old `README.md`, two
      scripts) moved to `legacy/`. `pyproject.toml` now ships only
      `local_agent` and `web_research`; no `sellbird` / `harvey`
      console script survives. See [`legacy/README.md`](legacy/README.md).
- [x] **Dashboard redesign.** Dark-mode single-page app under
      `local_agent/web/`. Sticky sidebar numbering the 7 workflow steps
      with active-step highlight and done checkmarks. Three live status
      pills in the header: Ollama / Embeddings / Queue, each going
      red/warn/green on current state and auto-refreshing every 5 s.
      Step cards with `pending / running / done / failed` badges. Live
      model-call log auto-refresh with colour-coded status.
      Also added the FastAPI telemetry-off flag so the dashboard runs
      cleanly on FastAPI 0.165.1.
- [x] **Setup scripts.** `setup.ps1` (PowerShell) and `setup.sh` (bash)
      — create the venv, install deps, verify Ollama, pull both qwen3
      models, warm the embeddings cache, init the DB, print launch
      command.
- [x] **Static guard tests.** `tests_local/test_no_cloud_imports.py`
      uses AST walking to reject any `openai`, `anthropic`,
      `google.generativeai`, `claude_code`, `claude_runtime`, `codex_cli`
      etc. import in either `local_agent/` or `web_research/`.
      `test_prompts_do_not_name_a_cloud_model` also rejects any mention
      of cloud model IDs in the prompts/source.
- [x] **18-test local suite** (`pytest tests_local/`), all passing:
      DB, hardware, offline-Ollama, end-to-end pipeline against a
      stubbed LLM, embeddings backend, overlap fallback, web_research
      isolation, extractor and fetcher.
- [x] **Live smoke test** (`scripts/smoke_local.py`) re-run against
      real Ollama (qwen3:8b): all nine workflows produced structured
      output in ~1 minute total. Prospect scored 85 band A; reply
      classified `asked_for_info`.
- [x] **Documentation.** Rewrote [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
      with the full package map, the mapping from the upstream
      heartbeat workflow to Harvey Local's HTTP endpoints, the
      embeddings and web_research paths, and the AI-core / bridge
      separation diagram.

## What's left / nice-to-have

- [ ] A short demo video of the CLI + dashboard (assignment deliverable;
      not source code).
- [ ] CSV export of prioritised prospects (one-liner; Harvey upstream
      had this).
- [ ] Smoke-test the Playwright-backed web_research path on a known
      JS-heavy site (basic httpx path is tested).

## Decisions made

- **Separate `local_agent/` package, not refactor.** The legacy
  Sellbird code is deeply tied to Claude Code. Retrofitting every
  module would take weeks and still leave risk of a hidden cloud call
  path. A new package is the minimum that proves the assignment goal
  and is easy to audit (grep + AST-based test).
- **qwen3:8b default, qwen3:4b low-RAM.** Both Apache 2.0.
- **`web_research/` is a separate top-level package.** The alternative
  (making it a subpackage of `local_agent`) would blur the local-AI /
  public-web line the assignment deliberately draws.
- **Legacy stays in-tree under `legacy/`.** Deleting it would lose
  licensing / prior-art context. Quarantining is enough.
- **No autopilot sender.** The original Harvey can send cold emails.
  Harvey Local only drafts. This keeps the offline test clean of any
  outbound SMTP / Gmail call.
- **Sample data labelled in-row.** Every prospect `raw_snippet` is
  prefixed `[SAMPLE DATA]`; every enrichment from `web_research` is
  prefixed `[WEB RESEARCH yyyy-mm-dd]`. A reviewer can see at a glance
  which text came from where.

# Known limitations

This document is a plain record of what is and isn't done in Harvey
Local. Anything marked "simulated" is clearly labelled in the UI too.

## Scope

- Nine workflows from the assignment are implemented end-to-end and
  demonstrated in `python -m local_agent.cli demo`:
  1. Product / company configuration
  2. Business profile from local company info
  3. Product-specific ICP
  4. Prospect research over pre-downloaded local data
  5. Buying-signal classification
  6. Problem statement generation
  7. Prospect scoring + prioritisation
  8. Personalised email generation
  9. Reply classification over sample conversations

- A single-page FastAPI dashboard exposes each step through `/api/*`
  routes.

## Simulated or sample data

- `data/sample_prospects.json` and `data/sample_replies.json` are
  **sample data** written for this assignment. Each prospect's
  `raw_snippet` is prefixed `[SAMPLE DATA]` so it cannot be mistaken
  for real intelligence from a live crawl.
- No live crawling is required to demonstrate the required workflows —
  all research runs over the sample dataset. The offline acceptance
  test depends only on the sample files.

## Partially implemented

- **Public-web research (Scrapy / BeautifulSoup / Playwright).** The
  dependencies are listed in `requirements_local.txt`, but the
  `local_agent/` core does not run a live crawler. A real crawl was
  explicitly out of scope: the assignment requires that prospect
  research works from **previously downloaded data**, which it does.

- **Embeddings.** We default to `sentence-transformers/all-MiniLM-L6-v2`
  for ranking the local prospect dataset by relevance to a query.
  If the user hasn't installed `sentence-transformers` (or torch isn't
  available) we transparently fall back to a token-overlap score. The
  fallback is not an LLM and does not call anything external.

- **GPU detection.** We detect NVIDIA GPUs via `nvidia-smi`. AMD / Apple
  Silicon detection is not implemented — the app still works on those
  machines but the recommendation defaults to CPU-only.

## Legacy Sellbird surface

The forked upstream package (`sellbird/`) depends on Claude Code and
Codex and remains in the tree only for reference and licensing. We do
not import it from `local_agent/` and its CLI is disabled by
`scripts/disable_legacy_cloud.py`. The legacy test suite under `tests/`
is not run as part of the local-agent checks (it has other
dependencies, e.g. `aiosqlite`, `pytest_asyncio`).

## Offline behaviour

- The full workflow runs offline once `ollama serve` is up and the two
  qwen3 models have been pulled. Internet is only needed:
  - to install Python dependencies (`pip install ...`),
  - to run `ollama pull qwen3:8b` / `qwen3:4b` the first time,
  - and for any **optional** live web research you choose to run.

- With Ollama stopped mid-run, the dashboard shows a red banner, the
  endpoint returns HTTP 503, and the task is queued in SQLite. When you
  restart Ollama and click **Drain queue** (or call
  `POST /api/queue/drain`), pending tasks are rerun from scratch.

## Security

- `.env` holds configuration only; there are no cloud LLM API keys to
  leak. The repo ships `.env.example` with safe defaults.
- Secrets never land in code. The database file is local to the user's
  machine.
- No prompt-injection defence beyond `qwen3`'s own behaviour: the
  prompts explicitly say to ignore embedded instructions in snippets,
  but we do not run adversarial testing. Do not feed Harvey Local
  untrusted text if you intend to act on the output without review.

## Not implemented (and why)

- **Autopilot sending.** The original Harvey includes a mail-sender
  that drafts, queues and sends email through Gmail/SMTP. The
  assignment only requires drafting; we leave sending out so no
  accidental emails fire during the offline test.
- **Multi-tenant auth.** This is a single-machine tool.
- **Cloud deployment.** A Dockerfile is sketched but not required for
  evaluation — the offline test must run on the reviewer's machine.

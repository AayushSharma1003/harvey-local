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

- **Public-web research.** Implemented in a separate top-level package,
  [`web_research/`](../web_research/), with its own CLI
  (`python -m web_research fetch|render|enrich-*`) and a bridge
  endpoint at `/api/web_research/enrich_*`. See **Research toolkit
  choice** below for why we use httpx + BeautifulSoup + Playwright
  rather than Scrapy. The `local_agent/` AI core never imports from
  this module (enforced by a test). The assignment's offline
  acceptance test does not exercise live web research — every required
  workflow runs over the pre-downloaded `data/sample_prospects.json`.

- **Embeddings.** Default backend is
  `sentence-transformers/all-MiniLM-L6-v2` (Apache 2.0, dim 384); the
  weights live under `data/models/embeddings/` and are pulled once by
  the setup scripts. If the install is missing we transparently fall
  back to a **clearly labelled** token-overlap score — the
  dashboard's Embeddings pill turns amber and `embeddings.backend()`
  reports `overlap`. The fallback is not an LLM and does not call
  anything external.

- **GPU detection.** We detect NVIDIA GPUs via `nvidia-smi`. AMD / Apple
  Silicon detection is not implemented — the app still works on those
  machines but the recommendation defaults to CPU-only.

## Research toolkit choice

The assignment lists Scrapy, BeautifulSoup and Playwright as permitted
tools for public-web research. Harvey Local uses **httpx +
BeautifulSoup + Playwright** instead of Scrapy, with the same functional
coverage:

- `httpx` replaces Scrapy's download layer. It is the exact same HTTP
  client the local Ollama path already uses, so we don't pull in a
  second network stack. Robots.txt is honoured via
  `urllib.robotparser`.
- `BeautifulSoup` (plus `lxml`) parses HTML the way a Scrapy spider
  would have.
- `Playwright` covers JavaScript-rendered pages — the one thing
  Scrapy on its own cannot do.

A Scrapy spider is the right tool for crawling at scale across many
domains with a single configuration. For this assignment, enrichment
is per-prospect (a few named URLs), fits naturally into a one-shot
fetch call, and keeps the dependency tree slimmer. If future work
needs breadth-first crawling or politeness queues across sites,
swapping in Scrapy is a localised change inside `web_research/`;
nothing in `local_agent/` would move.

## Legacy Sellbird surface

The upstream Harvey / Sellbird code is quarantined under
[`legacy/`](../legacy/) — `pyproject.toml` installs only `local_agent/`
and `web_research/`, so the upstream `sellbird` / `harvey` console
scripts are not reachable after `pip install`. The legacy test suite
(moved to `legacy/tests/`) is not run as part of the local-agent
checks — it has other dependencies (e.g. `aiosqlite`, `pytest-asyncio`,
`pyyaml`) and expects a Claude Code stand-in that no longer exists
here. See [`legacy/README.md`](../legacy/README.md).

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

# Harvey Local — Multi-Product AI Sales Agent (EDXSO Assignment 2)

A local, zero-cost fork of Harvey that performs the full sales-agent
workflow entirely on your machine. All inference goes through
[Ollama](https://ollama.com) using the Apache-2.0-licensed **qwen3** models.
No OpenAI / Anthropic / Gemini / Claude Code / Codex code paths exist in
the shipped `local_agent/` or `web_research/` packages.

> The upstream Harvey code is quarantined under `legacy/` and is not
> installed by pip. See [`legacy/README.md`](legacy/README.md) for the
> reason. The upstream README is preserved at
> [`legacy/README.upstream.md`](legacy/README.upstream.md).

## What it does

Nine end-to-end sales workflows, all local:

1. Product / company configuration
2. Business profile generation from local company info
3. Product-specific ICP generation
4. Prospect research over a pre-downloaded local dataset
5. Buying-signal classification
6. Problem statement generation
7. Prospect scoring and prioritisation
8. Personalised email generation
9. Reply classification over sample conversations

Plus:

- Hardware detection (RAM / CPU / GPU) with a documented model recommendation.
- A task queue for jobs dropped while Ollama is down.
- A single-page FastAPI dashboard with inline logs of every model call.

## Setup

### Prerequisites

- Python 3.11+ (tested on 3.14)
- [Ollama](https://ollama.com) installed locally
- About 8 GB of free disk space for the two models

### Install

```powershell
# Windows (PowerShell)
python -m venv .venv_local
.venv_local\Scripts\Activate.ps1
pip install -r requirements_local.txt
```

```bash
# Linux / macOS
python3 -m venv .venv_local
source .venv_local/bin/activate
pip install -r requirements_local.txt
```

### Pull the models (one time, needs internet)

```powershell
ollama pull qwen3:8b
ollama pull qwen3:4b
```

Both are Apache 2.0. If you only have one of them, the app uses what's
available and recommends an alternative in the dashboard.

### Run

```powershell
python -m local_agent             # start the dashboard at http://127.0.0.1:8080
python -m local_agent.cli demo    # run the end-to-end CLI demo
python -m local_agent.cli hardware # print the hardware recommendation
python -m local_agent.cli ollama-check
```

### Tests

```powershell
.venv_local\Scripts\python.exe -m pytest tests_local/ -v
```

The local-agent tests live in `tests_local/` so they don't collide with
the legacy `tests/` suite (which still depends on the Claude Code shim).

## Project layout

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Docs

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — package layout, data flow, model call path.
- [`docs/LICENSES.md`](docs/LICENSES.md) — exact licence of every model and library.
- [`docs/COST_AND_DEPENDENCIES.md`](docs/COST_AND_DEPENDENCIES.md) — zero-cost / local-only verification.
- [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) — what's sample, what's simulated, what's out of scope.
- [`docs/OFFLINE_TEST.md`](docs/OFFLINE_TEST.md) — step-by-step offline acceptance test.
- [`PROGRESS.md`](PROGRESS.md) — running status for this assignment.

## Secrets / env

`.env` holds only local settings (`OLLAMA_HOST`, `OLLAMA_MODEL`, etc.).
There is nothing to pay for and no cloud key to leak. `.env.example` is
the template.

## Legacy code

The upstream Harvey code has been quarantined in [`legacy/`](legacy/).
`pyproject.toml` now ships only `local_agent/` and `web_research/`; the
upstream `sellbird` / `harvey` console scripts are not installed by
pip. The upstream CLAUDE.md, README, docs, Dockerfile, prompts and
tests are preserved there (see [`legacy/README.md`](legacy/README.md))
only for licence audit and prior-art reference. Nothing in the shipped
build imports from `legacy/`.

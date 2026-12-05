# Licences — models and dependencies

All dependencies in the Harvey Local path are permissively licensed. This
document records the exact licence of every model, library and major
component the application relies on.

> We make no claim about the legacy `sellbird/` package here — it ships
> under AGPL-3.0-only (see `LICENSE`). The new `local_agent/` work in
> this fork inherits that licence by default. Nothing in `local_agent/`
> depends on a paid or non-open-source component.

## Models

| Model                                         | Licence              | Source                                          |
|-----------------------------------------------|----------------------|-------------------------------------------------|
| **qwen3:8b** (primary)                        | Apache License 2.0   | https://ollama.com/library/qwen3 — Alibaba Cloud |
| **qwen3:4b** (low-RAM / lite config)          | Apache License 2.0   | https://ollama.com/library/qwen3                 |
| **sentence-transformers/all-MiniLM-L6-v2**    | Apache License 2.0   | https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2 |

Qwen3 is published under Apache 2.0 by Alibaba Cloud; both the base and
instruct variants we use are redistributable and commercially usable.
See the model card on huggingface.co/Qwen for the canonical text.

## Runtime services

| Component | Licence   | Role |
|-----------|-----------|------|
| **Ollama** | MIT      | Local inference server — [https://ollama.com](https://ollama.com). |
| **SQLite** | Public domain | Local database — bundled with Python stdlib. |

## Python dependencies (installed by `requirements_local.txt`)

| Package | Licence | Why we use it |
|---------|---------|---------------|
| fastapi | MIT | HTTP server for the dashboard and JSON API. |
| uvicorn | BSD 3-Clause | ASGI runtime for FastAPI. |
| httpx | BSD 3-Clause | Only HTTP client used for the Ollama API. |
| pydantic | MIT | Request/response schemas. |
| python-dotenv | BSD 3-Clause | Reads `.env` for local config. |
| psutil | BSD 3-Clause | RAM/CPU reporting in the hardware check. |
| sentence-transformers | Apache 2.0 | Local embeddings over the prospect dataset. |
| numpy | BSD 3-Clause | Vector math for embeddings. |
| beautifulsoup4 | MIT | Optional HTML parsing for the web-research layer. |
| playwright | Apache 2.0 | Optional real-browser crawling. |
| pytest | MIT | Test runner. |

## What is NOT included

- No `openai`, `anthropic`, `google-generativeai`, `cohere`, `mistralai`,
  `langchain-openai`, or similar cloud-LLM client.
- No `claude-code-sdk`, `codex`, or any Claude Code / Codex binary
  dependency — the upstream entry points live under
  [`legacy/`](../legacy/) and are not installed by pip (see
  [`legacy/README.md`](../legacy/README.md) and
  [`legacy/disable_legacy_cloud.py`](../legacy/disable_legacy_cloud.py)).
- No paid prospecting or enrichment API SDK.

The next section (`COST_AND_DEPENDENCIES.md`) demonstrates that every
model request is routed to `http://localhost:11434`.

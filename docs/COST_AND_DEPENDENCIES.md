# Cost & dependency statement

**Running cost of the AI workflow: $0.**

Harvey Local calls no external AI service and no paid prospecting API.
Every token is produced by Ollama on the user's machine.

## How to verify

1. **Inspect the only LLM entry point.** `local_agent/ollama_client.py`
   is the single module that performs inference. Its endpoint is built
   from `OLLAMA_HOST` (default `http://localhost:11434`) and it uses
   `httpx` to call `POST /api/generate`. There is no other HTTP call to
   any model endpoint anywhere in `local_agent/`.

   ```bash
   # No cloud LLM clients imported:
   grep -R "openai\|anthropic\|google.generativeai\|cohere\|mistralai\|langchain_openai" local_agent/ || echo "clean"
   ```

2. **Look at the logs.** Every call is recorded in two places:
   - `data/logs/ollama.log` — one log line per call with task label,
     model, duration and byte counts.
   - `llm_calls` table in `data/local_agent.db`, which the dashboard
     renders at the bottom of the page.

   The `endpoint` column of every row begins with `http://localhost` (or
   whatever private host the operator configured). Rule-based fallback
   rows (used when Ollama is down and a feature can degrade) carry
   `endpoint='local'` and `model='rule-based'`, so they cannot be
   confused with model inference.

3. **Watch the network.** With internet disconnected and Ollama running,
   the full nine-step workflow completes — see
   [`OFFLINE_TEST.md`](OFFLINE_TEST.md) for the step-by-step script.

4. **Hardware awareness.** `local_agent.hardware.detect()` reports the
   user's machine profile and `recommend()` picks a model bucket. The
   dashboard shows the model it will use and why.

## What is paid-adjacent and how we treat it

- **Legacy `sellbird/` package.** The upstream Harvey code was built on
  Claude Code + optional Codex. We do not import it from `local_agent`,
  and `scripts/disable_legacy_cloud.py` replaces its CLI entry point
  with a short refusal message that points users to `python -m
  local_agent`. The source stays in the tree so reviewers can inspect
  licences and prior art.

- **Optional web research.** `beautifulsoup4` and `playwright` are
  installed for permitted public-web crawling. They are not AI tools and
  do not call any paid service. They are isolated: no feature in
  `local_agent/features.py` imports either library.

- **No hidden fallback.** When Ollama is unavailable:

  - `ollama_client.generate` raises `OllamaUnavailable`.
  - The FastAPI endpoint returns HTTP 503 plus the queued task id.
  - `score_prospect` is the only feature that also exposes a
    deterministic non-LLM behaviour, and its fallback is clearly
    labelled in both the API response and the LLM-call log
    (`model='rule-based'`, `status='fallback'`).

## Summary table

| Area | Service | Cost | Notes |
|------|---------|-----:|-------|
| Inference | Ollama on localhost | $0 | Model files downloaded once. |
| Models | qwen3:4b / qwen3:8b | $0 | Apache 2.0. |
| Embeddings | all-MiniLM-L6-v2 | $0 | Apache 2.0, ~90MB. |
| Database | SQLite | $0 | Stdlib. |
| Backend | FastAPI + uvicorn | $0 | MIT/BSD. |
| Prospecting | the bundled sample dataset | $0 | JSON file. |
| Public web (optional) | your own IP + public pages | $0 | Not used in the offline acceptance test. |

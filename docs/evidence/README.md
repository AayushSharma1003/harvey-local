# Evidence

Captured on 2026-12-06 against a freshly-wiped local database.

## Files

- [`pytest_output.txt`](pytest_output.txt) — full output of
  `pytest tests_local/ -v`. 18 passed (DB, hardware, offline-Ollama
  path, embeddings backend, overlap fallback, end-to-end pipeline,
  no-cloud-imports AST guard, web_research isolation + fixture).
- [`smoke_output.txt`](smoke_output.txt) — full output of
  `python scripts/smoke_local.py` with Ollama running qwen3:8b.
  All nine required workflows produced structured JSON:
  1. Company + product created
  2. Business profile generated (6 keys)
  3. Product ICP with 5 industries
  4. 10 sample prospects loaded
  5. Prospect research summary
  6. Buying signals classified (warming, 2 items)
  7. Problem statement
  8. Score 85 → band A
  9. Personalised email + reply classification (`asked_for_info`)
- [`ollama.log`](ollama.log) — copy of `data/logs/ollama.log` after
  the smoke-test run. Every line shows `model=qwen3:8b` and
  reaches `http://localhost:11434/api/generate` — proof that no
  request leaves the machine.

## Reproducing

```powershell
# One-time
.\setup.ps1

# Per run
.\.venv_local\Scripts\python.exe -m pytest tests_local/ -v
.\.venv_local\Scripts\python.exe scripts\smoke_local.py
```

The database and log paths are deterministic
(`data/local_agent.db`, `data/logs/ollama.log`) — delete them to
get a clean re-run.

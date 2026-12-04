# Offline Acceptance Test — step-by-step

This is the script the reviewer should run to prove that the nine
required AI workflows operate without any external AI service.

## Before the test (needs internet)

1. Install Python 3.11+ and create a virtual environment:
   ```powershell
   python -m venv .venv_local
   .venv_local\Scripts\Activate.ps1   # or source .venv_local/bin/activate
   pip install -r requirements_local.txt
   ```

2. Install Ollama from https://ollama.com and pull the two models:
   ```powershell
   ollama pull qwen3:8b
   ollama pull qwen3:4b
   ```
   The 4B model is a ~2.5 GB download, the 8B is ~5.2 GB. Both are
   Apache 2.0.

3. Confirm Ollama is up:
   ```powershell
   curl http://localhost:11434/api/tags
   python -m local_agent.cli ollama-check
   ```

4. Initialise the local database:
   ```powershell
   python -m local_agent.cli init
   ```

## The offline acceptance test (no internet needed)

**Disconnect the network now.** Turn Wi-Fi off, unplug ethernet, or
block outbound traffic from the Python and Ollama processes.

### Step A — Hardware check
```powershell
python -m local_agent.cli hardware
```
Expect: a JSON object with CPU, RAM, GPU (if any) and a
**recommendation** (bucket, model, reason). On the RTX 5050 8GB / 16GB
RAM dev box it reports `bucket='high'`, `model='qwen3:8b'`.

### Step B — End-to-end demo (CLI)
```powershell
python -m local_agent.cli demo
```
This runs **all nine required workflows** against the sample dataset:

1. Creates a sample company + product (Northwind Analytics / Pulse).
2. Generates the business profile with Ollama.
3. Generates a product-specific ICP.
4. Loads sample prospects from `data/sample_prospects.json`.
5. For the first two prospects, runs research → signals → problem →
   score → personalised email.
6. Classifies one sample reply.

Expect a sequence of JSON blocks printed to stdout, each with the
model's output. Every call also lands as a row in `data/local_agent.db`
(`llm_calls` table) and in `data/logs/ollama.log`.

### Step C — Dashboard
```powershell
python -m local_agent
```
Open http://127.0.0.1:8080. You should see:

- A green "Ollama ✔" line at the top with the configured model.
- The hardware profile and the recommended model bucket.
- Forms and buttons for the nine workflows.
- The **Local model inference log** at the bottom, auto-populated after
  any action. Confirm every row's `Endpoint` column shows
  `http://localhost:11434/...`.

### Step D — Prove the offline guarantee

With the internet still off, click any button in the dashboard. The row
in the log table should show `status=ok`, non-zero duration, the correct
model, and the localhost endpoint. There will be no network error.

Now **stop Ollama** (close the Ollama process) and click a button again:

- The UI shows a red error and the pending task count increases.
- The endpoint returns HTTP 503 with `{"error":"ollama_unavailable",
  "queued_task_id":N}`.
- The `llm_calls` table records a row with `status='unreachable'`.
- Nothing is sent over the network.

Restart Ollama, press **Refresh health**, then call
`POST /api/queue/drain` (there's a button, or `curl -X POST
http://127.0.0.1:8080/api/queue/drain`). The queued task runs to
completion.

### Step E — Reconnect the internet

The behaviour of the application is unchanged. Nothing else is called.
`grep -R "openai\|anthropic\|google.generativeai" local_agent/`
continues to return no hits.

## What the reviewer should look for

- Every `llm_calls.endpoint` is a local URL.
- `data/logs/ollama.log` exists and contains entries matching the UI.
- `docs/LICENSES.md` enumerates every dependency with its licence.
- No step in this document required an internet connection after
  `ollama pull` finished.

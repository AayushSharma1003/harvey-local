# Data directory

Everything in this folder is created locally and never leaves your machine.

Shipped with the repo:

- `sample_prospects.json` — 10 prospect records for the offline test.
  Each `raw_snippet` is prefixed `[SAMPLE DATA]` so it can't be mistaken
  for real intelligence.
- `sample_replies.json` — 7 sample replies covering positive interest,
  timing objections, pricing asks, unsubscribes, out-of-office,
  language-switch and wrong-person replies.

Runtime files (ignored by git):

- `local_agent.db` — SQLite database for companies, products,
  prospects, replies, LLM call log and the task queue.
- `logs/ollama.log` — one line per Ollama call.

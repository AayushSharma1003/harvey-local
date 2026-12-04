"""Central config for the local sales agent.

Reads from environment variables (`.env` honoured via python-dotenv when present).
Never stores API keys for cloud LLMs: there is no cloud LLM path.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # dotenv is optional; env vars still work without it.
    pass


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # harvey/ repo root
DATA_DIR = Path(os.environ.get("LOCAL_AGENT_DATA_DIR", ROOT / "data"))
LOG_DIR = Path(os.environ.get("LOCAL_AGENT_LOG_DIR", ROOT / "data" / "logs"))
DB_PATH = Path(os.environ.get("LOCAL_AGENT_DB", DATA_DIR / "local_agent.db"))

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class OllamaConfig:
    host: str = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    model: str = os.environ.get("OLLAMA_MODEL", "qwen3:8b")
    # Low-RAM fallback picked by hardware detection when the primary won't fit.
    low_ram_model: str = os.environ.get("OLLAMA_LOW_RAM_MODEL", "qwen3:4b")
    # Keep requests deterministic-ish. qwen3 is chatty by default.
    temperature: float = float(os.environ.get("OLLAMA_TEMPERATURE", "0.2"))
    # qwen3 supports a 'thinking' flag; we disable it for fast structured output.
    think: bool = os.environ.get("OLLAMA_THINK", "false").lower() == "true"
    request_timeout: float = float(os.environ.get("OLLAMA_TIMEOUT", "180"))


OLLAMA = OllamaConfig()


# Names of models we will download as embeddings. Local-only.
EMBEDDING_MODEL = os.environ.get(
    "LOCAL_AGENT_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
)

# Where sentence-transformers caches the downloaded weights. We keep this
# inside the repo's data directory so offline operation is self-contained
# — once the model is pulled, nothing else has to reach the internet.
EMBEDDING_CACHE_DIR = Path(
    os.environ.get("LOCAL_AGENT_EMBEDDING_CACHE", DATA_DIR / "models" / "embeddings")
)
EMBEDDING_CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Point HuggingFace at the same folder so every download goes there and
# every subsequent load reads from disk. We do this via env var so the
# setting survives a reload. Honour anything the user already set.
os.environ.setdefault("HF_HOME", str(EMBEDDING_CACHE_DIR))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(EMBEDDING_CACHE_DIR))


# App metadata — shown in the dashboard and in the cost/compliance statement.
APP_NAME = "Harvey Local — Multi-Product AI Sales Agent"
APP_TAGLINE = "Zero paid LLM calls. All inference on this machine via Ollama."

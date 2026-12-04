"""The one and only LLM client. All inference goes through Ollama.

There is no cloud fallback — ever. If Ollama is down, the caller sees
``OllamaUnavailable`` and the task is queued in SQLite for later.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from . import db
from .config import OLLAMA, LOG_DIR


logger = logging.getLogger("local_agent.ollama")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    fh = logging.FileHandler(LOG_DIR / "ollama.log", encoding="utf-8")
    fh.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    )
    logger.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(logging.Formatter("[ollama] %(message)s"))
    logger.addHandler(sh)


class OllamaUnavailable(RuntimeError):
    """Ollama can't be reached. Never swallow this into a cloud call."""


@dataclass
class LLMResult:
    text: str
    model: str
    duration_ms: int
    endpoint: str

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "model": self.model,
            "duration_ms": self.duration_ms,
            "endpoint": self.endpoint,
        }


def _strip_think_tags(text: str) -> str:
    """qwen3 can emit `<think>...</think>` reasoning blocks. Drop them."""

    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def ping() -> bool:
    try:
        r = httpx.get(f"{OLLAMA.host}/api/tags", timeout=3.0)
        return r.status_code == 200
    except Exception:
        return False


def available_models() -> list[str]:
    try:
        r = httpx.get(f"{OLLAMA.host}/api/tags", timeout=3.0)
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return []


def generate(
    prompt: str,
    *,
    task: str,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    system: Optional[str] = None,
    force_json: bool = False,
) -> LLMResult:
    """Run one prompt against Ollama's `/api/generate` endpoint.

    `task` is a short label written to the LLM call log so the UI can show
    which workflow step produced which output.
    """

    model_name = model or OLLAMA.model
    endpoint = f"{OLLAMA.host}/api/generate"
    body: dict[str, Any] = {
        "model": model_name,
        "prompt": prompt,
        "stream": False,
        "think": OLLAMA.think,
        "options": {
            "temperature": temperature if temperature is not None else OLLAMA.temperature,
        },
    }
    if system:
        body["system"] = system
    if force_json:
        body["format"] = "json"

    started = time.perf_counter()
    try:
        r = httpx.post(endpoint, json=body, timeout=OLLAMA.request_timeout)
    except httpx.HTTPError as e:
        duration_ms = int((time.perf_counter() - started) * 1000)
        db.log_llm_call(
            model=model_name,
            task=task,
            endpoint=endpoint,
            prompt_chars=len(prompt),
            response_chars=0,
            duration_ms=duration_ms,
            status="unreachable",
            error=str(e),
        )
        logger.error("Ollama unreachable at %s: %s", endpoint, e)
        raise OllamaUnavailable(str(e)) from e

    duration_ms = int((time.perf_counter() - started) * 1000)
    if r.status_code != 200:
        err = f"HTTP {r.status_code}: {r.text[:300]}"
        db.log_llm_call(
            model=model_name,
            task=task,
            endpoint=endpoint,
            prompt_chars=len(prompt),
            response_chars=0,
            duration_ms=duration_ms,
            status="error",
            error=err,
        )
        logger.error("Ollama returned error: %s", err)
        raise OllamaUnavailable(err)

    text = _strip_think_tags(r.json().get("response", ""))
    db.log_llm_call(
        model=model_name,
        task=task,
        endpoint=endpoint,
        prompt_chars=len(prompt),
        response_chars=len(text),
        duration_ms=duration_ms,
        status="ok",
    )
    logger.info(
        "task=%s model=%s dur=%dms prompt=%d resp=%d",
        task, model_name, duration_ms, len(prompt), len(text),
    )
    return LLMResult(text=text, model=model_name, duration_ms=duration_ms, endpoint=endpoint)


def generate_json(
    prompt: str,
    *,
    task: str,
    model: Optional[str] = None,
    system: Optional[str] = None,
    temperature: Optional[float] = None,
    max_retries: int = 2,
) -> dict:
    """Ask the model for a JSON object. Retries once on parse failure.

    qwen3 normally honours ``format=json``; the retry handles the case
    where it still slips a stray prefix/suffix in.
    """

    attempt = 0
    last_text = ""
    while attempt <= max_retries:
        result = generate(
            prompt=prompt,
            task=task,
            model=model,
            system=system,
            temperature=temperature,
            force_json=True,
        )
        last_text = result.text
        try:
            return json.loads(result.text)
        except json.JSONDecodeError:
            # Try to recover the first {...} block.
            m = re.search(r"\{.*\}", result.text, flags=re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
            attempt += 1
    raise ValueError(f"model {model or OLLAMA.model} did not return JSON: {last_text[:200]!r}")

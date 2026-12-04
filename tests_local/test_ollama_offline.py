"""Verify the client behaves correctly when Ollama is unreachable.

Under no circumstances should it silently fall through to a cloud API.
"""

from __future__ import annotations

import pytest

from local_agent import ollama_client


class _FakeConfig:
    host = "http://nonexistent.invalid.local:11434"
    model = "qwen3:4b"
    low_ram_model = "qwen3:4b"
    temperature = 0.2
    think = False
    request_timeout = 3.0


def test_ping_bad_host(monkeypatch):
    monkeypatch.setattr(ollama_client, "OLLAMA", _FakeConfig)
    assert ollama_client.ping() is False


def test_generate_raises_on_unreachable(monkeypatch):
    monkeypatch.setattr(ollama_client, "OLLAMA", _FakeConfig)
    with pytest.raises(ollama_client.OllamaUnavailable):
        ollama_client.generate("hello", task="unit_test")


def test_strip_think_tags():
    text = "<think>reasoning</think>Hello"
    assert ollama_client._strip_think_tags(text) == "Hello"

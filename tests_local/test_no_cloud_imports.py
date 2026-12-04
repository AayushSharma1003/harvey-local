"""Static guarantee: no cloud-LLM client is imported from the local agent.

This test is the backstop for the assignment's non-negotiable constraint.
If it ever fails, someone has reintroduced a paid or cloud dependency
into the local inference path.
"""

from __future__ import annotations

import re
from pathlib import Path


FORBIDDEN = re.compile(
    r"\b("
    r"openai|anthropic|google\.generativeai|google_generativeai|"
    r"cohere|mistralai|langchain_openai|langchain_anthropic|"
    r"vertexai|claude_code|claude_runtime|codex_cli|boto3_bedrock"
    r")\b",
    re.IGNORECASE,
)


def test_local_agent_imports_nothing_cloud():
    pkg = Path(__file__).resolve().parents[1] / "local_agent"
    assert pkg.is_dir()
    offenders: list[tuple[str, int, str]] = []
    for py in pkg.rglob("*.py"):
        for i, line in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            # Only actual import statements count as a violation.
            stripped = line.strip()
            if not (stripped.startswith("import ") or stripped.startswith("from ")):
                continue
            if FORBIDDEN.search(stripped):
                offenders.append((str(py.relative_to(pkg.parent)), i, stripped))
    assert not offenders, "cloud-LLM imports found: " + str(offenders)


def test_prompts_do_not_name_a_cloud_model():
    pkg = Path(__file__).resolve().parents[1] / "local_agent"
    bad = ["gpt-4", "gpt-5", "gpt-3.5", "claude-opus", "claude-sonnet", "gemini-"]
    for py in pkg.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for needle in bad:
            assert needle not in text, f"{py} mentions {needle}"

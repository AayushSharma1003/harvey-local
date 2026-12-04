"""Static guarantee: no cloud-LLM client is imported from the local agent.

This test is the backstop for the assignment's non-negotiable constraint.
If it ever fails, someone has reintroduced a paid or cloud dependency
into the local inference path.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path


FORBIDDEN_IMPORTS = {
    "openai",
    "anthropic",
    "google.generativeai",
    "google_generativeai",
    "cohere",
    "mistralai",
    "langchain_openai",
    "langchain_anthropic",
    "vertexai",
    "claude_code",
    "claude_runtime",
    "codex_cli",
    "boto3_bedrock",
}


def _collect_module_imports(source: str) -> set[str]:
    tree = ast.parse(source)
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mods.add(alias.name.split(".")[0])
                mods.add(alias.name)
        if isinstance(node, ast.ImportFrom):
            if node.module:
                mods.add(node.module)
                mods.add(node.module.split(".")[0])
    return mods


def test_local_agent_imports_nothing_cloud():
    pkg = Path(__file__).resolve().parents[1] / "local_agent"
    assert pkg.is_dir()
    offenders: list[str] = []
    for py in pkg.rglob("*.py"):
        mods = _collect_module_imports(py.read_text(encoding="utf-8"))
        bad = mods & FORBIDDEN_IMPORTS
        if bad:
            offenders.append(f"{py.relative_to(pkg.parent)}: {sorted(bad)}")
    assert not offenders, "cloud-LLM imports found: " + str(offenders)


def test_web_research_imports_nothing_cloud():
    """web_research/ is public-web only — it must not import cloud AI SDKs either."""

    pkg = Path(__file__).resolve().parents[1] / "web_research"
    offenders: list[str] = []
    for py in pkg.rglob("*.py"):
        mods = _collect_module_imports(py.read_text(encoding="utf-8"))
        bad = mods & FORBIDDEN_IMPORTS
        if bad:
            offenders.append(f"{py.relative_to(pkg.parent)}: {sorted(bad)}")
    assert not offenders, "cloud-LLM imports found: " + str(offenders)


def test_prompts_do_not_name_a_cloud_model():
    pkg = Path(__file__).resolve().parents[1] / "local_agent"
    bad = ["gpt-4", "gpt-5", "gpt-3.5", "claude-opus", "claude-sonnet", "gemini-"]
    for py in pkg.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for needle in bad:
            assert needle not in text, f"{py} mentions {needle}"

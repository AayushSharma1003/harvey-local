"""Guarantee: the AI-core of ``local_agent`` must never import from
``web_research``.

The research module runs on the public internet. Letting the local AI
inference path call into it would blur the line the assignment
deliberately draws (offline-capable local AI vs online research).

What is checked here:

- `local_agent/features.py`, `ollama_client.py`, `prompts.py`,
  `db.py`, `embeddings.py`, `hardware.py`, `dataset.py`, `config.py`
  and `queue_runner.py` — the AI-core modules — must not import
  ``web_research`` at all.
- `local_agent/app.py` (the HTTP layer) is allowed to expose a
  bridge endpoint that calls ``web_research``, but only inside
  request handlers — never at module scope. The AI core is unaware
  of the bridge.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path


AI_CORE = {
    "config.py",
    "db.py",
    "dataset.py",
    "embeddings.py",
    "features.py",
    "hardware.py",
    "ollama_client.py",
    "prompts.py",
    "queue_runner.py",
}


def _imports_web_research(source: str) -> bool:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "web_research" or alias.name.startswith("web_research."):
                    return True
        if isinstance(node, ast.ImportFrom):
            if node.module and (node.module == "web_research" or node.module.startswith("web_research.")):
                return True
    return False


def test_ai_core_does_not_import_web_research():
    pkg = Path(__file__).resolve().parents[1] / "local_agent"
    assert pkg.is_dir()
    offenders: list[str] = []
    for name in AI_CORE:
        src = (pkg / name).read_text(encoding="utf-8")
        if _imports_web_research(src):
            offenders.append(name)
    assert not offenders, f"AI-core modules import web_research: {offenders}"


def test_app_bridge_imports_only_inside_handlers():
    """If `app.py` references web_research, it must do so inside a function."""

    app_src = (Path(__file__).resolve().parents[1] / "local_agent" / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(app_src)
    top_level = {node for node in tree.body}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if node in top_level:
                names: list[str] = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                else:
                    if node.module:
                        names = [node.module]
                if any(n == "web_research" or n.startswith("web_research.") for n in names):
                    raise AssertionError(
                        "local_agent/app.py imports web_research at module scope — "
                        "must be inside a request handler so the AI core stays unaware of it."
                    )


def test_web_research_extract_runs_on_a_fixture():
    from web_research import extract

    html = """
    <html>
      <head><title>Acme Widgets — The best widgets</title></head>
      <body>
        <nav>home about contact</nav>
        <script>evil();</script>
        <h1>Welcome to Acme</h1>
        <p>We make high-quality widgets for the retail sector, ensuring clients
        can rely on us for steady supply.</p>
        <h2>Hiring</h2>
        <p>We are currently hiring a Supply Chain Analyst and a Data Engineer.</p>
        <footer>copyright 2025</footer>
      </body>
    </html>
    """
    page = extract.extract(html, base_url="https://acme.example.com")
    assert page.title.startswith("Acme Widgets")
    assert any("Hiring" in h for h in page.headings)
    assert "Supply Chain Analyst" in page.as_snippet()
    assert "evil()" not in page.as_snippet()
    assert "copyright 2025" not in page.as_snippet()


def test_web_research_fetcher_normalises_url(monkeypatch):
    from web_research import fetcher

    seen = {}

    class _StubClient:
        def __init__(self, *a, **kw):
            seen["headers"] = kw.get("headers")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url):
            seen["url"] = url

            class _R:
                status_code = 200
                content = b"<html><title>Ok</title></html>"
                encoding = "utf-8"
                headers = {"content-type": "text/html"}
                url = "https://example.com/"

            return _R()

    monkeypatch.setattr(fetcher.httpx, "Client", _StubClient)
    # Bypass robots.txt (it would also use the stub)
    monkeypatch.setattr(fetcher, "_can_fetch", lambda url, user_agent=None: True)

    r = fetcher.fetch("example.com")
    assert r.ok
    assert seen["url"] == "https://example.com"

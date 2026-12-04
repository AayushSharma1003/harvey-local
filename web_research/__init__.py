"""Public-web research for Harvey Local.

This package is deliberately separate from ``local_agent``:

- ``local_agent`` never imports from ``web_research``. A static guard test
  in ``tests_local/`` enforces this. The local AI layer must remain a
  self-contained local-only path.
- ``web_research`` writes enrichment into the same SQLite database that
  ``local_agent`` reads from (via ``local_agent.db``). That direction
  (``web_research -> local_agent.db``) is intentional: the schema lives
  in one place.

Modules:

- ``fetcher``: HTTP fetches via ``httpx`` with a polite user-agent and a
  short timeout. Checks ``robots.txt`` when ``respect_robots=True``.
- ``extract``: BeautifulSoup-based text extraction.
- ``browser``: Playwright wrapper for JS-heavy pages. Optional — only
  loaded when explicitly requested.
- ``enrich``: orchestrator that fetches a prospect's website and appends
  cleaned text to their ``raw_snippet``.
- ``__main__``: CLI entry point (``python -m web_research ...``).

This package is a research tool. It does not run any AI model and does
not send data to any cloud service.
"""

__version__ = "0.1.0"

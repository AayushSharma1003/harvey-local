"""Optional Playwright-backed fetcher for JavaScript-heavy pages.

This is used only when a site refuses a plain httpx fetch or renders the
important content client-side. Playwright is an optional install; if the
module can't be imported we return a clear error rather than crashing.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional


log = logging.getLogger("web_research.browser")


@dataclass
class RenderResult:
    url: str
    html: str
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.html)


def render(url: str, *, timeout: float = 15.0, wait_until: str = "networkidle") -> RenderResult:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError:
        return RenderResult(url=url, html="", error="playwright not installed")

    if "://" not in url:
        url = "https://" + url.lstrip("/")

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent=(
                        "HarveyLocalResearchBot/0.1 Chromium/125 "
                        "(+local sales-agent research)"
                    )
                )
                page = context.new_page()
                page.goto(url, timeout=int(timeout * 1000), wait_until=wait_until)
                html = page.content()
                return RenderResult(url=url, html=html)
            finally:
                browser.close()
    except Exception as e:  # pylint: disable=broad-except
        log.warning("playwright render failed for %s: %s", url, e)
        return RenderResult(url=url, html="", error=str(e))

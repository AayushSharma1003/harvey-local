"""Enrich prospects with fetched public-web content.

The orchestrator reads a product's prospects, fetches each prospect's
website (optionally using Playwright for JS-heavy pages), extracts text,
and appends it to ``raw_snippet`` with a ``[WEB RESEARCH yyyy-mm-dd]``
tag so a reviewer can always see what came from a live fetch versus the
seeded sample data.
"""

from __future__ import annotations

import datetime as _dt
import logging
from dataclasses import dataclass
from typing import Optional

from local_agent import db  # one-way import: schema + helpers only

from . import browser as _browser
from . import fetcher
from . import extract as _extract


log = logging.getLogger("web_research.enrich")


@dataclass
class EnrichResult:
    prospect_id: int
    website: str
    ok: bool
    bytes_read: int
    appended_chars: int
    note: str
    used_browser: bool = False


def enrich_prospect(
    prospect_id: int,
    *,
    use_browser: bool = False,
    respect_robots: bool = True,
) -> EnrichResult:
    prospect = db.get_prospect(prospect_id)
    if not prospect:
        raise ValueError(f"no prospect {prospect_id}")
    website = (prospect.get("website") or "").strip()
    if not website:
        return EnrichResult(prospect_id, "", False, 0, 0, "no website on prospect row")

    html: str = ""
    bytes_read = 0
    used_browser = False
    note = ""

    if use_browser:
        r = _browser.render(website)
        if r.ok:
            html = r.html
            bytes_read = len(html.encode("utf-8", errors="ignore"))
            used_browser = True
        else:
            note = f"playwright: {r.error or 'empty'}; "

    if not html:
        fr = fetcher.fetch(website, respect_robots=respect_robots)
        if not fr.ok:
            return EnrichResult(
                prospect_id, website, False, fr.bytes_read, 0,
                (note + f"fetch failed: {fr.error or fr.status}").strip("; "),
                used_browser=used_browser,
            )
        html = fr.text
        bytes_read = fr.bytes_read

    page = _extract.extract(html, base_url=website)
    snippet = page.as_snippet()
    if not snippet:
        return EnrichResult(prospect_id, website, False, bytes_read, 0,
                            (note + "nothing extractable").strip("; "),
                            used_browser=used_browser)

    today = _dt.date.today().isoformat()
    existing = prospect.get("raw_snippet") or ""
    tagged = f"\n\n[WEB RESEARCH {today}] {snippet}"
    new_text = (existing + tagged).strip()
    db.update_prospect(prospect_id, raw_snippet=new_text)

    return EnrichResult(
        prospect_id, website, True, bytes_read, len(tagged), note.strip("; "),
        used_browser=used_browser,
    )


def enrich_product(product_id: int, *, limit: int = 20, use_browser: bool = False) -> list[EnrichResult]:
    """Enrich up to ``limit`` prospects under this product that have a website."""

    prospects = [p for p in db.list_prospects(product_id, limit=limit) if (p.get("website") or "").strip()]
    results: list[EnrichResult] = []
    for p in prospects:
        try:
            results.append(enrich_prospect(p["id"], use_browser=use_browser))
        except Exception as e:  # pylint: disable=broad-except
            log.exception("enrich_prospect failed for %s", p["id"])
            results.append(EnrichResult(p["id"], p.get("website", ""), False, 0, 0, f"error: {e}"))
    return results

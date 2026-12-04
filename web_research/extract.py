"""Turn fetched HTML into readable plain text and a short summary.

Uses BeautifulSoup. Removes scripts, styles, navigation and footer
boilerplate so the ``local_agent`` research prompt sees only meaningful
text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Optional

from bs4 import BeautifulSoup


_WHITESPACE = re.compile(r"\s+")


@dataclass
class ExtractedPage:
    title: str
    headings: list[str]
    body_text: str
    links: list[tuple[str, str]]  # (text, href)

    def as_snippet(self, max_chars: int = 2500) -> str:
        """Compact representation suitable for appending to raw_snippet."""

        chunks: list[str] = []
        if self.title:
            chunks.append(f"Title: {self.title}")
        if self.headings:
            chunks.append("Headings: " + " | ".join(self.headings[:12]))
        if self.body_text:
            chunks.append(self.body_text)
        snippet = "\n\n".join(chunks)
        return snippet[:max_chars]


def _clean(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


def _strip(soup: BeautifulSoup) -> None:
    for sel in ("script", "style", "noscript", "iframe", "svg", "nav", "footer"):
        for tag in soup.find_all(sel):
            tag.decompose()


def extract(html: str, *, base_url: Optional[str] = None) -> ExtractedPage:
    soup = BeautifulSoup(html, "html.parser")
    _strip(soup)

    title = _clean(soup.title.string) if soup.title and soup.title.string else ""
    if not title:
        og = soup.find("meta", property="og:title")
        if og and og.get("content"):
            title = _clean(og["content"])

    headings: list[str] = []
    for level in ("h1", "h2", "h3"):
        for h in soup.find_all(level):
            text = _clean(h.get_text(" ", strip=True))
            if text and text not in headings:
                headings.append(text)

    paragraphs: list[str] = []
    for p in soup.find_all(["p", "li"]):
        text = _clean(p.get_text(" ", strip=True))
        if len(text) >= 40:  # drop menu items, taglines, etc.
            paragraphs.append(text)
    body_text = "\n".join(paragraphs[:40])  # cap at ~40 paras

    links: list[tuple[str, str]] = []
    for a in soup.find_all("a", href=True):
        text = _clean(a.get_text(" ", strip=True))
        href = a["href"].strip()
        if text and href and not href.startswith("#"):
            links.append((text[:80], href[:200]))

    return ExtractedPage(title=title, headings=headings, body_text=body_text, links=links[:60])

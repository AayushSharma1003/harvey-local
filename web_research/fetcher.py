"""HTTP fetcher with a polite user-agent and robots.txt checks.

Designed for one-off research scrapes, not high-volume crawls. The
caller is expected to respect each site's terms of service.
"""

from __future__ import annotations

import logging
import urllib.parse
from dataclasses import dataclass
from typing import Optional
from urllib.robotparser import RobotFileParser

import httpx


log = logging.getLogger("web_research.fetcher")


USER_AGENT = (
    "HarveyLocalResearchBot/0.1 "
    "(+local sales-agent research; contact: your-local-user)"
)
DEFAULT_TIMEOUT = 10.0
MAX_BYTES = 2 * 1024 * 1024  # 2 MB per page is generous for landing/about pages


@dataclass
class FetchResult:
    url: str
    status: int
    final_url: str
    content_type: str
    text: str
    bytes_read: int
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.status == 200 and self.error is None


def _normalise_url(url: str) -> str:
    if "://" not in url:
        url = "https://" + url.lstrip("/")
    return url


def _can_fetch(url: str, user_agent: str = USER_AGENT) -> bool:
    """Best-effort robots.txt check. Default-allow on any failure."""

    parsed = urllib.parse.urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        with httpx.Client(timeout=5.0, headers={"User-Agent": user_agent}) as c:
            r = c.get(robots_url)
            if r.status_code >= 400:
                return True
            rp.parse(r.text.splitlines())
            return rp.can_fetch(user_agent, url)
    except Exception:
        return True


def fetch(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    user_agent: str = USER_AGENT,
    respect_robots: bool = True,
    allow_redirects: bool = True,
) -> FetchResult:
    url = _normalise_url(url)
    if respect_robots and not _can_fetch(url, user_agent):
        return FetchResult(url=url, status=0, final_url=url, content_type="",
                           text="", bytes_read=0, error="disallowed by robots.txt")
    headers = {"User-Agent": user_agent, "Accept": "text/html,application/xhtml+xml"}
    try:
        with httpx.Client(
            timeout=timeout,
            follow_redirects=allow_redirects,
            headers=headers,
        ) as client:
            r = client.get(url)
            # Honour MAX_BYTES by truncating.
            raw = r.content[:MAX_BYTES]
            encoding = r.encoding or "utf-8"
            text = raw.decode(encoding, errors="replace")
            return FetchResult(
                url=url,
                status=r.status_code,
                final_url=str(r.url),
                content_type=r.headers.get("content-type", ""),
                text=text,
                bytes_read=len(raw),
            )
    except httpx.HTTPError as e:
        log.warning("fetch failed for %s: %s", url, e)
        return FetchResult(url=url, status=0, final_url=url, content_type="",
                           text="", bytes_read=0, error=str(e))

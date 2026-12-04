"""CLI: ``python -m web_research ...``.

Subcommands:

- ``fetch URL``              — fetch a single URL and print the extracted text.
- ``render URL``             — same as fetch but via Playwright.
- ``enrich-prospect ID``     — append a prospect's website content to raw_snippet.
- ``enrich-product ID``      — do the above for every prospect under a product.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from web_research import browser, enrich, extract, fetcher  # noqa: E402


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def cmd_fetch(args) -> int:
    r = fetcher.fetch(args.url, respect_robots=not args.no_robots)
    if not r.ok:
        _print({"ok": False, "status": r.status, "error": r.error})
        return 1
    page = extract.extract(r.text, base_url=r.final_url)
    _print({
        "ok": True,
        "status": r.status,
        "final_url": r.final_url,
        "bytes_read": r.bytes_read,
        "title": page.title,
        "headings": page.headings,
        "snippet": page.as_snippet(),
    })
    return 0


def cmd_render(args) -> int:
    r = browser.render(args.url)
    if not r.ok:
        _print({"ok": False, "error": r.error})
        return 1
    page = extract.extract(r.html, base_url=r.url)
    _print({"ok": True, "title": page.title, "snippet": page.as_snippet()})
    return 0


def cmd_enrich_prospect(args) -> int:
    r = enrich.enrich_prospect(args.prospect_id, use_browser=args.browser)
    _print(r.__dict__)
    return 0 if r.ok else 1


def cmd_enrich_product(args) -> int:
    rs = enrich.enrich_product(args.product_id, limit=args.limit, use_browser=args.browser)
    _print([r.__dict__ for r in rs])
    return 0 if all(r.ok for r in rs) else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="web_research")
    sub = p.add_subparsers(dest="cmd")

    f = sub.add_parser("fetch")
    f.add_argument("url")
    f.add_argument("--no-robots", action="store_true", help="skip robots.txt check")
    f.set_defaults(func=cmd_fetch)

    r = sub.add_parser("render")
    r.add_argument("url")
    r.set_defaults(func=cmd_render)

    ep = sub.add_parser("enrich-prospect")
    ep.add_argument("prospect_id", type=int)
    ep.add_argument("--browser", action="store_true", help="use Playwright")
    ep.set_defaults(func=cmd_enrich_prospect)

    epr = sub.add_parser("enrich-product")
    epr.add_argument("product_id", type=int)
    epr.add_argument("--limit", type=int, default=20)
    epr.add_argument("--browser", action="store_true", help="use Playwright")
    epr.set_defaults(func=cmd_enrich_product)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())

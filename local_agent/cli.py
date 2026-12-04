"""Command-line entry points for the local sales agent.

Usage examples::

    python -m local_agent.cli hardware
    python -m local_agent.cli init
    python -m local_agent.cli demo
    python -m local_agent.cli ollama-check
"""

from __future__ import annotations

import argparse
import json
import sys

from . import db, dataset, features, hardware, ollama_client
from .config import APP_NAME, OLLAMA


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def cmd_hardware(_: argparse.Namespace) -> int:
    _print(hardware.report())
    return 0


def cmd_init(_: argparse.Namespace) -> int:
    db.init()
    print("database initialised at", db.DB_PATH)  # type: ignore[attr-defined]
    return 0


def cmd_ollama_check(_: argparse.Namespace) -> int:
    up = ollama_client.ping()
    _print({
        "host": OLLAMA.host,
        "available": up,
        "configured_model": OLLAMA.model,
        "models_installed": ollama_client.available_models() if up else [],
    })
    return 0 if up else 2


def cmd_demo(args: argparse.Namespace) -> int:
    """End-to-end demo: seed company, ICP, prospects, score, email, reply."""

    db.init()
    print(f"\n== {APP_NAME} — end-to-end demo ==\n")

    if not ollama_client.ping():
        print(
            "Ollama is not running at", OLLAMA.host,
            "\nStart it with `ollama serve` and re-run.",
            file=sys.stderr,
        )
        return 2

    ids = features.create_company_with_product(
        company_name="Northwind Analytics",
        website="https://northwind.example.com",
        description="Observability and anomaly detection for retail supply chains.",
        source_text=(
            "Northwind helps mid-market retailers detect stock-out risk and shrink "
            "across warehouses. Core product is a dashboard that ingests ERP + POS "
            "data and raises alerts a day earlier than human review. Founded 2022, "
            "based in Bengaluru, team of 14."
        ),
        product_name="Northwind Pulse",
        product_one_liner="Stock-out and shrink alerts for retail operations teams.",
        product_details=(
            "Connects to SAP / NetSuite / Zoho Inventory, reads 90 days of history, "
            "surfaces risk cards with suggested re-order actions. Priced per store."
        ),
    )
    print("1. Created company + product:", ids)

    profile = features.generate_business_profile(ids["company_id"])
    print("\n2. Business profile:")
    _print(profile)

    icp = features.generate_product_icp(ids["product_id"])
    print("\n3. Product ICP:")
    _print(icp)

    inserted = dataset.load_sample(ids["product_id"])
    print(f"\n4. Loaded {inserted} sample prospects from data/sample_prospects.json")

    # Take the first two for the live demo.
    prospects = db.list_prospects(ids["product_id"], limit=2)
    for p in prospects:
        pid = p["id"]
        print(f"\n--- Prospect {pid}: {p['company_name']} ---")
        print("5. Research:")
        _print(features.research_prospect(pid))
        print("6. Signals:")
        _print(features.classify_signals(pid))
        print("7. Problem statement:")
        print(features.generate_problem_statement(pid))
        print("8. Score:")
        _print(features.score_prospect(pid))
        print("9. Personalised email:")
        _print(features.generate_email(pid, sender_name="Sam Rao"))

    # Sample reply classification
    reply_id = db.insert_reply(
        prospects[0]["id"],
        sender=prospects[0]["contact_email"],
        subject="Re: stock-out alerts",
        body="Interesting — can you send a one-pager and some pricing? Also, who else uses this in retail?",
    )
    print("\n10. Reply classification:")
    _print(features.classify_reply(reply_id))

    print("\nDone. Logs: data/logs/ollama.log and the `llm_calls` table.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="local_agent")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("hardware").set_defaults(func=cmd_hardware)
    sub.add_parser("init").set_defaults(func=cmd_init)
    sub.add_parser("ollama-check").set_defaults(func=cmd_ollama_check)
    sub.add_parser("demo").set_defaults(func=cmd_demo)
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

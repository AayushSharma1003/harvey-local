"""Smoke test the live Ollama path end-to-end.

Needs ``ollama serve`` running with qwen3:4b or qwen3:8b. Exits with code
0 if every workflow produced a structured response, else prints the
failure and exits non-zero.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from local_agent import db, dataset, features, ollama_client
from local_agent.config import OLLAMA


def _ok(msg: str) -> None:
    print(f"\033[32m[ok]\033[0m {msg}")


def _fail(msg: str) -> int:
    print(f"\033[31m[fail]\033[0m {msg}")
    return 1


def main() -> int:
    if not ollama_client.ping():
        return _fail(f"Ollama is not running at {OLLAMA.host}")

    db.init()
    ids = features.create_company_with_product(
        company_name="Smoke Test Co",
        website="https://smoke.example.com",
        description="Observability for retail supply chains.",
        source_text="Smoke Test Co helps mid-market retailers detect stock risk.",
        product_name="Smoke Pulse",
        product_one_liner="Stock-out alerts for retail ops.",
        product_details="Daily anomaly detection on ERP + POS data.",
    )
    _ok(f"company_id={ids['company_id']} product_id={ids['product_id']}")

    profile = features.generate_business_profile(ids["company_id"])
    assert isinstance(profile, dict) and profile
    _ok(f"business_profile keys: {list(profile)}")

    icp = features.generate_product_icp(ids["product_id"])
    assert isinstance(icp, dict) and "industries" in icp
    _ok(f"icp industries: {icp.get('industries')}")

    n = dataset.load_sample(ids["product_id"])
    _ok(f"loaded {n} sample prospects")

    prospect = db.list_prospects(ids["product_id"])[0]
    pid = prospect["id"]

    research = features.research_prospect(pid)
    _ok(f"research summary: {research.get('summary', '')[:80]}")

    signals = features.classify_signals(pid)
    _ok(f"signals: {signals.get('overall_intent')} with {len(signals.get('signals', []))} items")

    problem = features.generate_problem_statement(pid)
    _ok(f"problem: {problem[:100]}")

    score = features.score_prospect(pid)
    _ok(f"score: {score.get('score')} band={score.get('band')}")

    email = features.generate_email(pid, sender_name="Smoke Bot")
    _ok(f"email subject: {email.get('subject')}")

    rid = db.insert_reply(pid, "contact@example.com", "Re:", "Interesting, send me pricing.")
    cls = features.classify_reply(rid)
    _ok(f"reply intent: {cls.get('intent')}")

    print("\nAll nine workflows completed via local Ollama.")
    print("Log: data/logs/ollama.log, llm_calls table in data/local_agent.db")
    return 0


if __name__ == "__main__":
    sys.exit(main())

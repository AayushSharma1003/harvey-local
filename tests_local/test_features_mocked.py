"""End-to-end feature tests with the Ollama call patched to a stub.

The point of these tests is to prove that each feature wires up prompts,
DB writes and return shapes correctly, without needing a live model.
A separate manual test (scripts/smoke_local.py) covers the real Ollama path.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest


@pytest.fixture()
def fresh_env(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCAL_AGENT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LOCAL_AGENT_LOG_DIR", str(tmp_path))
    monkeypatch.setenv("LOCAL_AGENT_DB", str(tmp_path / "t.db"))
    import importlib

    import local_agent.config as cfg
    import local_agent.db as db
    import local_agent.features as feat
    import local_agent.ollama_client as oc

    importlib.reload(cfg)
    importlib.reload(db)
    importlib.reload(oc)
    importlib.reload(feat)
    db.init()
    return db, feat, oc


def _stub(generate_results):
    """Return a generate_json replacement that yields one result per call."""

    it = iter(generate_results)

    def fake(prompt, *, task, model=None, system=None, temperature=None, max_retries=2):
        return next(it)

    return fake


def test_full_pipeline(fresh_env, monkeypatch):
    db, feat, oc = fresh_env
    responses = [
        {"one_liner": "a", "value_proposition": "b", "key_capabilities": ["x"]},
        {
            "industries": ["Retail — Grocery"],
            "company_size": "50-500",
            "geographies": ["IN"],
            "buyer_titles": ["Head of Supply Chain"],
            "pain_points": ["stock-outs"],
            "trigger_events": ["new ERP"],
            "disqualifiers": ["industrial pumps"],
        },
        {
            "summary": "retail grocer",
            "what_they_do": "runs 18 grocery stores",
            "likely_initiatives": ["daily replenishment"],
            "tech_stack_signals": ["NetSuite"],
            "fit_notes": "strong fit",
        },
        {
            "signals": [{"code": "HIRING_ROLE", "evidence": "Inventory Planner", "confidence": 0.8}],
            "overall_intent": "hot",
        },
        {
            "problem": "lost margin on perishables",
            "cost_of_inaction": "another quarter of shrink",
            "proposed_outcome": "daily automated replenishment",
        },
        {"score": 88, "band": "A", "reasons": ["hot intent"], "disqualifiers_hit": []},
        {
            "subject": "Daily replenishment at Breeze",
            "body": "Hi Ritika, saw you're moving to daily replenishment...",
            "signal_referenced": "HIRING_ROLE Inventory Planner",
        },
        {
            "intent": "positive_interest",
            "sentiment": "positive",
            "next_action": "book a 20-minute call Wednesday morning",
            "reply_snippet": "set up a 20-minute call",
        },
    ]
    monkeypatch.setattr(oc, "generate_json", _stub(responses))
    monkeypatch.setattr(feat, "generate_json", _stub(responses))

    ids = feat.create_company_with_product(
        company_name="Northwind",
        website="x",
        description="y",
        source_text="z",
        product_name="Pulse",
        product_one_liner="l",
        product_details="d",
    )
    feat.generate_business_profile(ids["company_id"])
    feat.generate_product_icp(ids["product_id"])

    pid = db.insert_prospect(
        ids["product_id"],
        {
            "company_name": "Breeze",
            "website": "b.example",
            "industry": "Retail — Grocery",
            "size": "120",
            "country": "IN",
            "contact_name": "Ritika",
            "contact_title": "Head of Supply Chain",
            "contact_email": "r@b.example",
            "raw_snippet": "[SAMPLE DATA] careers Inventory Planner",
        },
    )
    feat.research_prospect(pid)
    feat.classify_signals(pid)
    feat.generate_problem_statement(pid)
    feat.score_prospect(pid)
    feat.generate_email(pid, sender_name="Sam")

    stored = db.get_prospect(pid)
    assert stored["score"] == 88
    assert stored["email_subject"].startswith("Daily replenishment")
    assert json.loads(stored["signals_json"])["overall_intent"] == "hot"

    rid = db.insert_reply(pid, "r@b.example", "Re", "set up a 20-minute call Wed")
    feat.classify_reply(rid)
    r = db.list_replies()[0]
    assert json.loads(r["classification_json"])["intent"] == "positive_interest"

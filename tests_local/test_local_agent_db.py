"""Database layer tests — no Ollama needed."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest


@pytest.fixture()
def tmp_db(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("LOCAL_AGENT_DB", str(db_path))
    monkeypatch.setenv("LOCAL_AGENT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LOCAL_AGENT_LOG_DIR", str(tmp_path))
    import local_agent.config as cfg
    import local_agent.db as db

    importlib.reload(cfg)
    importlib.reload(db)
    db.init(db_path)
    return db


def test_schema_roundtrip(tmp_db):
    db = tmp_db
    cid = db.insert_company("Acme", "acme.example.com", "Widgets co", "notes")
    pid = db.insert_product(cid, "Widget Pro", "makes widgets", "details")
    db.set_business_profile(cid, {"one_liner": "makes widgets"})
    db.set_product_icp(pid, {"industries": ["retail"]})
    assert db.get_company(cid)["name"] == "Acme"
    assert db.get_product(pid)["name"] == "Widget Pro"

    prospect_id = db.insert_prospect(
        pid,
        {
            "company_name": "Beta Corp",
            "website": "beta.example.com",
            "industry": "retail",
            "size": "50",
            "country": "IN",
            "contact_name": "Jo",
            "contact_title": "Ops",
            "contact_email": "jo@beta.example.com",
            "raw_snippet": "[SAMPLE DATA] hiring data analyst",
        },
    )
    db.update_prospect(prospect_id, score=88.0, score_reason="hot")
    assert db.get_prospect(prospect_id)["score"] == 88.0

    reply_id = db.insert_reply(prospect_id, "jo@beta.example.com", "Re: hi", "sure, let's talk")
    db.set_reply_classification(reply_id, {"intent": "positive_interest"})
    replies = db.list_replies()
    assert replies[0]["prospect_id"] == prospect_id


def test_llm_log_and_queue(tmp_db):
    db = tmp_db
    db.log_llm_call(
        model="qwen3:8b",
        task="demo",
        endpoint="http://localhost:11434/api/generate",
        prompt_chars=120,
        response_chars=40,
        duration_ms=800,
        status="ok",
    )
    rows = db.recent_llm_calls()
    assert rows[0]["model"] == "qwen3:8b"
    assert rows[0]["endpoint"].startswith("http://localhost")

    tid = db.enqueue("business_profile", {"company_id": 1})
    assert db.queue_summary() == {"queued": 1}
    db.mark_task(tid, "done")
    assert db.queue_summary() == {"done": 1}

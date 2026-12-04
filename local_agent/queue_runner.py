"""Drain the ``task_queue`` once Ollama is back.

Each enqueued task carries the kind of work and the prospect / company ids
it refers to. The runner calls the matching feature function and marks the
row done.
"""

from __future__ import annotations

import json
import logging
from typing import Callable

from . import db, features, ollama_client


log = logging.getLogger("local_agent.queue")


HANDLERS: dict[str, Callable[[dict], object]] = {
    "business_profile": lambda p: features.generate_business_profile(p["company_id"]),
    "product_icp": lambda p: features.generate_product_icp(p["product_id"]),
    "prospect_research": lambda p: features.research_prospect(p["prospect_id"]),
    "buying_signals": lambda p: features.classify_signals(p["prospect_id"]),
    "problem_statement": lambda p: features.generate_problem_statement(p["prospect_id"]),
    "prospect_score": lambda p: features.score_prospect(p["prospect_id"]),
    "email_draft": lambda p: features.generate_email(
        p["prospect_id"], sender_name=p.get("sender_name", "A seller")
    ),
    "reply_classification": lambda p: features.classify_reply(p["reply_id"]),
}


def drain(max_tasks: int = 50) -> dict:
    """Run queued tasks. Stops on the first Ollama failure so the queue survives."""

    if not ollama_client.ping():
        return {"ran": 0, "left": len(db.pending_tasks()), "status": "ollama_down"}
    ran = 0
    for row in db.pending_tasks(limit=max_tasks):
        payload = json.loads(row["payload_json"])
        handler = HANDLERS.get(row["kind"])
        if handler is None:
            db.mark_task(row["id"], "failed", f"unknown kind {row['kind']}")
            continue
        try:
            handler(payload)
            db.mark_task(row["id"], "done")
            ran += 1
        except ollama_client.OllamaUnavailable as e:
            db.mark_task(row["id"], "queued", str(e))  # keep it queued
            log.warning("Ollama dropped out at task %s; stopping drain", row["id"])
            break
        except Exception as e:  # pylint: disable=broad-except
            db.mark_task(row["id"], "failed", str(e))
    return {"ran": ran, "left": len(db.pending_tasks()), "status": "ok"}

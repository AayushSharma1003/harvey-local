"""FastAPI backend for the local sales agent.

Serves a small JSON API plus a one-page HTML dashboard. All endpoints are
read-mostly; mutations take an explicit POST.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, dataset, embeddings, features, hardware, ollama_client, queue_runner
from .config import APP_NAME, APP_TAGLINE, OLLAMA


log = logging.getLogger("local_agent.app")

# Disable FastAPI's optional telemetry layer: it tries to call into
# opentelemetry-sdk APIs that aren't guaranteed to be installed in this
# local-only environment, and we don't need distributed tracing for a
# single-machine dashboard.
app = FastAPI(
    title=APP_NAME,
    description=APP_TAGLINE,
    version="0.1.0",
    telemetry={
        "tracing": False,
        "metrics": False,
        "logs": False,
        "operation_spans": False,
        "auto_configure": False,
    },
)


WEB = Path(__file__).resolve().parent / "web"
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.on_event("startup")
def _init_db() -> None:
    db.init()


# ---------- UI ----------

@app.get("/", response_class=HTMLResponse)
def index():
    return FileResponse(WEB / "index.html")


# ---------- health ----------

@app.get("/api/health")
def health():
    up = ollama_client.ping()
    rec = hardware.report()
    return {
        "app": APP_NAME,
        "tagline": APP_TAGLINE,
        "ollama": {
            "host": OLLAMA.host,
            "available": up,
            "configured_model": OLLAMA.model,
            "models_installed": ollama_client.available_models() if up else [],
        },
        "embeddings": embeddings.backend().to_dict(),
        "hardware": rec,
        "queue": db.queue_summary(),
    }


@app.get("/api/llm/log")
def llm_log(limit: int = 100):
    return {"calls": db.recent_llm_calls(limit=limit)}


# ---------- companies & products ----------

class CompanyIn(BaseModel):
    company_name: str
    website: str = ""
    description: str = ""
    source_text: str = ""
    product_name: str
    product_one_liner: str = ""
    product_details: str = ""


@app.post("/api/companies")
def create_company(body: CompanyIn):
    return features.create_company_with_product(**body.dict())


@app.get("/api/companies")
def list_companies():
    return {"companies": db.list_companies()}


@app.get("/api/companies/{company_id}")
def get_company(company_id: int):
    c = db.get_company(company_id)
    if not c:
        raise HTTPException(404)
    return c


@app.get("/api/products")
def list_products(company_id: Optional[int] = None):
    return {"products": db.list_products(company_id)}


@app.get("/api/products/{product_id}")
def get_product(product_id: int):
    p = db.get_product(product_id)
    if not p:
        raise HTTPException(404)
    return p


# ---------- workflows ----------

def _run_or_queue(kind: str, payload: dict):
    try:
        return _call(kind, payload)
    except ollama_client.OllamaUnavailable as e:
        task_id = db.enqueue(kind, payload)
        raise HTTPException(
            status_code=503,
            detail={
                "error": "ollama_unavailable",
                "message": str(e),
                "queued_task_id": task_id,
            },
        )


def _call(kind: str, payload: dict):
    if kind == "business_profile":
        return features.generate_business_profile(payload["company_id"])
    if kind == "product_icp":
        return features.generate_product_icp(payload["product_id"])
    if kind == "prospect_research":
        return features.research_prospect(payload["prospect_id"])
    if kind == "buying_signals":
        return features.classify_signals(payload["prospect_id"])
    if kind == "problem_statement":
        return features.generate_problem_statement(payload["prospect_id"])
    if kind == "prospect_score":
        return features.score_prospect(payload["prospect_id"])
    if kind == "email_draft":
        return features.generate_email(
            payload["prospect_id"],
            sender_name=payload.get("sender_name", "A seller"),
            cta=payload.get("cta", "15-minute call"),
        )
    if kind == "reply_classification":
        return features.classify_reply(payload["reply_id"], context=payload.get("context", ""))
    raise ValueError(f"unknown kind {kind}")


@app.post("/api/companies/{company_id}/business_profile")
def api_business_profile(company_id: int):
    return _run_or_queue("business_profile", {"company_id": company_id})


@app.post("/api/products/{product_id}/icp")
def api_product_icp(product_id: int):
    return _run_or_queue("product_icp", {"product_id": product_id})


class ProspectIn(BaseModel):
    company_name: str
    website: str = ""
    industry: str = ""
    size: str = ""
    country: str = ""
    contact_name: str = ""
    contact_title: str = ""
    contact_email: str = ""
    raw_snippet: str = ""


@app.post("/api/products/{product_id}/prospects")
def add_prospect(product_id: int, body: ProspectIn):
    pid = db.insert_prospect(product_id, body.dict())
    return {"prospect_id": pid}


@app.post("/api/products/{product_id}/load_sample")
def load_sample(product_id: int):
    n = dataset.load_sample(product_id)
    return {"inserted": n}


@app.get("/api/prospects")
def list_prospects(product_id: Optional[int] = None, limit: int = 200):
    return {"prospects": db.list_prospects(product_id, limit)}


@app.get("/api/prospects/{prospect_id}")
def get_prospect(prospect_id: int):
    p = db.get_prospect(prospect_id)
    if not p:
        raise HTTPException(404)
    return p


class SearchIn(BaseModel):
    query: str
    product_id: Optional[int] = None
    limit: int = 10


@app.post("/api/prospects/search")
def search_prospects(body: SearchIn):
    return {"results": dataset.search(body.query, body.product_id, body.limit)}


@app.post("/api/prospects/{prospect_id}/research")
def api_research(prospect_id: int):
    return _run_or_queue("prospect_research", {"prospect_id": prospect_id})


@app.post("/api/prospects/{prospect_id}/signals")
def api_signals(prospect_id: int):
    return _run_or_queue("buying_signals", {"prospect_id": prospect_id})


@app.post("/api/prospects/{prospect_id}/problem")
def api_problem(prospect_id: int):
    return _run_or_queue("problem_statement", {"prospect_id": prospect_id})


@app.post("/api/prospects/{prospect_id}/score")
def api_score(prospect_id: int):
    return _run_or_queue("prospect_score", {"prospect_id": prospect_id})


class EmailIn(BaseModel):
    sender_name: str = "A seller"
    cta: str = "15-minute call"


@app.post("/api/prospects/{prospect_id}/email")
def api_email(prospect_id: int, body: EmailIn):
    return _run_or_queue(
        "email_draft",
        {"prospect_id": prospect_id, "sender_name": body.sender_name, "cta": body.cta},
    )


# ---------- replies ----------

class ReplyIn(BaseModel):
    prospect_id: Optional[int] = None
    sender: str = ""
    subject: str = ""
    body: str


@app.post("/api/replies")
def add_reply(body: ReplyIn):
    rid = db.insert_reply(body.prospect_id, body.sender, body.subject, body.body)
    return {"reply_id": rid}


@app.get("/api/replies")
def list_replies():
    return {"replies": db.list_replies()}


@app.post("/api/replies/load_samples")
def load_sample_replies():
    """Insert each row from data/sample_replies.json. Returns the new ids."""

    import json as _json
    from .config import DATA_DIR

    path = DATA_DIR / "sample_replies.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="sample_replies.json not found")
    rows = _json.loads(path.read_text(encoding="utf-8"))
    ids = [
        db.insert_reply(None, r.get("sender", ""), r.get("subject", ""), r.get("body", ""))
        for r in rows
    ]
    return {"ids": ids, "count": len(ids)}


@app.post("/api/replies/{reply_id}/classify")
def api_classify(reply_id: int):
    return _run_or_queue("reply_classification", {"reply_id": reply_id})


# ---------- web research bridge (calls the separate `web_research` package) ----------

@app.post("/api/web_research/enrich_prospect/{prospect_id}")
def api_web_research_prospect(prospect_id: int, use_browser: bool = False):
    """Fetch this prospect's website and append it to raw_snippet.

    This endpoint is the only place the `local_agent` web layer touches
    `web_research`. The import is done inside the handler so the
    isolation guarantee ("local_agent core does not import web_research")
    still holds: the UI composition layer may bridge the two, but every
    AI feature in `local_agent.features` stays unaware of it.
    """

    from web_research import enrich

    try:
        r = enrich.enrich_prospect(prospect_id, use_browser=use_browser)
    except ValueError as e:
        raise HTTPException(404, detail=str(e))
    return r.__dict__


@app.post("/api/web_research/enrich_product/{product_id}")
def api_web_research_product(product_id: int, limit: int = 5, use_browser: bool = False):
    from web_research import enrich

    results = enrich.enrich_product(product_id, limit=limit, use_browser=use_browser)
    return {"results": [r.__dict__ for r in results]}


# ---------- queue ----------

@app.get("/api/queue")
def queue_status():
    return {"pending": db.pending_tasks(), "summary": db.queue_summary()}


@app.post("/api/queue/drain")
def queue_drain():
    return queue_runner.drain()

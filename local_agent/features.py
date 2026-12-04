"""The nine sales-agent workflows.

Every function here is thin: it loads data from SQLite, renders a prompt
from templates in :mod:`local_agent.prompts`, calls the Ollama client and
writes the result back. Deterministic non-LLM behaviour (database writes,
rule-based scoring fallback) lives alongside so each feature degrades
gracefully when Ollama is down.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from . import db, prompts
from .ollama_client import OllamaUnavailable, generate_json


log = logging.getLogger("local_agent.features")


# ---------- 1. Product / company config ----------

def create_company_with_product(
    *,
    company_name: str,
    website: str,
    description: str,
    source_text: str,
    product_name: str,
    product_one_liner: str,
    product_details: str,
) -> dict:
    cid = db.insert_company(company_name, website, description, source_text)
    pid = db.insert_product(cid, product_name, product_one_liner, product_details)
    return {"company_id": cid, "product_id": pid}


# ---------- 2. Business profile ----------

def generate_business_profile(company_id: int) -> dict:
    company = db.get_company(company_id)
    if not company:
        raise ValueError(f"no company {company_id}")
    notes = "\n".join(
        [
            f"Name: {company['name']}",
            f"Website: {company['website'] or ''}",
            f"Description: {company['description'] or ''}",
            "",
            company["source_text"] or "",
        ]
    ).strip()
    profile = generate_json(
        prompts.BUSINESS_PROFILE.format(notes=notes),
        task="business_profile",
        system=prompts.SYSTEM_SALES,
    )
    db.set_business_profile(company_id, profile)
    return profile


# ---------- 3. Product-specific ICP ----------

def generate_product_icp(product_id: int) -> dict:
    product = db.get_product(product_id)
    if not product:
        raise ValueError(f"no product {product_id}")
    company = db.get_company(product["company_id"])
    business_profile = _business_profile(company)
    icp = generate_json(
        prompts.PRODUCT_ICP.format(
            business_profile=json.dumps(business_profile, ensure_ascii=False),
            product_name=product["name"],
            product_one_liner=product["one_liner"] or "",
            product_details=product["details"] or "",
        ),
        task="product_icp",
        system=prompts.SYSTEM_SALES,
    )
    db.set_product_icp(product_id, icp)
    return icp


# ---------- 4. Prospect research from local data ----------

def research_prospect(prospect_id: int) -> dict:
    prospect = db.get_prospect(prospect_id)
    if not prospect:
        raise ValueError(f"no prospect {prospect_id}")
    product = db.get_product(prospect["product_id"])
    icp = _icp(product)
    research = generate_json(
        prompts.PROSPECT_RESEARCH.format(
            raw_data=prospect["raw_snippet"] or "",
            icp=json.dumps(icp, ensure_ascii=False),
        ),
        task="prospect_research",
        system=prompts.SYSTEM_SALES,
    )
    db.update_prospect(prospect_id, research_json=json.dumps(research))
    return research


# ---------- 5. Buying-signal classification ----------

def classify_signals(prospect_id: int) -> dict:
    prospect = db.get_prospect(prospect_id)
    if not prospect:
        raise ValueError(f"no prospect {prospect_id}")
    product = db.get_product(prospect["product_id"])
    icp = _icp(product)
    triggers = icp.get("trigger_events", []) if isinstance(icp, dict) else []
    signals = generate_json(
        prompts.BUYING_SIGNALS.format(
            raw_data=prospect["raw_snippet"] or "",
            trigger_events=", ".join(triggers) or "any buying signal",
        ),
        task="buying_signals",
        system=prompts.SYSTEM_SALES,
    )
    db.update_prospect(prospect_id, signals_json=json.dumps(signals))
    return signals


# ---------- 6. Problem statement ----------

def generate_problem_statement(prospect_id: int) -> str:
    prospect = db.get_prospect(prospect_id)
    if not prospect:
        raise ValueError(f"no prospect {prospect_id}")
    product = db.get_product(prospect["product_id"])
    company = db.get_company(product["company_id"])
    business_profile = _business_profile(company)
    icp = _icp(product)
    research = json.loads(prospect["research_json"] or "{}")
    signals = json.loads(prospect["signals_json"] or "{}")
    pain_points = icp.get("pain_points", []) if isinstance(icp, dict) else []
    result = generate_json(
        prompts.PROBLEM_STATEMENT.format(
            business_profile=json.dumps(business_profile, ensure_ascii=False),
            product_name=product["name"],
            product_one_liner=product["one_liner"] or "",
            pain_points=", ".join(pain_points),
            research=json.dumps(research, ensure_ascii=False),
            signals=json.dumps(signals, ensure_ascii=False),
        ),
        task="problem_statement",
        system=prompts.SYSTEM_SALES,
    )
    problem = result.get("problem", "").strip()
    db.update_prospect(prospect_id, problem_statement=problem)
    return problem


# ---------- 7. Scoring + prioritisation ----------

def score_prospect(prospect_id: int) -> dict:
    prospect = db.get_prospect(prospect_id)
    if not prospect:
        raise ValueError(f"no prospect {prospect_id}")
    product = db.get_product(prospect["product_id"])
    icp = _icp(product)
    research = json.loads(prospect["research_json"] or "{}")
    signals = json.loads(prospect["signals_json"] or "{}")
    try:
        result = generate_json(
            prompts.PROSPECT_SCORE.format(
                icp=json.dumps(icp, ensure_ascii=False),
                research=json.dumps(research, ensure_ascii=False),
                signals=json.dumps(signals, ensure_ascii=False),
            ),
            task="prospect_score",
            system=prompts.SYSTEM_SALES,
        )
    except OllamaUnavailable:
        # Deterministic fallback so prioritisation still works offline from LLM.
        result = _deterministic_score(prospect, icp, signals)
    score = float(result.get("score", 0))
    reason = "; ".join(result.get("reasons", [])) or ""
    db.update_prospect(prospect_id, score=score, score_reason=reason)
    return result


def _deterministic_score(prospect: dict, icp: dict, signals: dict) -> dict:
    """Rule-based fallback — never pretends to be the LLM.

    Any user who sees this answer in the UI will see ``model: 'rule-based'``
    on it; the LLM-call log gets a row with status='fallback' too.
    """

    base = 50
    industries = [i.lower() for i in icp.get("industries", [])] if icp else []
    if prospect.get("industry") and prospect["industry"].lower() in industries:
        base += 15
    hot = (signals or {}).get("overall_intent") == "hot"
    if hot:
        base += 25
    db.log_llm_call(
        model="rule-based",
        task="prospect_score",
        endpoint="local",
        prompt_chars=0,
        response_chars=0,
        duration_ms=0,
        status="fallback",
    )
    band = "A" if base >= 85 else "B" if base >= 70 else "C" if base >= 55 else "D"
    return {
        "score": min(100, base),
        "band": band,
        "reasons": ["rule-based fallback — Ollama was unavailable"],
        "disqualifiers_hit": [],
    }


# ---------- 8. Personalised email ----------

def generate_email(prospect_id: int, *, sender_name: str, cta: str = "15-minute call") -> dict:
    prospect = db.get_prospect(prospect_id)
    if not prospect:
        raise ValueError(f"no prospect {prospect_id}")
    product = db.get_product(prospect["product_id"])
    company = db.get_company(product["company_id"])
    business_profile = _business_profile(company)
    signals = json.loads(prospect["signals_json"] or "{}")
    top_signal = ""
    if isinstance(signals, dict) and signals.get("signals"):
        s0 = signals["signals"][0]
        top_signal = f"{s0.get('code', '')}: {s0.get('evidence', '')}"
    email = generate_json(
        prompts.PERSONALISED_EMAIL.format(
            sender_name=sender_name,
            sender_company=company["name"],
            contact_name=prospect.get("contact_name") or "there",
            contact_title=prospect.get("contact_title") or "",
            prospect_company=prospect["company_name"],
            business_profile=json.dumps(business_profile, ensure_ascii=False),
            product_name=product["name"],
            product_one_liner=product["one_liner"] or "",
            problem_statement=prospect.get("problem_statement") or "",
            top_signal=top_signal or "no strong signal yet",
            cta=cta,
        ),
        task="email_draft",
        system=prompts.SYSTEM_SALES,
    )
    db.update_prospect(
        prospect_id,
        email_subject=email.get("subject", ""),
        email_body=email.get("body", ""),
    )
    return email


# ---------- 9. Reply classification ----------

def classify_reply(reply_id: int, *, context: str = "") -> dict:
    with db.connect() as c:
        row = c.execute("SELECT * FROM replies WHERE id=?", (reply_id,)).fetchone()
    if not row:
        raise ValueError(f"no reply {reply_id}")
    reply = dict(row)
    result = generate_json(
        prompts.REPLY_CLASSIFICATION.format(
            context=context or "cold sales email first touch",
            sender=reply.get("sender") or "unknown",
            reply_body=reply.get("body") or "",
        ),
        task="reply_classification",
        system=prompts.SYSTEM_SALES,
    )
    db.set_reply_classification(reply_id, result)
    return result


# ---------- helpers ----------

def _business_profile(company: Optional[dict]) -> dict:
    if not company:
        return {}
    raw = company.get("business_profile_json")
    if not raw:
        return {
            "one_liner": company.get("description") or "",
            "value_proposition": "",
            "key_capabilities": [],
        }
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def _icp(product: Optional[dict]) -> dict:
    if not product:
        return {}
    raw = product.get("icp_json")
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}

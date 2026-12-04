"""Prompt templates for each sales-agent workflow.

Everything the model is asked for is small, structured, and JSON-first. Each
prompt's SYSTEM line tells qwen3 to skip chain-of-thought (we also strip
<think> blocks in the client).
"""

from __future__ import annotations

SYSTEM_SALES = (
    "You are a precise sales-research assistant. "
    "Always answer with the requested JSON object only. "
    "Do not include markdown fences, commentary, or <think> blocks."
)


BUSINESS_PROFILE = """\
Read the company notes below and return a business profile as JSON.

Company notes:
\"\"\"
{notes}
\"\"\"

Return JSON with exactly these keys:
  "one_liner": short sentence explaining what the company does,
  "value_proposition": 1-2 sentences on the measurable value for the customer,
  "key_capabilities": array of 3-6 short capability phrases,
  "target_segments": array of 2-5 customer segments,
  "differentiators": array of 2-5 points that set this company apart,
  "tone_of_voice": one adjective-led phrase (e.g. "warm, technical, concise").
"""


PRODUCT_ICP = """\
Given the business profile and product, return an Ideal Customer Profile (ICP) as JSON.

Business profile:
{business_profile}

Product:
  name: {product_name}
  one-liner: {product_one_liner}
  details: {product_details}

Return JSON with exactly these keys:
  "industries": array of 3-6 industries,
  "company_size": short range phrase (e.g. "50-500 employees"),
  "geographies": array of regions or countries,
  "buyer_titles": array of 3-6 job titles who would buy or champion this,
  "pain_points": array of 3-6 specific pain points this product solves,
  "trigger_events": array of 3-6 buying-signal events that make a prospect ready,
  "disqualifiers": array of 2-4 situations where this product would NOT fit.
"""


PROSPECT_RESEARCH = """\
We have the raw data below about a prospect company. Summarise it as research notes for a seller.

Raw data (may include website snippet, job postings, press mentions, tech stack):
\"\"\"
{raw_data}
\"\"\"

ICP for reference: {icp}

Return JSON with exactly:
  "summary": 2-3 sentence account summary,
  "what_they_do": one sentence,
  "likely_initiatives": array of 2-4 initiatives this company looks likely to run next,
  "tech_stack_signals": array of named tools / platforms we can see,
  "fit_notes": one or two sentences on why they do (or don't) match the ICP.
"""


BUYING_SIGNALS = """\
Classify the buying signals present in the data below. Only tag what the evidence actually supports.

Prospect raw data:
\"\"\"
{raw_data}
\"\"\"

Trigger events we care about (from the product's ICP): {trigger_events}

Return JSON with exactly:
  "signals": array of objects, each {{"code": one of ["HIRING_ROLE","FUNDING_ROUND","PRODUCT_LAUNCH","TECH_MIGRATION","LEADERSHIP_CHANGE","EXPANSION","COMPLIANCE_PRESSURE","CUSTOMER_COMPLAINT","NONE"], "evidence": short quote, "confidence": 0.0-1.0}}
  "overall_intent": one of "cold", "warming", "hot".
Return an empty signals array if the evidence does not support any. Never invent evidence.
"""


PROBLEM_STATEMENT = """\
Write a sharp, specific problem statement for this prospect.

Business profile: {business_profile}
Product: {product_name} — {product_one_liner}
ICP pain points: {pain_points}
Prospect research: {research}
Observed signals: {signals}

Return JSON with exactly:
  "problem": 2-3 sentence problem statement, tied to a concrete thing we observed,
  "cost_of_inaction": one sentence on what this costs them if they do nothing,
  "proposed_outcome": one sentence on the outcome our product helps them reach.
Do not invent facts. If the evidence is thin, say so plainly in "problem".
"""


PROSPECT_SCORE = """\
Score how good a fit this prospect is for our product. Be strict.

ICP: {icp}
Prospect research: {research}
Signals: {signals}

Return JSON with exactly:
  "score": integer 0-100,
  "band": one of "A","B","C","D" where A = must-contact, D = disqualify,
  "reasons": array of 2-4 short bullets explaining the score,
  "disqualifiers_hit": array of ICP disqualifiers that match this prospect (empty if none).
"""


PERSONALISED_EMAIL = """\
Draft a short, personal first-touch sales email. Max 90 words. No AI clichés
("I hope this finds you well", "In today's fast-paced world", em-dashes used as
drama, excessive adjectives). One idea per paragraph.

From: {sender_name} at {sender_company}
To: {contact_name}, {contact_title} at {prospect_company}

Business profile: {business_profile}
Product: {product_name} — {product_one_liner}
Problem statement: {problem_statement}
Observed signal to reference: {top_signal}
Call-to-action: {cta}

Return JSON with exactly:
  "subject": short subject line (max 7 words),
  "body": the email body, including greeting and sign-off,
  "signal_referenced": short phrase describing which observed fact the email uses.
The body must name one concrete detail about the prospect from the signal.
"""


REPLY_CLASSIFICATION = """\
Classify this reply to a cold sales email.

Original outreach context: {context}
Reply from {sender}:
\"\"\"
{reply_body}
\"\"\"

Return JSON with exactly:
  "intent": one of
    "positive_interest","asked_for_info","meeting_request","objection_price",
    "objection_timing","objection_need","unsubscribe","out_of_office",
    "wrong_person","referral","neutral","negative","other",
  "sentiment": one of "positive","neutral","negative",
  "next_action": short sentence on what the seller should do next,
  "reply_snippet": up to 30 characters quoted from the reply that justifies the intent.
"""

"""Load the pre-downloaded prospect dataset into the database.

The bundled sample set lives at ``data/sample_prospects.json``. Each row is
clearly labelled as ``sample`` in its ``raw_snippet`` so no one mistakes it
for real customer data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from . import db, embeddings
from .config import DATA_DIR


SAMPLE_PATH = DATA_DIR / "sample_prospects.json"


def load_sample(product_id: int, path: Optional[Path] = None) -> int:
    """Insert each prospect row from the sample file against ``product_id``.

    Returns the number of rows inserted. Does nothing if the file is empty.
    """

    source = Path(path) if path else SAMPLE_PATH
    if not source.exists():
        raise FileNotFoundError(f"sample dataset not found at {source}")
    rows = json.loads(source.read_text(encoding="utf-8"))
    inserted = 0
    for r in rows:
        payload = {
            "company_name": r["company_name"],
            "website": r.get("website"),
            "industry": r.get("industry"),
            "size": r.get("size"),
            "country": r.get("country"),
            "contact_name": r.get("contact_name"),
            "contact_title": r.get("contact_title"),
            "contact_email": r.get("contact_email"),
            "raw_snippet": "[SAMPLE DATA] " + (r.get("raw_snippet") or ""),
        }
        db.insert_prospect(product_id, payload)
        inserted += 1
    return inserted


def search(query: str, product_id: Optional[int] = None, limit: int = 10) -> list[dict]:
    """Rank prospects by similarity against ``query`` using local embeddings."""

    prospects = db.list_prospects(product_id=product_id, limit=1000)
    if not prospects:
        return []
    corpus = [
        " | ".join(
            filter(
                None,
                [p.get("company_name"), p.get("industry"), p.get("raw_snippet")],
            )
        )
        for p in prospects
    ]
    ranked = embeddings.rank(query, corpus)
    out = []
    for idx, score in ranked[:limit]:
        p = dict(prospects[idx])
        p["similarity"] = round(score, 3)
        out.append(p)
    return out

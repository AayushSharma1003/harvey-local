"""SQLite layer for the local sales agent.

Schema is kept simple and self-contained so the whole app can be rebuilt by
running the migrations once.
"""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from .config import DB_PATH


SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    website TEXT,
    description TEXT,
    source_text TEXT,
    business_profile_json TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    one_liner TEXT,
    details TEXT,
    icp_json TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS prospects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    company_name TEXT NOT NULL,
    website TEXT,
    industry TEXT,
    size TEXT,
    country TEXT,
    contact_name TEXT,
    contact_title TEXT,
    contact_email TEXT,
    raw_snippet TEXT,
    research_json TEXT,
    signals_json TEXT,
    problem_statement TEXT,
    score REAL,
    score_reason TEXT,
    email_subject TEXT,
    email_body TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prospect_id INTEGER REFERENCES prospects(id) ON DELETE SET NULL,
    sender TEXT,
    subject TEXT,
    body TEXT NOT NULL,
    classification_json TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS llm_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model TEXT NOT NULL,
    task TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    prompt_chars INTEGER,
    response_chars INTEGER,
    duration_ms INTEGER,
    status TEXT NOT NULL,
    error TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS task_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    last_error TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_prospects_product ON prospects(product_id);
CREATE INDEX IF NOT EXISTS idx_prospects_score ON prospects(score DESC);
CREATE INDEX IF NOT EXISTS idx_llm_calls_created ON llm_calls(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_queue_status ON task_queue(status);
"""


def _connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init(path: Path = DB_PATH) -> None:
    with _connect(path) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


@contextmanager
def connect(path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = _connect(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def now() -> float:
    return time.time()


# ---------- companies ----------

def insert_company(name: str, website: str, description: str, source_text: str) -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO companies(name, website, description, source_text, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, website, description, source_text, now()),
        )
        return cur.lastrowid


def set_business_profile(company_id: int, profile: dict) -> None:
    with connect() as c:
        c.execute(
            "UPDATE companies SET business_profile_json=? WHERE id=?",
            (json.dumps(profile), company_id),
        )


def get_company(company_id: int) -> Optional[dict]:
    with connect() as c:
        row = c.execute("SELECT * FROM companies WHERE id=?", (company_id,)).fetchone()
        return dict(row) if row else None


def list_companies() -> list[dict]:
    with connect() as c:
        rows = c.execute("SELECT * FROM companies ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


# ---------- products ----------

def insert_product(company_id: int, name: str, one_liner: str, details: str) -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO products(company_id, name, one_liner, details, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (company_id, name, one_liner, details, now()),
        )
        return cur.lastrowid


def set_product_icp(product_id: int, icp: dict) -> None:
    with connect() as c:
        c.execute(
            "UPDATE products SET icp_json=? WHERE id=?",
            (json.dumps(icp), product_id),
        )


def get_product(product_id: int) -> Optional[dict]:
    with connect() as c:
        row = c.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        return dict(row) if row else None


def list_products(company_id: Optional[int] = None) -> list[dict]:
    with connect() as c:
        if company_id is None:
            rows = c.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM products WHERE company_id=? ORDER BY id DESC",
                (company_id,),
            ).fetchall()
        return [dict(r) for r in rows]


# ---------- prospects ----------

def insert_prospect(product_id: int, data: dict) -> int:
    with connect() as c:
        cur = c.execute(
            """
            INSERT INTO prospects(
                product_id, company_name, website, industry, size, country,
                contact_name, contact_title, contact_email, raw_snippet, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                data["company_name"],
                data.get("website"),
                data.get("industry"),
                data.get("size"),
                data.get("country"),
                data.get("contact_name"),
                data.get("contact_title"),
                data.get("contact_email"),
                data.get("raw_snippet"),
                now(),
            ),
        )
        return cur.lastrowid


def update_prospect(prospect_id: int, **fields) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    with connect() as c:
        c.execute(f"UPDATE prospects SET {cols} WHERE id=?", (*fields.values(), prospect_id))


def get_prospect(prospect_id: int) -> Optional[dict]:
    with connect() as c:
        row = c.execute("SELECT * FROM prospects WHERE id=?", (prospect_id,)).fetchone()
        return dict(row) if row else None


def list_prospects(product_id: Optional[int] = None, limit: int = 500) -> list[dict]:
    with connect() as c:
        if product_id is None:
            rows = c.execute(
                "SELECT * FROM prospects ORDER BY score DESC NULLS LAST, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM prospects WHERE product_id=? "
                "ORDER BY score DESC NULLS LAST, id DESC LIMIT ?",
                (product_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]


# ---------- replies ----------

def insert_reply(prospect_id: Optional[int], sender: str, subject: str, body: str) -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO replies(prospect_id, sender, subject, body, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (prospect_id, sender, subject, body, now()),
        )
        return cur.lastrowid


def set_reply_classification(reply_id: int, classification: dict) -> None:
    with connect() as c:
        c.execute(
            "UPDATE replies SET classification_json=? WHERE id=?",
            (json.dumps(classification), reply_id),
        )


def list_replies(limit: int = 200) -> list[dict]:
    with connect() as c:
        rows = c.execute(
            "SELECT * FROM replies ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


# ---------- llm call log ----------

def log_llm_call(
    model: str,
    task: str,
    endpoint: str,
    prompt_chars: int,
    response_chars: int,
    duration_ms: int,
    status: str,
    error: str = "",
) -> None:
    with connect() as c:
        c.execute(
            "INSERT INTO llm_calls(model, task, endpoint, prompt_chars, response_chars, "
            "duration_ms, status, error, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (model, task, endpoint, prompt_chars, response_chars, duration_ms, status, error, now()),
        )


def recent_llm_calls(limit: int = 100) -> list[dict]:
    with connect() as c:
        rows = c.execute(
            "SELECT * FROM llm_calls ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


# ---------- task queue ----------

def enqueue(kind: str, payload: dict) -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO task_queue(kind, payload_json, status, created_at, updated_at) "
            "VALUES (?, ?, 'queued', ?, ?)",
            (kind, json.dumps(payload), now(), now()),
        )
        return cur.lastrowid


def pending_tasks(limit: int = 50) -> list[dict]:
    with connect() as c:
        rows = c.execute(
            "SELECT * FROM task_queue WHERE status='queued' ORDER BY id ASC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def mark_task(task_id: int, status: str, error: str = "") -> None:
    with connect() as c:
        c.execute(
            "UPDATE task_queue SET status=?, last_error=?, attempts=attempts+1, updated_at=? WHERE id=?",
            (status, error, now(), task_id),
        )


def queue_summary() -> dict:
    with connect() as c:
        rows = c.execute(
            "SELECT status, COUNT(*) c FROM task_queue GROUP BY status"
        ).fetchall()
        return {r["status"]: r["c"] for r in rows}

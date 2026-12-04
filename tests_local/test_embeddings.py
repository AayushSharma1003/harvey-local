"""Embedding backend tests.

We don't require sentence-transformers to be installed for these tests to
pass — the fallback path is just as important. If MiniLM *is* present,
we also verify it returns the expected 384-dim vector and higher
similarity for semantically-related phrases than for unrelated ones.
"""

from __future__ import annotations

import pytest

from local_agent import embeddings


def test_backend_reports_a_known_shape():
    b = embeddings.backend()
    assert b.name in {"sentence-transformers", "overlap"}
    assert isinstance(b.cache_dir, str)
    if b.name == "sentence-transformers":
        assert b.dim == 384, f"expected MiniLM 384-dim, got {b.dim}"
    else:
        assert b.dim == 0


def test_rank_orders_by_relevance():
    docs = [
        "we sell inventory anomaly detection for retail supply chains",
        "we build bespoke wedding cakes in Dublin",
        "stock-out and shrink alerts for retail operations teams",
    ]
    ranked = embeddings.rank("retail supply chain stock out alerts", docs)
    assert ranked[0][0] in (0, 2), f"expected a retail doc first, got {ranked}"
    # The wedding cakes one should rank last.
    assert ranked[-1][0] == 1


def test_overlap_fallback_is_deterministic(monkeypatch):
    # Force the overlap path even if ST is installed.
    monkeypatch.setattr(embeddings, "_st_model", lambda: None)
    assert embeddings.backend().name == "overlap"
    s1 = embeddings.similarity("stock out alerts", "stock out alerts")
    s2 = embeddings.similarity("stock out alerts", "cheese sandwich")
    assert s1 > s2

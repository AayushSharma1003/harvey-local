"""Optional local embeddings via sentence-transformers.

Used for prospect similarity search over the pre-downloaded dataset. The
model (all-MiniLM-L6-v2) is MIT-licensed. If torch / the model is not
available we fall back to a trivial token-overlap score so the dataset
search still works.
"""

from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import Iterable, Optional, Sequence

from .config import EMBEDDING_MODEL


_tokenize = re.compile(r"[a-z0-9]+").findall


@lru_cache(maxsize=1)
def _model():
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        return SentenceTransformer(EMBEDDING_MODEL)
    except Exception:
        return None


def encode(texts: Sequence[str]) -> Optional[list[list[float]]]:
    m = _model()
    if m is None:
        return None
    return m.encode(list(texts), normalize_embeddings=True).tolist()


def similarity(a: str, b: str) -> float:
    m = _model()
    if m is None:
        return _overlap_similarity(a, b)
    import numpy as np  # type: ignore

    va, vb = m.encode([a, b], normalize_embeddings=True)
    return float(np.dot(va, vb))


def _overlap_similarity(a: str, b: str) -> float:
    ta = set(_tokenize(a.lower()))
    tb = set(_tokenize(b.lower()))
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    return inter / math.sqrt(len(ta) * len(tb))


def rank(query: str, docs: Iterable[str]) -> list[tuple[int, float]]:
    """Return (index, score) pairs sorted descending."""

    docs = list(docs)
    m = _model()
    if m is None:
        scores = [_overlap_similarity(query, d) for d in docs]
    else:
        import numpy as np  # type: ignore

        vecs = m.encode([query] + docs, normalize_embeddings=True)
        q, body = vecs[0], vecs[1:]
        scores = [float(np.dot(q, v)) for v in body]
    return sorted(enumerate(scores), key=lambda x: x[1], reverse=True)

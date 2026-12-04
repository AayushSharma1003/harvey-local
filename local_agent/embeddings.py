"""Local embeddings via sentence-transformers.

The default and recommended backend is ``sentence-transformers/all-MiniLM-L6-v2``
(Apache 2.0, ~90 MB). The model weights are cached inside
``data/models/embeddings/`` so the whole app stays offline after the first
download.

If the library is missing (user skipped the optional install) we fall back
to a token-overlap score, **clearly labelled** so no one mistakes it for
semantic similarity. The fallback is deterministic and does not call out.
"""

from __future__ import annotations

import logging
import math
import os
import re
import threading
from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable, Optional, Sequence

from .config import EMBEDDING_CACHE_DIR, EMBEDDING_MODEL


log = logging.getLogger("local_agent.embeddings")


_tokenize = re.compile(r"[a-z0-9]+").findall
_load_lock = threading.Lock()


@dataclass
class EmbeddingBackend:
    name: str          # 'sentence-transformers' or 'overlap'
    model: str         # model id for ST, 'token-overlap' otherwise
    dim: int           # vector dimension; 0 for overlap
    cache_dir: str     # cache directory on disk

    def to_dict(self) -> dict:
        return {"name": self.name, "model": self.model, "dim": self.dim, "cache_dir": self.cache_dir}


@lru_cache(maxsize=1)
def _st_model():
    """Load sentence-transformers lazily, under a lock to avoid races."""

    try:
        with _load_lock:
            from sentence_transformers import SentenceTransformer  # type: ignore

            # Force cache to our repo folder, so an offline reviewer can see
            # exactly what was downloaded.
            os.environ.setdefault("HF_HOME", str(EMBEDDING_CACHE_DIR))
            os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(EMBEDDING_CACHE_DIR))
            model = SentenceTransformer(EMBEDDING_MODEL, cache_folder=str(EMBEDDING_CACHE_DIR))
            log.info(
                "sentence-transformers loaded: model=%s cache=%s dim=%d",
                EMBEDDING_MODEL, EMBEDDING_CACHE_DIR, _embed_dim(model),
            )
            return model
    except Exception as e:  # pylint: disable=broad-except
        log.warning(
            "sentence-transformers unavailable (%s). Falling back to token overlap. "
            "Install with: pip install sentence-transformers",
            e,
        )
        return None


def _embed_dim(model) -> int:
    # Newer sentence-transformers renamed the method; support both.
    for name in ("get_embedding_dimension", "get_sentence_embedding_dimension"):
        fn = getattr(model, name, None)
        if callable(fn):
            try:
                return int(fn())
            except Exception:  # pylint: disable=broad-except
                continue
    return 0


def backend() -> EmbeddingBackend:
    """Report which backend is in use. Rendered in the dashboard."""

    m = _st_model()
    if m is None:
        return EmbeddingBackend("overlap", "token-overlap", 0, str(EMBEDDING_CACHE_DIR))
    return EmbeddingBackend(
        "sentence-transformers",
        EMBEDDING_MODEL,
        _embed_dim(m),
        str(EMBEDDING_CACHE_DIR),
    )


def warm() -> EmbeddingBackend:
    """Force a load so the model downloads now rather than on first query."""

    _st_model.cache_clear()
    return backend()


def encode(texts: Sequence[str]) -> Optional[list[list[float]]]:
    m = _st_model()
    if m is None:
        return None
    return m.encode(list(texts), normalize_embeddings=True).tolist()


def similarity(a: str, b: str) -> float:
    m = _st_model()
    if m is None:
        return _overlap_similarity(a, b)
    import numpy as np  # type: ignore

    va, vb = m.encode([a, b], normalize_embeddings=True)
    return float(np.dot(va, vb))


def rank(query: str, docs: Iterable[str]) -> list[tuple[int, float]]:
    """Return ``(index, score)`` pairs sorted descending.

    Uses MiniLM when available; the `backend()` function tells callers which
    path they are on so the UI can label results honestly.
    """

    docs = list(docs)
    m = _st_model()
    if m is None:
        scores = [_overlap_similarity(query, d) for d in docs]
    else:
        import numpy as np  # type: ignore

        vecs = m.encode([query] + docs, normalize_embeddings=True)
        q, body = vecs[0], vecs[1:]
        scores = [float(np.dot(q, v)) for v in body]
    return sorted(enumerate(scores), key=lambda x: x[1], reverse=True)


# --------- fallback ---------

def _overlap_similarity(a: str, b: str) -> float:
    ta = set(_tokenize(a.lower()))
    tb = set(_tokenize(b.lower()))
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    return inter / math.sqrt(len(ta) * len(tb))

"""Download and cache the embedding model so the app runs offline.

Invoked by ``setup.ps1`` / ``setup.sh``. Safe to run more than once; the
sentence-transformers library will reuse the cached files after the first
pull.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from local_agent import embeddings  # noqa: E402


def main() -> int:
    backend = embeddings.warm()
    data = backend.to_dict()
    if backend.name == "sentence-transformers":
        # A tiny encode makes sure the full weights are on disk and loadable.
        vec = embeddings.encode(["hello local world"])
        assert vec and len(vec[0]) == backend.dim
        data["smoke_ok"] = True
    else:
        data["smoke_ok"] = False
        data["note"] = (
            "sentence-transformers not installed. "
            "Install it with: pip install sentence-transformers"
        )
    print(json.dumps(data, indent=2))
    return 0 if backend.name == "sentence-transformers" else 1


if __name__ == "__main__":
    sys.exit(main())

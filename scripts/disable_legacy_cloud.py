"""Rename the legacy Sellbird / Harvey CLI entry points so they can't run.

The cloud-dependent shims live in ``sellbird/`` and ``harvey/``. We don't
delete them because they document the original design — but we also don't
want them to accidentally run during the offline acceptance test.

Running this script replaces the ``sellbird`` and ``harvey`` console
scripts with short refusals pointing at ``python -m local_agent``.
"""

from __future__ import annotations

import sys
from pathlib import Path


REPLACEMENT = '''"""Disabled in the Harvey Local build — see docs/ARCHITECTURE.md."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    print(
        "This CLI is disabled in the Harvey Local build because its "
        "inference backends depend on Claude Code or Codex.\\n"
        "Run the local sales agent instead:\\n\\n"
        "    python -m local_agent        # start the FastAPI dashboard\\n"
        "    python -m local_agent.cli demo  # run the end-to-end demo\\n"
        "\\nSee docs/OFFLINE_TEST.md for the offline acceptance test.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
'''


TARGETS = [
    Path("sellbird") / "cli.py",
    Path("harvey") / "cli.py",
]


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    patched = 0
    for rel in TARGETS:
        p = root / rel
        if not p.exists():
            continue
        backup = p.with_suffix(".py.cloud.bak")
        if not backup.exists():
            backup.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
        p.write_text(REPLACEMENT, encoding="utf-8")
        print(f"disabled {rel} (original at {backup.relative_to(root)})")
        patched += 1
    print(f"done — {patched} entry points replaced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

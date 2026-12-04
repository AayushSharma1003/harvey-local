# Legacy / quarantined upstream Harvey code

Everything in this folder is the original upstream Harvey (now called
Sellbird) implementation. **Harvey Local does not import from it** and
pip install does not ship it (see `pyproject.toml` — only
`local_agent/` and `web_research/` are included).

It is kept on disk, read-only, for two reasons:

1. **Licence audit.** Reviewers can see the upstream source and the
   `LICENSE` file we inherit.
2. **Prior art.** The architecture of the heartbeat loop, email writer
   and reply handler shaped the local re-implementation under
   `local_agent/features.py`.

## Why it isn't shipped

The upstream code's AI backend is Claude Code (and optionally Codex),
both paid cloud services. The EDXSO assignment forbids any paid or
cloud LLM dependency, so these modules can't be part of the runnable
build.

## Contents

- `sellbird/` — the full Sellbird Python package (brain, heartbeat,
  dashboard, agents, integrations).
- `harvey/` — a thin compatibility shim that re-exports the old
  `harvey` CLI name.
- `prompts/`, `skills/` — the markdown prompt and skill library used
  by the original agents.
- `sellbird.yaml` — the upstream sample config file.
- `tests/` — the upstream test suite. It depends on `pytest-asyncio`,
  `aiosqlite`, `pyyaml`, `aiosmtplib` and a Claude Code stand-in, and
  is **not** run by Harvey Local's `pytest tests_local/` checks.
- `disable_legacy_cloud.py`, `diagnose_overpass.py` — leftover helpers
  from the upstream project.

## Do not run from here

The console scripts (`sellbird`, `harvey`) are no longer installed by
`pip install`. Trying to run them from this folder will fail because
the package is no longer on `sys.path` after install. This is by
design — a reviewer should not be able to accidentally trigger a
Claude Code call.

If you need to look at the upstream app standalone, clone the original
repository separately:

- https://github.com/ethanplusai/harvey

## Related docs

- `../docs/ARCHITECTURE.md` — how `local_agent/` extends the shape of
  the original Harvey workflow (heartbeat → research → write → send)
  with a strict local-only inference path.
- `../docs/COST_AND_DEPENDENCIES.md` — the zero-cost guarantee and
  how to verify it.

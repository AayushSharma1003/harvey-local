"""`python -m local_agent` — start the FastAPI server."""

from __future__ import annotations

import argparse

import uvicorn

from . import db


def main() -> None:
    parser = argparse.ArgumentParser(prog="local_agent")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    db.init()
    uvicorn.run("local_agent.app:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()

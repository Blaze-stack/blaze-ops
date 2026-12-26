from __future__ import annotations

import argparse
import asyncio

import uvicorn

from .api import app
from .config import get_settings
from .storage import EventStore
from .sync import run_sync_loop, sync_once


def main() -> None:
    parser = argparse.ArgumentParser(description="Chainlog Search API")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("sync", help="Run one sync from Chainlog Server")
    subparsers.add_parser("worker", help="Run periodic sync loop")
    serve_parser = subparsers.add_parser("serve", help="Serve the FastAPI app")
    serve_parser.add_argument("--host", default="0.0.0.0")
    serve_parser.add_argument("--port", default=8000, type=int)

    args = parser.parse_args()
    settings = get_settings()
    store = EventStore(settings.sqlite_path)

    if args.command == "sync":
        result = asyncio.run(sync_once(settings, store))
        print(result.model_dump_json())
    elif args.command == "worker":
        asyncio.run(run_sync_loop(settings, store))
    elif args.command == "serve":
        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()

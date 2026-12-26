from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from typing import Any, Optional, Sequence

from .client import MeshRelayClient, MeshRelayError
from .config import ClientConfig, load_profiles, resolve_config
from .formatting import format_message, format_messages, format_verify


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mesh-relay", description="CLI client for Mesh Relay.")
    parser.add_argument("--url", help="Relay base URL. Env: MESH_RELAY_URL.")
    parser.add_argument("--room", help="Room name. Env: MESH_RELAY_ROOM.")
    parser.add_argument("--sender", help="Sender display name. Env: MESH_RELAY_SENDER.")
    parser.add_argument("--post-secret", help="Optional post secret. Env: MESH_RELAY_POST_SECRET.")
    parser.add_argument("--profile", default="default", help="Profile name from profiles.json.")
    parser.add_argument("--profiles-file", help="Path to profiles JSON file.")
    parser.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout in seconds.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")

    subparsers = parser.add_subparsers(dest="command", required=True)

    post = subparsers.add_parser("post", help="Post a message to a room.")
    post.add_argument("content", nargs="?", help="Message content. Reads stdin when omitted.")

    list_cmd = subparsers.add_parser("list", help="List room messages.")
    list_cmd.add_argument("--after", type=int, help="Only show messages after this sequence.")
    list_cmd.add_argument("--limit", type=int, default=100, help="Maximum messages to fetch.")

    subparsers.add_parser("verify", help="Verify a room hash chain.")

    listen = subparsers.add_parser("listen", help="Listen for room messages over WebSocket.")
    listen.add_argument(
        "--poll",
        action="store_true",
        help="Use HTTP polling instead of WebSocket.",
    )
    listen.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds.")
    listen.add_argument("--after", type=int, default=None, help="Start listening after this sequence.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        profiles = load_profiles_from_args(args)
        config = resolve_config(args=args, profiles=profiles)
        client = MeshRelayClient(config.base_url, post_secret=config.post_secret, timeout=args.timeout)
        return run_command(args, config, client)
    except (ValueError, MeshRelayError, KeyboardInterrupt) as exc:
        if isinstance(exc, KeyboardInterrupt):
            print("\nStopped.", file=sys.stderr)
            return 130
        print(f"error: {exc}", file=sys.stderr)
        return 1


def load_profiles_from_args(args: argparse.Namespace) -> dict[str, dict[str, Any]]:
    if args.profiles_file:
        from pathlib import Path

        return load_profiles(Path(args.profiles_file))
    return load_profiles()


def run_command(args: argparse.Namespace, config: ClientConfig, client: MeshRelayClient) -> int:
    if args.command == "post":
        content = args.content if args.content is not None else sys.stdin.read()
        result = client.post_message(config.room, config.sender, content)
        print(json.dumps(result, indent=2, sort_keys=True) if args.json else format_message(result))
        return 0
    if args.command == "list":
        result = client.list_messages(config.room, after=args.after, limit=args.limit)
        print(format_messages(result.get("messages", []), as_json=args.json))
        return 0
    if args.command == "verify":
        result = client.verify_room(config.room)
        print(format_verify(result, as_json=args.json))
        return 0 if result.get("valid") else 2
    if args.command == "listen":
        if args.poll:
            poll_messages(client, config.room, after=args.after, interval=args.interval, as_json=args.json)
            return 0
        asyncio.run(listen_websocket(client, config.room, as_json=args.json))
        return 0
    raise ValueError(f"unknown command: {args.command}")


async def listen_websocket(client: MeshRelayClient, room: str, *, as_json: bool = False) -> None:
    try:
        import websockets
    except ImportError as exc:
        raise ValueError(
            "WebSocket listening requires the optional dependency. "
            "Install with: pip install 'mesh-relay-client[listen]' or use --poll."
        ) from exc

    async with websockets.connect(client.websocket_url(room)) as websocket:
        async for raw in websocket:
            payload = json.loads(raw)
            message = payload.get("message", payload)
            print(json.dumps(payload, indent=2, sort_keys=True) if as_json else format_message(message), flush=True)


def poll_messages(
    client: MeshRelayClient,
    room: str,
    *,
    after: Optional[int],
    interval: float,
    as_json: bool = False,
) -> None:
    cursor = after
    while True:
        result = client.list_messages(room, after=cursor, limit=100)
        messages = result.get("messages", [])
        for message in messages:
            print(json.dumps(message, sort_keys=True) if as_json else format_message(message), flush=True)
            sequence = message.get("sequence")
            if isinstance(sequence, int):
                cursor = max(cursor or 0, sequence)
        time.sleep(max(0.25, interval))


if __name__ == "__main__":
    raise SystemExit(main())

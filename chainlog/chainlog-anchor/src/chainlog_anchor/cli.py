from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional

from .core import anchor_loop, anchor_once, verify_local
from .crypto import AnchorError, HmacSigner, generate_ed25519_key, load_hmac_secret_file, load_signer_from_key_file


def env(name: str) -> Optional[str]:
    value = os.environ.get(name)
    return value if value else None


def positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chainlog-anchor",
        description="Sign and store Chainlog /verify head anchors.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    generate = subcommands.add_parser("generate-key", help="Generate an Ed25519 signing key file.")
    generate.add_argument("--key-path", default=env("CHAINLOG_ANCHOR_KEY_PATH"), required=env("CHAINLOG_ANCHOR_KEY_PATH") is None)
    generate.add_argument("--key-id", default=env("CHAINLOG_ANCHOR_KEY_ID") or "chainlog-anchor-ed25519")
    generate.add_argument("--overwrite", action="store_true")

    anchor = subcommands.add_parser("anchor", help="Create Chainlog anchors.")
    anchor_subcommands = anchor.add_subparsers(dest="anchor_command", required=True)
    add_anchor_args(anchor_subcommands.add_parser("once", help="Create one anchor and exit."))
    add_anchor_args(anchor_subcommands.add_parser("loop", help="Create anchors forever at an interval."))

    verify = subcommands.add_parser("verify-local", help="Verify local JSONL signatures and hash chain.")
    verify.add_argument("--input", default=env("CHAINLOG_ANCHOR_OUTPUT"), required=env("CHAINLOG_ANCHOR_OUTPUT") is None)
    verify.add_argument("--hmac-secret", default=env("CHAINLOG_ANCHOR_SECRET"))
    verify.add_argument("--hmac-secret-file")

    return parser


def add_anchor_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--chainlog-url", default=env("CHAINLOG_URL"), required=env("CHAINLOG_URL") is None)
    parser.add_argument("--output", default=env("CHAINLOG_ANCHOR_OUTPUT") or "anchors.jsonl")
    parser.add_argument("--key-path", default=env("CHAINLOG_ANCHOR_KEY_PATH"))
    parser.add_argument("--hmac-secret", default=env("CHAINLOG_ANCHOR_SECRET"))
    parser.add_argument("--hmac-secret-file")
    parser.add_argument("--key-id", default=env("CHAINLOG_ANCHOR_KEY_ID") or "chainlog-anchor-hmac")
    parser.add_argument("--interval", type=positive_float, default=float(env("CHAINLOG_ANCHOR_INTERVAL") or 300))
    parser.add_argument("--post-url", default=env("CHAINLOG_ANCHOR_POST_URL"))
    parser.add_argument("--timeout", type=positive_float, default=10.0)


def signer_from_args(args: argparse.Namespace):
    methods = [bool(args.key_path), bool(args.hmac_secret), bool(args.hmac_secret_file)]
    if sum(methods) != 1:
        raise AnchorError("Provide exactly one signing method: --key-path, --hmac-secret, or --hmac-secret-file")
    if args.key_path:
        return load_signer_from_key_file(Path(args.key_path), key_id_override=args.key_id if args.key_id != "chainlog-anchor-hmac" else None)
    if args.hmac_secret_file:
        return HmacSigner(load_hmac_secret_file(Path(args.hmac_secret_file)), args.key_id)
    return HmacSigner(str(args.hmac_secret).encode("utf-8"), args.key_id)


def hmac_secret_from_verify_args(args: argparse.Namespace) -> Optional[bytes]:
    if args.hmac_secret and args.hmac_secret_file:
        raise AnchorError("Use only one of --hmac-secret or --hmac-secret-file")
    if args.hmac_secret_file:
        return load_hmac_secret_file(Path(args.hmac_secret_file))
    if args.hmac_secret:
        return str(args.hmac_secret).encode("utf-8")
    return None


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "generate-key":
            result = generate_ed25519_key(Path(args.key_path), args.key_id, overwrite=args.overwrite)
            print(f"Generated Ed25519 key: {args.key_path}")
            print(f"Key id: {result['key_id']}")
            print(f"Public key: {result['public_key']}")
            return 0

        if args.command == "anchor":
            signer = signer_from_args(args)
            output = Path(args.output)
            if args.anchor_command == "once":
                record = anchor_once(args.chainlog_url, output, signer, post_url=args.post_url, timeout=args.timeout)
                print(f"Anchored {record['head_hash']} at {record['observed_at']} to {output}")
                return 0
            anchor_loop(args.chainlog_url, output, signer, args.interval, post_url=args.post_url, timeout=args.timeout)
            return 0

        if args.command == "verify-local":
            count = verify_local(Path(args.input), hmac_secret=hmac_secret_from_verify_args(args))
            print(f"Verified {count} anchor(s) in {args.input}")
            return 0

        parser.error("unknown command")
        return 2
    except AnchorError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

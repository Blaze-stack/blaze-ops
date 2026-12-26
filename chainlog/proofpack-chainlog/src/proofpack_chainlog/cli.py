from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .manifest import (
    ManifestError,
    create_manifest,
    inspect_manifest,
    publish_manifest_summary,
    verify_manifest,
    write_manifest,
)


def resolve_secret(args: argparse.Namespace) -> str:
    if getattr(args, "hmac_secret", None):
        return args.hmac_secret
    env_name = getattr(args, "secret_env", "PROOFPACK_HMAC_SECRET")
    secret = os.environ.get(env_name, "")
    if not secret:
        raise ManifestError(f"HMAC secret missing; set {env_name} or pass --hmac-secret")
    return secret


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="proofpack-chainlog",
        description="Hash files, create signed proof manifests, verify them, and publish public-safe summaries.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create", help="Create a signed manifest pack")
    create_parser.add_argument("paths", nargs="+", type=Path, help="Files or folders to include")
    create_parser.add_argument("-o", "--output", type=Path, default=Path("proofpack-manifest.json"))
    create_parser.add_argument("--base", type=Path, default=Path.cwd(), help="Base directory for relative manifest paths")
    create_parser.add_argument("--signer-id", required=True, help="Public signer identifier")
    create_parser.add_argument("--secret-env", default="PROOFPACK_HMAC_SECRET", help="Environment variable holding HMAC secret")
    create_parser.add_argument("--hmac-secret", help="HMAC secret; prefer --secret-env for regular use")

    verify_parser = subparsers.add_parser("verify", help="Verify file hashes and manifest signature")
    verify_parser.add_argument("manifest", type=Path)
    verify_parser.add_argument("--base", type=Path, default=Path.cwd(), help="Base directory containing files")
    verify_parser.add_argument("--secret-env", default="PROOFPACK_HMAC_SECRET", help="Environment variable holding HMAC secret")
    verify_parser.add_argument("--hmac-secret", help="HMAC secret; prefer --secret-env for regular use")

    publish_parser = subparsers.add_parser("publish", help="POST a public-safe summary to Chainlog /events")
    publish_parser.add_argument("manifest", type=Path)
    publish_parser.add_argument("--server-url", required=True, help="Chainlog server base URL")
    publish_parser.add_argument("--timeout", type=float, default=10.0)

    inspect_parser = subparsers.add_parser("inspect", help="Print manifest metadata without reading file contents")
    inspect_parser.add_argument("manifest", type=Path)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "create":
            secret = resolve_secret(args)
            manifest = create_manifest(args.paths, args.base, args.signer_id, secret)
            write_manifest(manifest, args.output)
            print(json.dumps({"ok": True, "output": str(args.output), "root_hash": manifest["root_hash"], "files": len(manifest["files"])}, indent=2))
            return 0

        if args.command == "verify":
            secret = resolve_secret(args)
            result = verify_manifest(args.manifest, args.base, secret)
            print(json.dumps(result.__dict__, indent=2, sort_keys=True))
            return 0 if result.ok else 1

        if args.command == "publish":
            result = publish_manifest_summary(args.manifest, args.server_url, args.timeout)
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0

        if args.command == "inspect":
            print(json.dumps(inspect_manifest(args.manifest), indent=2, sort_keys=True))
            return 0

    except ManifestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

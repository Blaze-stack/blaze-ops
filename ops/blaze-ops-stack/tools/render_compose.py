from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_manifest(path: Path) -> dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    validate_manifest(manifest)
    return manifest


def validate_manifest(manifest: dict[str, Any]) -> None:
    if not manifest.get("services"):
        raise ValueError("manifest requires at least one service")

    names = set()
    ports = set()
    for service in manifest["services"]:
        name = service.get("name")
        if not name or name in names:
            raise ValueError(f"service names must be unique and non-empty: {name!r}")
        names.add(name)

        port = service.get("port")
        if not isinstance(port, int) or port < 1 or port > 65535 or port in ports:
            raise ValueError(f"service {name} has an invalid or duplicate port: {port!r}")
        ports.add(port)

        context = service.get("context")
        if not context:
            raise ValueError(f"service {name} requires a build context")

        for dependency in service.get("depends_on", []):
            if dependency not in names and dependency not in {item.get("name") for item in manifest["services"]}:
                raise ValueError(f"service {name} depends on unknown service {dependency}")


def render_compose(manifest: dict[str, Any]) -> str:
    lines = [
        "services:",
    ]
    for service in manifest["services"]:
        lines.extend(render_service(service))
    volumes = manifest.get("volumes", [])
    if volumes:
        lines.append("volumes:")
        for volume in volumes:
            lines.append(f"  {volume}:")
    return "\n".join(lines) + "\n"


def render_service(service: dict[str, Any]) -> list[str]:
    name = service["name"]
    context = service["context"]
    port = service["port"]
    container_port = service.get("container_port", 8000)
    lines = [
        f"  {name}:",
        f"    build: ./{context}",
        f"    container_name: {name}",
        "    restart: unless-stopped",
        "    ports:",
        f"      - \"{port}:{container_port}\"",
    ]

    environment = service.get("environment", {})
    if environment:
        lines.append("    environment:")
        for key in sorted(environment):
            lines.append(f"      {key}: \"{environment[key]}\"")

    depends_on = service.get("depends_on", [])
    if depends_on:
        lines.append("    depends_on:")
        for dependency in depends_on:
            lines.append(f"      - {dependency}")

    volumes = service.get("volumes", [])
    if volumes:
        lines.append("    volumes:")
        for volume in volumes:
            lines.append(f"      - {volume}")

    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render docker-compose.generated.yml from stack-manifest.json")
    parser.add_argument("--manifest", type=Path, default=Path("stack-manifest.json"))
    parser.add_argument("--output", type=Path, default=Path("docker-compose.generated.yml"))
    args = parser.parse_args(argv)

    manifest = load_manifest(args.manifest)
    args.output.write_text(render_compose(manifest), encoding="utf-8")
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

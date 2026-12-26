#!/usr/bin/env sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
MANIFEST="$ROOT/stack-manifest.json"
VENDOR="$ROOT/vendor"

mkdir -p "$VENDOR"

python3 - "$MANIFEST" "$ROOT" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text())
root = Path(sys.argv[2])
for service in manifest["services"]:
    target = root / service["context"]
    if target.exists():
        print(f"updating {service['name']}")
        subprocess.check_call(["git", "-C", str(target), "pull", "--ff-only"])
    else:
        print(f"cloning {service['name']}")
        subprocess.check_call(["git", "clone", service["repo"], str(target)])
PY

python3 "$ROOT/tools/render_compose.py" --manifest "$MANIFEST" --output "$ROOT/docker-compose.generated.yml"

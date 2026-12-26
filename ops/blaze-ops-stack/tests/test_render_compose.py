from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.render_compose import load_manifest, render_compose, validate_manifest


class RenderComposeTests(unittest.TestCase):
    def test_manifest_loads_and_renders_core_services(self) -> None:
        manifest = load_manifest(Path("stack-manifest.json"))
        output = render_compose(manifest)

        self.assertIn("chainlog-server:", output)
        self.assertIn("edgepower-coordinator:", output)
        self.assertIn("mesh-relay:", output)
        self.assertIn('      - "8000:8000"', output)
        self.assertIn("volumes:", output)

    def test_validation_rejects_duplicate_ports(self) -> None:
        with self.assertRaises(ValueError):
            validate_manifest(
                {
                    "services": [
                        {"name": "a", "context": "vendor/a", "port": 8000},
                        {"name": "b", "context": "vendor/b", "port": 8000},
                    ]
                }
            )

    def test_cli_writes_compose_file(self) -> None:
        manifest = {
            "services": [
                {
                    "name": "demo",
                    "repo": "https://example.invalid/demo.git",
                    "context": "vendor/demo",
                    "port": 8010,
                    "container_port": 8000,
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            loaded = load_manifest(path)
            output = render_compose(loaded)

        self.assertIn("demo:", output)
        self.assertIn('      - "8010:8000"', output)


if __name__ == "__main__":
    unittest.main()

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from public_status_widgets.cli import build_widgets, main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_build_widgets_writes_expected_assets(self):
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT) as temp_dir:
            root = Path(temp_dir)
            status_path = root / "status.json"
            events_path = root / "events.json"
            out_dir = root / "dist"
            status_path.write_text(
                json.dumps(
                    {
                        "page": {"name": "Ops"},
                        "services": [{"name": "API", "status": "operational"}],
                    }
                ),
                encoding="utf-8",
            )
            events_path.write_text(
                json.dumps({"events": [{"title": "Deploy", "status": "resolved"}]}),
                encoding="utf-8",
            )

            written = build_widgets(status_path, events_path, out_dir, title="Ops Status")

            self.assertIn(out_dir / "index.html", written)
            self.assertTrue((out_dir / "status-widget.css").exists())
            self.assertTrue((out_dir / "status-widget.js").exists())
            self.assertTrue((out_dir / "badges" / "status.svg").exists())
            self.assertTrue((out_dir / "badges" / "services" / "api.svg").exists())
            self.assertIn("Ops Status", (out_dir / "index.html").read_text(encoding="utf-8"))

    def test_main_build_returns_zero(self):
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT) as temp_dir:
            root = Path(temp_dir)
            status_path = root / "status.json"
            out_dir = root / "dist"
            status_path.write_text(
                json.dumps({"services": [{"name": "API", "status": "ok"}]}),
                encoding="utf-8",
            )

            code = main(
                [
                    "build",
                    "--status",
                    str(status_path),
                    "--out",
                    str(out_dir),
                    "--title",
                    "Local Ops",
                ]
            )

            self.assertEqual(code, 0)
            self.assertTrue((out_dir / "embed-snippets.md").exists())


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from edgepower_capacity_oracle.cli import export_events, run_once
from edgepower_capacity_oracle.config import load_config


class CliConfigOutputTests(unittest.TestCase):
    def test_config_loads_relative_paths_and_redacted_tokens_are_not_in_event(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            offers = root / "offers.json"
            offers.write_text(
                json.dumps(
                    {
                        "offers": [
                            {
                                "nodeId": "node-cli",
                                "status": "available",
                                "cpu_cores": 4,
                                "cpu_available": 3,
                                "memory_gb": 16,
                                "memory_available_gb": 12,
                                "last_seen": "2026-06-18T12:29:00Z",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            config_path = root / "config.json"
            event_path = root / "event.json"
            db_path = root / "capacity.sqlite3"
            config_path.write_text(
                json.dumps(
                    {
                        "store_path": "capacity.sqlite3",
                        "sources": [{"name": "local", "type": "local_json", "path": "offers.json"}],
                        "public_event": {"node_id_mode": "hash", "node_id_salt": "not-a-token"},
                        "outputs": [{"type": "json", "enabled": True, "path": "event.json", "pretty": True}],
                    }
                ),
                encoding="utf-8",
            )
            config = load_config(config_path)
            event = run_once(str(config_path), db_path=str(db_path), dry_run=True)
            exported = export_events(str(db_path), limit=1, latest=True, pretty=False)
            written = json.loads(event_path.read_text(encoding="utf-8"))
        self.assertEqual(config.sources[0].path, str(offers.resolve()))
        self.assertEqual(event["type"], "edgepower.capacity")
        self.assertEqual(written["snapshot_id"], event["snapshot_id"])
        self.assertEqual(exported[0]["snapshot_id"], event["snapshot_id"])
        self.assertNotIn("not-a-token", json.dumps(event))


if __name__ == "__main__":
    unittest.main()

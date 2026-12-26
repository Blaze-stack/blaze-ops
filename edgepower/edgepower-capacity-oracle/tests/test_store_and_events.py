from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from edgepower_capacity_oracle.config import ScoringConfig
from edgepower_capacity_oracle.events import build_capacity_event, public_node_id
from edgepower_capacity_oracle.models import CapacityOffer
from edgepower_capacity_oracle.scorer import assess_offers
from edgepower_capacity_oracle.store import SQLiteStore


class StoreAndEventTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 6, 18, 12, 30, tzinfo=timezone.utc)
        self.config = ScoringConfig(stale_after_seconds=300)

    def assessments(self):
        offers = [
            CapacityOffer(
                source="test",
                node_id="node-secret-hostname",
                status="available",
                cpu_total=16,
                cpu_available=12,
                memory_total_gb=64,
                memory_available_gb=32,
                price_hour_usd=0.25,
                updated_at=self.now - timedelta(seconds=30),
                observed_at=self.now,
            ),
            CapacityOffer(
                source="test",
                node_id="node-stale",
                status="available",
                cpu_total=8,
                cpu_available=8,
                memory_total_gb=32,
                memory_available_gb=32,
                price_hour_usd=0.2,
                updated_at=self.now - timedelta(seconds=1000),
                observed_at=self.now,
            ),
        ]
        return assess_offers(offers, self.config, self.now)

    def test_event_payload_is_public_safe_and_hashed(self) -> None:
        event = build_capacity_event(self.assessments(), self.now, node_id_mode="hash", node_id_salt="salt")
        text = json.dumps(event)
        self.assertEqual(event["type"], "edgepower.capacity")
        self.assertTrue(event["safety"]["public_safe"])
        self.assertNotIn("node-secret-hostname", text)
        self.assertNotIn("Authorization", text)
        self.assertIn("public_node_id", event["rankings"][0])

    def test_public_node_id_plain_rejects_ip_addresses(self) -> None:
        self.assertTrue(public_node_id("10.0.0.1", mode="plain").startswith("node_"))
        self.assertEqual(public_node_id("edge-node-01", mode="plain"), "edge-node-01")

    def test_sqlite_store_saves_and_exports_events(self) -> None:
        assessments = self.assessments()
        event = build_capacity_event(assessments, self.now, node_id_mode="hash")
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(str(Path(tmp) / "capacity.sqlite3"))
            snapshot_id = store.save_snapshot(assessments, event)
            latest = store.latest_event()
            exported = store.export_events(limit=5)
        self.assertEqual(snapshot_id, event["snapshot_id"])
        self.assertEqual(latest["snapshot_id"], event["snapshot_id"])
        self.assertEqual(exported[0]["type"], "edgepower.capacity")


if __name__ == "__main__":
    unittest.main()

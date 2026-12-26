from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from edgepower_capacity_oracle.config import ScoringConfig
from edgepower_capacity_oracle.models import CapacityOffer
from edgepower_capacity_oracle.scorer import assess_offers, detect_overloaded, detect_stale


class ScoringAndStalenessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 6, 18, 12, 30, tzinfo=timezone.utc)
        self.config = ScoringConfig(stale_after_seconds=300, overload_load_threshold=0.9, min_available_ratio=0.12)

    def offer(self, node_id: str, **kwargs) -> CapacityOffer:
        fields = {
            "source": "test",
            "node_id": node_id,
            "status": "available",
            "cpu_total": 16,
            "cpu_available": 12,
            "memory_total_gb": 64,
            "memory_available_gb": 48,
            "gpu_total": 0,
            "gpu_available": 0,
            "price_hour_usd": 0.5,
            "reliability": 0.95,
            "network_mbps": 1000,
            "updated_at": self.now - timedelta(seconds=60),
            "observed_at": self.now,
        }
        fields.update(kwargs)
        return CapacityOffer(**fields)

    def test_scores_and_ranks_available_capacity(self) -> None:
        strong = self.offer("strong", cpu_available=14, memory_available_gb=56, price_hour_usd=0.4)
        weak = self.offer("weak", cpu_available=2, memory_available_gb=4, price_hour_usd=0.9)
        ranked = assess_offers([weak, strong], self.config, self.now)
        self.assertEqual(ranked[0].offer.node_id, "strong")
        self.assertGreater(ranked[0].score, ranked[1].score)
        self.assertEqual(ranked[0].rank, 1)

    def test_detects_stale_nodes(self) -> None:
        stale = self.offer("stale", updated_at=self.now - timedelta(seconds=301))
        missing = self.offer("missing", updated_at=None)
        self.assertTrue(detect_stale(stale, self.config, self.now))
        self.assertTrue(detect_stale(missing, self.config, self.now))

    def test_detects_overloaded_nodes(self) -> None:
        overloaded = self.offer("hot", cpu_load=0.95)
        low_capacity = self.offer("low", cpu_available=0.5, memory_available_gb=1)
        self.assertEqual(detect_overloaded(overloaded, self.config)[0], True)
        self.assertEqual(detect_overloaded(low_capacity, self.config)[0], True)

    def test_stale_and_overloaded_are_penalized(self) -> None:
        healthy = self.offer("healthy")
        stale_hot = self.offer("stale-hot", cpu_load=0.95, updated_at=self.now - timedelta(seconds=600))
        ranked = assess_offers([stale_hot, healthy], self.config, self.now)
        self.assertEqual(ranked[0].offer.node_id, "healthy")
        self.assertIn("stale_heartbeat", ranked[1].reasons)
        self.assertIn("high_cpu_load", ranked[1].reasons)


if __name__ == "__main__":
    unittest.main()

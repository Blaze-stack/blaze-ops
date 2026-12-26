from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from edgepower_capacity_oracle.config import SourceConfig
from edgepower_capacity_oracle.normalizer import normalize_payload
from edgepower_capacity_oracle.sources import HttpJsonSource, LocalJsonSource


class SourceAndNormalizationTests(unittest.TestCase):
    def test_local_json_source_reads_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "offers.json"
            path.write_text(json.dumps({"offers": [{"nodeId": "node-a", "cpu": {"cores": 8}}]}), encoding="utf-8")
            result = LocalJsonSource(SourceConfig(name="local", type="local_json", path=str(path))).fetch()
        self.assertEqual(result.source, "local")
        self.assertEqual(result.payload["offers"][0]["nodeId"], "node-a")

    def test_http_source_parses_json_without_live_network(self) -> None:
        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

            def read(self) -> bytes:
                return b'{"nodes":[{"node_id":"node-http","cpu_cores":4}]}'

        with mock.patch("urllib.request.urlopen", return_value=Response()) as urlopen:
            result = HttpJsonSource(SourceConfig(name="api", type="http", url="https://example.test/nodes")).fetch()
        self.assertEqual(result.payload["nodes"][0]["node_id"], "node-http")
        self.assertEqual(urlopen.call_count, 1)

    def test_normalizes_marketplace_shape(self) -> None:
        observed = datetime(2026, 6, 18, 12, 30, tzinfo=timezone.utc)
        offers = normalize_payload(
            "marketplace",
            {
                "offers": [
                    {
                        "id": "offer-1",
                        "nodeId": "node-a",
                        "region": "us-central",
                        "status": "available",
                        "cpu": {"cores": 16, "available": 12},
                        "memory": {"gb": 64, "availableGb": 48},
                        "gpu": {"count": 1, "available": 1, "model": "RTX 4090"},
                        "price": {"hourlyUsd": 0.42},
                        "lastSeen": "2026-06-18T12:29:00Z",
                    }
                ]
            },
            observed,
        )
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0].node_id, "node-a")
        self.assertEqual(offers[0].cpu_available, 12)
        self.assertEqual(offers[0].memory_available_gb, 48)
        self.assertEqual(offers[0].gpu_model, "RTX 4090")

    def test_normalizes_coordinator_shape_with_memory_mb(self) -> None:
        observed = datetime(2026, 6, 18, 12, 30, tzinfo=timezone.utc)
        offers = normalize_payload(
            "coordinator",
            {
                "nodes": [
                    {
                        "node_id": "node-b",
                        "state": "online",
                        "capacity": {
                            "cpu_cores": 8,
                            "free_cpu_cores": 3,
                            "memory_mb": 32768,
                            "free_memory_mb": 12288,
                        },
                        "heartbeat_at": "2026-06-18T12:29:40Z",
                    }
                ]
            },
            observed,
        )
        self.assertEqual(offers[0].status, "available")
        self.assertEqual(offers[0].memory_total_gb, 32)
        self.assertEqual(offers[0].memory_available_gb, 12)


if __name__ == "__main__":
    unittest.main()

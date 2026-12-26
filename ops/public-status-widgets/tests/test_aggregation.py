import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from public_status_widgets.aggregators import aggregate_status, is_active_event, slugify


class AggregationTests(unittest.TestCase):
    def test_aggregate_uses_worst_service_when_summary_is_absent(self):
        aggregate = aggregate_status(
            {
                "page": {"name": "Ops"},
                "services": [
                    {"name": "API", "status": "operational", "uptime": 99.9},
                    {"name": "Queue", "status": "partial_outage", "uptime": 98.0},
                    {"name": "Docs", "status": "maintenance"},
                ],
            },
            [],
        )

        self.assertEqual(aggregate["overall_status"], "partial_outage")
        self.assertEqual(aggregate["counts"]["maintenance"], 1)
        self.assertEqual(aggregate["uptime_average"], 98.95)

    def test_aggregate_tracks_active_and_recent_events(self):
        aggregate = aggregate_status(
            {"services": [{"name": "API", "status": "operational"}]},
            [
                {
                    "title": "Old resolved",
                    "status": "resolved",
                    "started_at": "2026-06-17T10:00:00Z",
                    "resolved_at": "2026-06-17T10:05:00Z",
                },
                {
                    "title": "New monitoring",
                    "status": "monitoring",
                    "started_at": "2026-06-18T10:00:00Z",
                },
            ],
        )

        self.assertEqual(aggregate["active_incident_count"], 1)
        self.assertEqual(aggregate["recent_events"][0]["title"], "New monitoring")

    def test_is_active_event_treats_resolved_at_as_inactive(self):
        self.assertFalse(is_active_event({"status": "monitoring", "resolved_at": "now"}))
        self.assertFalse(is_active_event({"status": "closed"}))
        self.assertTrue(is_active_event({"status": "monitoring"}))

    def test_slugify_is_url_safe(self):
        self.assertEqual(slugify("Chainlog Ingest!"), "chainlog-ingest")


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from public_status_widgets.aggregators import aggregate_status
from public_status_widgets.svg_badge import (
    render_badge,
    render_overall_badge,
    render_service_badges,
)


class SvgBadgeTests(unittest.TestCase):
    def test_render_badge_escapes_text(self):
        svg = render_badge("status", "<bad>", "#000")

        self.assertIn("<svg", svg)
        self.assertIn("&lt;bad&gt;", svg)
        self.assertNotIn("<bad>", svg)

    def test_render_overall_badge_uses_aggregate_status(self):
        aggregate = aggregate_status(
            {
                "summary": {"status": "degraded", "message": "Slow queue"},
                "services": [{"name": "Queue", "status": "degraded"}],
            },
            [],
        )

        svg = render_overall_badge(aggregate)

        self.assertIn("status: Degraded", svg)
        self.assertIn("#bf8700", svg)

    def test_render_service_badges_keys_by_slug(self):
        aggregate = aggregate_status(
            {"services": [{"name": "Chainlog Ingest", "status": "maintenance"}]},
            [],
        )

        badges = render_service_badges(aggregate)

        self.assertIn("chainlog-ingest", badges)
        self.assertIn("Maintenance", badges["chainlog-ingest"])


if __name__ == "__main__":
    unittest.main()

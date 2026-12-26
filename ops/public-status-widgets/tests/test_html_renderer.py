import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from public_status_widgets.aggregators import aggregate_status
from public_status_widgets.html_renderer import (
    render_embed_page,
    render_status_widget,
    render_widget_css,
    render_widget_js,
)


class HtmlRendererTests(unittest.TestCase):
    def test_render_widget_escapes_untrusted_text(self):
        aggregate = aggregate_status(
            {
                "page": {"name": "<script>bad()</script>"},
                "summary": {"message": "<b>unsafe</b>"},
                "services": [{"name": "<API>", "status": "operational"}],
            },
            [{"title": "<incident>", "status": "monitoring", "summary": "<img>"}],
        )

        html = render_status_widget(aggregate)

        self.assertIn("&lt;API&gt;", html)
        self.assertIn("&lt;b&gt;unsafe&lt;/b&gt;", html)
        self.assertNotIn("<API>", html)
        self.assertNotIn("<img>", html)

    def test_render_embed_page_links_static_assets(self):
        aggregate = aggregate_status(
            {"page": {"name": "Ops"}, "services": [{"name": "API", "status": "operational"}]},
            [],
        )
        html = render_embed_page(aggregate)

        self.assertIn('href="status-widget.css"', html)
        self.assertIn('src="status-widget.js"', html)
        self.assertIn('id="public-status-data"', html)

    def test_render_embed_page_contains_parseable_json_data(self):
        aggregate = aggregate_status(
            {"page": {"name": "Ops <main>"}, "services": [{"name": "API", "status": "operational"}]},
            [],
        )
        html = render_embed_page(aggregate)

        match = re.search(
            r'<script type="application/json" id="public-status-data">(.*?)</script>',
            html,
        )

        self.assertIsNotNone(match)
        payload = json.loads(match.group(1))
        self.assertEqual(payload["overall_status"], "operational")
        self.assertNotIn("&quot;", match.group(1))

    def test_resolved_events_render_inactive_without_resolved_at(self):
        aggregate = aggregate_status(
            {"services": [{"name": "API", "status": "operational"}]},
            [{"title": "Resolved deploy", "status": "resolved"}],
        )

        html = render_status_widget(aggregate)

        self.assertIn('class="psw-event" data-active="false"', html)

    def test_css_and_js_are_present(self):
        self.assertIn(".psw-widget", render_widget_css())
        self.assertIn("public-status-data", render_widget_js())


if __name__ == "__main__":
    unittest.main()

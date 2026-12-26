from __future__ import annotations

import unittest

from chainmesh_tui.render import render_items, render_verification
from chainmesh_tui.verifier import verify_chain


class RenderTests(unittest.TestCase):
    def test_render_items_table(self) -> None:
        output = render_items(
            "Chainlog events",
            [{"time": "2026-06-18T12:00:00Z", "id": "evt-1", "type": "deploy"}],
            columns=["time", "id", "type"],
            width=80,
        )

        self.assertIn("Chainlog events (1)", output)
        self.assertIn("| time", output)
        self.assertIn("evt-1", output)

    def test_render_verification_failed(self) -> None:
        report = verify_chain([{"hash": "a"}, {"prev": "wrong", "hash": "b"}])
        output = render_verification(report)

        self.assertIn("Status: FAILED", output)
        self.assertIn("Gaps: 1", output)
        self.assertIn("index 1", output)


if __name__ == "__main__":
    unittest.main()

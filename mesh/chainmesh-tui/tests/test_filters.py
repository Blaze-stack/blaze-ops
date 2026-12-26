from __future__ import annotations

import unittest

from chainmesh_tui.filters import filter_items, matches_query


class FilterTests(unittest.TestCase):
    def test_search_all_fields(self) -> None:
        self.assertTrue(matches_query({"type": "Deploy", "actor": "Edie"}, "deploy"))
        self.assertFalse(matches_query({"type": "Deploy"}, "relay"))

    def test_search_specific_nested_field(self) -> None:
        item = {"payload": {"message": "queue drained"}, "actor": "edie"}

        self.assertTrue(matches_query(item, "drained", fields=["payload.message"]))
        self.assertFalse(matches_query(item, "edie", fields=["payload.message"]))

    def test_time_filters_and_limit(self) -> None:
        items = [
            {"time": "2026-06-18T10:00:00Z", "id": 1},
            {"time": "2026-06-18T11:00:00Z", "id": 2},
            {"time": "2026-06-18T12:00:00Z", "id": 3},
        ]

        result = filter_items(items, since="2026-06-18T10:30:00Z", until="2026-06-18T12:00:00Z", limit=1)

        self.assertEqual(result, [{"time": "2026-06-18T11:00:00Z", "id": 2}])


if __name__ == "__main__":
    unittest.main()

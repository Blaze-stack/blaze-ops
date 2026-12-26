from __future__ import annotations

import unittest

from chainmesh_tui.verifier import find_hash, find_prev, verify_chain


class VerifierTests(unittest.TestCase):
    def test_valid_chain(self) -> None:
        report = verify_chain(
            [
                {"hash": "a"},
                {"prev": "a", "hash": "b"},
                {"prev": "b", "hash": "c"},
            ]
        )

        self.assertTrue(report.ok)
        self.assertEqual(report.checked, 2)
        self.assertEqual(report.first_hash, "a")
        self.assertEqual(report.last_hash, "c")
        self.assertEqual(report.missing_prev_indexes, [0])

    def test_detects_gap_and_duplicate(self) -> None:
        report = verify_chain(
            [
                {"hash": "a"},
                {"prev": "wrong", "hash": "b"},
                {"prev": "b", "hash": "b"},
            ]
        )

        self.assertFalse(report.ok)
        self.assertEqual(len(report.gaps), 1)
        self.assertEqual(report.gaps[0].index, 1)
        self.assertEqual(report.duplicates, ["b"])

    def test_finds_nested_chain_fields(self) -> None:
        item = {"chain": {"previous_hash": "a", "record_hash": "b"}}

        self.assertEqual(find_prev(item), "a")
        self.assertEqual(find_hash(item), "b")


if __name__ == "__main__":
    unittest.main()

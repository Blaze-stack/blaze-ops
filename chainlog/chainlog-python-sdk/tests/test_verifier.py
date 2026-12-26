import unittest

from chainlog_sdk import verify_chain_links


class VerifierTests(unittest.TestCase):
    def test_verifies_newest_first_feed(self):
        events = [
            {"hash": "h3", "prev_hash": "h2"},
            {"hash": "h2", "prev_hash": "h1"},
            {"hash": "h1", "prev_hash": ""},
        ]

        result = verify_chain_links(events)

        self.assertTrue(result.ok)
        self.assertEqual("newest-first", result.orientation)
        self.assertEqual(2, result.checked_links)

    def test_verifies_chronological_feed_when_requested(self):
        events = [
            {"hash": "h1", "prev_hash": ""},
            {"hash": "h2", "prev_hash": "h1"},
            {"hash": "h3", "prev_hash": "h2"},
        ]

        result = verify_chain_links(events, newest_first=False)

        self.assertTrue(result.ok)
        self.assertEqual("chronological", result.orientation)

    def test_reports_mismatch(self):
        result = verify_chain_links(
            [
                {"hash": "h3", "prev_hash": "wrong"},
                {"hash": "h2", "prev_hash": "h1"},
            ],
            newest_first=True,
        )

        self.assertFalse(result.ok)
        self.assertEqual(1, len(result.mismatches))

    def test_missing_hashes_fail_closed(self):
        result = verify_chain_links([{"kind": "deploy", "message": "done"}])

        self.assertFalse(result.ok)
        self.assertEqual(1, result.missing_hashes)


if __name__ == "__main__":
    unittest.main()


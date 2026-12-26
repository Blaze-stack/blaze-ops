import unittest

from machine_fleet_agent.telemetry import build_event


class TelemetryTests(unittest.TestCase):
    def test_event_shape_excludes_common_private_identifiers(self):
        event = build_event("node-1", ("/definitely-not-real-machine-fleet-path",))
        rendered = str(event).lower()

        self.assertEqual(event["kind"], "machine.health")
        self.assertEqual(event["node_id"], "node-1")
        self.assertIn("metadata", event)
        self.assertNotIn("hostname", rendered)
        self.assertNotIn("username", rendered)
        self.assertNotIn("environment", rendered)
        self.assertNotIn("command", rendered)
        self.assertNotIn("ip_address", rendered)

    def test_missing_disk_path_reports_error_without_crashing(self):
        event = build_event("node-1", ("/definitely-not-real-machine-fleet-path",))
        disk = event["metadata"]["disks"][0]

        self.assertEqual(disk["path"], "/definitely-not-real-machine-fleet-path")
        self.assertIn("error", disk)


if __name__ == "__main__":
    unittest.main()

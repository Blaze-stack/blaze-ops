import os
import unittest
from unittest.mock import patch

from machine_fleet_agent.config import config_from_args, parse_path_env


class ConfigTests(unittest.TestCase):
    def test_defaults_are_privacy_preserving(self):
        with patch.dict(os.environ, {}, clear=True):
            config = config_from_args(["--once"])

        self.assertEqual(config.node_id, "anonymous")
        self.assertIsNone(config.chainlog_url)
        self.assertFalse(config.loop)
        self.assertGreater(len(config.paths), 0)

    def test_flags_override_environment(self):
        with patch.dict(
            os.environ,
            {
                "CHAINLOG_URL": "https://env.example",
                "NODE_ID": "env-node",
                "MACHINE_FLEET_INTERVAL": "30",
            },
            clear=True,
        ):
            config = config_from_args(
                [
                    "--chainlog-url",
                    "https://flag.example",
                    "--node-id",
                    "flag-node",
                    "--interval",
                    "5",
                    "--loop",
                    "--path",
                    "/tmp",
                ]
            )

        self.assertEqual(config.chainlog_url, "https://flag.example")
        self.assertEqual(config.node_id, "flag-node")
        self.assertEqual(config.interval, 5)
        self.assertTrue(config.loop)
        self.assertEqual(config.paths, ("/tmp",))

    def test_path_env_uses_platform_separator(self):
        with patch("sys.platform", "linux"):
            self.assertEqual(parse_path_env("/:/var"), ["/", "/var"])


if __name__ == "__main__":
    unittest.main()

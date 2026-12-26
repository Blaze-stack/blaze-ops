from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from chainmesh_tui.config import ConfigError, load_config


class ConfigTests(unittest.TestCase):
    def test_loads_active_profile_and_defaults(self) -> None:
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            path = Path(directory) / "chainmesh.json"
            path.write_text(
                json.dumps(
                    {
                        "active_profile": "dev",
                        "profiles": {
                            "dev": {
                                "chainlog": {"base_url": "http://chainlog"},
                                "mesh": {"base_url": "http://mesh"},
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )

            config = load_config(path)
            profile = config.profile()

            self.assertEqual(profile.name, "dev")
            self.assertEqual(profile.require_chainlog().endpoint("events"), "/events")
            self.assertEqual(profile.require_mesh().endpoint("messages"), "/rooms/{room}/messages")

    def test_rejects_missing_base_url(self) -> None:
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            path = Path(directory) / "chainmesh.json"
            path.write_text(
                json.dumps({"profiles": {"bad": {"chainlog": {"endpoints": {"events": "/e"}}}}}),
                encoding="utf-8",
            )

            with self.assertRaises(ConfigError):
                load_config(path)


if __name__ == "__main__":
    unittest.main()

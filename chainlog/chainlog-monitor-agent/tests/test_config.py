from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from chainlog_monitor_agent.config import ConfigError, load_config, parse_config


class ConfigTests(unittest.TestCase):
    def test_loads_http_tcp_and_disabled_redacted_outputs(self):
        config = parse_config(
            {
                "settings": {"timeout_seconds": 2, "history_file": "history.jsonl"},
                "monitors": [
                    {"name": "web", "type": "http", "url": "https://example.com/health", "expected_statuses": [200, 204]},
                    {"name": "tls", "type": "tcp", "host": "example.com", "port": 443},
                ],
                "outputs": [
                    {"type": "console", "send": "all"},
                    {
                        "type": "discord",
                        "enabled": False,
                        "webhook_url": "https://discord.com/api/webhooks/REDACTED/REDACTED",
                    },
                ],
            }
        )
        self.assertEqual(len(config.monitors), 2)
        self.assertEqual(config.monitors[0].expected_statuses, [200, 204])
        self.assertEqual(config.outputs[0].send, "all")

    def test_load_config_resolves_relative_history_to_config_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(
                json.dumps(
                    {
                        "settings": {"history_file": "local.jsonl"},
                        "monitors": [{"name": "web", "type": "http", "url": "https://example.com"}],
                    }
                ),
                encoding="utf-8",
            )
            config = load_config(str(path))
            self.assertEqual(config.settings.history_file, str(Path(tmp) / "local.jsonl"))

    def test_rejects_tcp_cidr_and_ranges(self):
        bad_hosts = ["10.0.0.0/24", "*.example.com", "10.0.0.1-10.0.0.9"]
        for host in bad_hosts:
            with self.subTest(host=host):
                with self.assertRaises(ConfigError):
                    parse_config({"monitors": [{"name": "bad", "type": "tcp", "host": host, "port": 80}]})

    def test_rejects_enabled_redacted_discord_webhook(self):
        with self.assertRaises(ConfigError):
            parse_config(
                {
                    "monitors": [{"name": "web", "type": "http", "url": "https://example.com"}],
                    "outputs": [
                        {
                            "type": "discord",
                            "enabled": True,
                            "webhook_url": "https://discord.com/api/webhooks/REDACTED/REDACTED",
                        }
                    ],
                }
            )

    def test_rejects_head_with_content_check(self):
        with self.assertRaises(ConfigError):
            parse_config(
                {
                    "monitors": [
                        {
                            "name": "head",
                            "type": "http",
                            "url": "https://example.com",
                            "method": "HEAD",
                            "expect_text": "ok",
                        }
                    ]
                }
            )


if __name__ == "__main__":
    unittest.main()

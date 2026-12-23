import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import staging_monitor as monitor


class Response(io.BytesIO):
    status = 200


class MonitoringTests(unittest.TestCase):
    def test_disabled_no_probe_or_credentials(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(sys, "argv", ["monitor", "--state", "ignored"]), patch.object(monitor, "monitor") as call, patch("builtins.print"):
            self.assertEqual(monitor.main(), 0)
            call.assert_not_called()

    def test_fixed_local_endpoint(self):
        urls = []
        self.assertTrue(monitor.probe(lambda u: urls.append(u) or Response()))
        self.assertEqual(urls, ["http://127.0.0.1:8001/openapi.json"])
        self.assertFalse(monitor.probe(lambda u: (_ for _ in ()).throw(OSError("confidential path"))))

    def test_transitions_and_repeated_failures(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state"
            alerts = []
            def run(t, ok):
                return monitor.monitor(path, lambda: ok, lambda state: alerts.append(state) or True, t)["notification"]
            self.assertEqual(run(0, True), "suppressed")
            self.assertEqual(run(1, False), "sent")
            self.assertEqual(run(20, True), "suppressed")
            self.assertEqual(run(901, True), "sent")
            self.assertEqual(run(1801, False), "sent")
            self.assertEqual(run(20000, False), "suppressed")
            self.assertEqual(run(23401, False), "sent")
            self.assertEqual(alerts, [False, True, False, False])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_failed_send_is_rate_limited(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state"
            args = path, lambda: False, lambda _: False
            self.assertEqual(monitor.monitor(*args, now=1)["notification"], "failed")
            self.assertEqual(monitor.monitor(*args, now=2)["notification"], "suppressed")
            self.assertEqual(monitor.monitor(*args, now=901)["notification"], "failed")

    def test_telegram_mocked_and_redacted(self):
        token = "123:" + "a" * 30
        captured = []
        send = monitor.telegram_sender(token, "-123", lambda u, p: captured.append((u, p)) or Response(b'{"ok":true}'))
        self.assertTrue(send(False))
        self.assertTrue(captured[0][0].startswith("https://api.telegram.org/"))
        self.assertNotIn(token.encode(), captured[0][1])
        self.assertIn(b"unavailable", captured[0][1])

    def test_bad_secret_config_fails(self):
        with self.assertRaises(ValueError):
            monitor.telegram_sender("wrong", "123")


if __name__ == "__main__":
    unittest.main()

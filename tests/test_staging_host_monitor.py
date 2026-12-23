import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import staging_host_monitor as host


class HostTests(unittest.TestCase):
    def sample(self, **kw):
        args = dict(probe=lambda: True, clock=iter([0, 0.025]).__next__, load=lambda: (2, 3, 4),
                    cpu_count=lambda: 4, memory=lambda: 30, disk=lambda: 50)
        args.update(kw)
        return host.sample(**args)
    def test_good_metrics(self):
        m, alerts = self.sample()
        self.assertEqual(m, dict(http_success=True, health_latency_ms=25,
                                 load_1m_per_logical_cpu=.5, available_ram_percent=30,
                                 free_staging_filesystem_percent=50))
        self.assertEqual(alerts, [])
    def test_thresholds_and_unreachable(self):
        _, a = self.sample(probe=lambda: False, clock=iter([0, 2]).__next__,
                           memory=lambda: 10, disk=lambda: 9, cpu_count=lambda: 1)
        self.assertEqual(len(a), 5)
        self.assertIn("api_unavailable", a)
        self.assertIn("health_latency_ms_threshold", a)
    def test_unknown_gauge_not_reported_healthy(self):
        m, a = self.sample(cpu_count=lambda: 0, disk=lambda: float("nan"))
        self.assertIsNone(m["load_1m_per_logical_cpu"])
        self.assertIsNone(m["free_staging_filesystem_percent"])
        self.assertEqual(len(a), 2)
    def test_read_only_linux_sources(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "meminfo"
            path.write_text("MemTotal: 1000 kB\nMemAvailable: 200 kB\n")
            self.assertEqual(host.memory_percent(path), 20)
            self.assertGreaterEqual(host.filesystem_percent(root), 0)
            bad = root / "alias"
            bad.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                host.filesystem_percent(bad)
    def test_aggregate_alert_payload_and_transport(self):
        class Response(io.BytesIO):
            status = 200
        sent = []
        sender = host.sender("123:" + "x" * 20, "123", lambda u, p: sent.append(p) or Response(b'{"ok":true}'))
        self.assertTrue(sender(False))
        self.assertIn(b"checks+need+attention", sent[0])
        self.assertNotIn(b"RAM", sent[0])
    def test_host_and_health_threshold_transition_dedup(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "state"
            msgs = []
            fixtures = [(0, 50), (900, 5), (1800, 5), (2700, 30)]
            for t, available in fixtures:
                host.base.monitor(p, check=lambda: not self.sample(memory=lambda: available)[1],
                                  send=lambda healthy: msgs.append(healthy) or True, now=t)
            self.assertEqual(msgs, [False, True])
    def test_disabled_no_probe(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(sys, "argv", ["monitor", "--state", "unused"]), patch.object(host, "sample") as call, patch("builtins.print"):
            self.assertEqual(host.main(), 0)
            call.assert_not_called()

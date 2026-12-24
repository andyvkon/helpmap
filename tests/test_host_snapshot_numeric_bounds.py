"""A corrupted bounded local snapshot must not disable the Control Center."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.host_metrics_snapshot import GAUGES, MAX_BYTES, read_snapshot


class HostSnapshotNumericBoundsTests(unittest.TestCase):
    def test_extreme_numbers_fail_closed_without_overflow(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "host-health.json"
            sample = {
                "scope": "staging",
                "observed_at": 1000,
                "metrics": {**dict.fromkeys(GAUGES, 12), "http_success": True},
                "breaches": [],
            }
            with patch.dict(os.environ, {"HELPMAP_STAGING_HOST_MONITOR_ENABLED": "1"}):
                for v in (10**1000, -(10**1000), float("nan"), float("inf"), 600001, 12):
                    with self.subTest(value_type=type(v), valid=(v == 12)):
                        sample["metrics"]["health_latency_ms"] = v
                        path.write_text(json.dumps(sample))
                        path.chmod(0o600)
                        self.assertLess(path.stat().st_size, MAX_BYTES)
                        self.assertEqual(
                            read_snapshot(path, now=1001)["status"],
                            "fresh" if v == 12 else "unavailable_or_stale",
                        )

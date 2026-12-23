import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from scripts.staging_host_monitor import write_snapshot
from app.host_metrics_snapshot import read_snapshot, current_host_snapshot, is_dedicated_staging_process
from types import SimpleNamespace

METRICS={"http_success":True,"health_latency_ms":12,"load_1m_per_logical_cpu":.1,
         "available_ram_percent":50,"free_staging_filesystem_percent":80}
class HostSnapshotTests(unittest.TestCase):
    def test_private_fresh_snapshot_and_default_disabled(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"host-health.json"
            write_snapshot(path,METRICS,[],now=1000)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            with patch.dict(os.environ,{},clear=True):
                self.assertEqual(read_snapshot(path,now=1001),{"status":"not_enabled"})
            with patch.dict(os.environ,{"HELPMAP_STAGING_HOST_MONITOR_ENABLED":"1"}):
                self.assertEqual(read_snapshot(path,now=1001)["metrics"],METRICS)
                self.assertEqual(read_snapshot(path,now=1901),{"status":"unavailable_or_stale"})
                path.chmod(0o644)
                self.assertEqual(read_snapshot(path,now=1001),{"status":"unavailable_or_stale"})
    def test_bad_values_and_link_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"host-health.json"
            with self.assertRaises(ValueError):write_snapshot(p,{**METRICS,"available_ram_percent":101},[],now=1000)
            with self.assertRaises(ValueError):write_snapshot(p,METRICS,["unexpected data"],now=1000)
            other=root/"other";other.write_text("{}");p.symlink_to(other)
            with self.assertRaises(ValueError):write_snapshot(p,METRICS,[],now=1000)
            with patch.dict(os.environ,{"HELPMAP_STAGING_HOST_MONITOR_ENABLED":"1"}):
                self.assertEqual(read_snapshot(p,now=1001),{"status":"unavailable_or_stale"})


    def test_staging_gate_and_fresh_process_snapshot(self):
        self.assertFalse(is_dedicated_staging_process())
        app=SimpleNamespace(state=SimpleNamespace(staging_host_snapshot={"status":"fresh","observed_at":1000,"metrics":METRICS,"breaches":[]}))
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(current_host_snapshot(app,now=1001)["source"],"dedicated_staging_worker")
            self.assertEqual(current_host_snapshot(app,now=1901),{"status":"unavailable_or_stale"})

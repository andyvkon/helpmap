from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from app import process_health

class ProcessHealthTest(unittest.TestCase):
    def test_real_read_only_snapshot(self):
        with TemporaryDirectory() as folder:
            r=process_health.snapshot(Path(folder))
            self.assertGreater(r["worker_python_threads"],0)
            self.assertGreater(r["data_volume_total_bytes"],0)
            self.assertGreaterEqual(r["data_volume_available_bytes"],0)
            self.assertLessEqual(r["data_volume_available_bytes"],r["data_volume_total_bytes"])
            self.assertNotIn(folder,str(r))
            self.assertTrue(all(v is None or isinstance(v,(int,float)) and v>=0 for v in r.values()))

    def test_unsupported_or_unavailable_metrics_do_not_become_zero(self):
        with patch.object(process_health,"resource",None),patch.object(process_health.sys,"platform","win32"),patch.object(process_health.shutil,"disk_usage",side_effect=OSError):
            r=process_health.snapshot(Path("unavailable"))
        self.assertGreater(r.pop("worker_python_threads"),0)
        self.assertTrue(all(v is None for v in r.values()))

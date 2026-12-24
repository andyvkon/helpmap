"""Synthetic inert dist-info only; never reads real server paths."""
import importlib.util,tempfile,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("dependency_inventory",Path(__file__).with_name("staging_dependency_inventory.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class InventoryTests(unittest.TestCase):
    def fake(self,p,name,version):
        f=p/(name.replace("-","_")+"-"+version+".dist-info");f.mkdir()
        (f/"METADATA").write_text("Name: "+name+"\nVersion: "+version+"\n")
    def test_allowlist_and_missing_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/".venv/lib/python3.12/site-packages";p.mkdir(parents=True)
            self.fake(p,"FastAPI","0.168.1");self.fake(p,"SECRET_PRIVATE_DIST","1.0");self.fake(p,"h11","0.16.0")
            r=m.inventory(root)
            self.assertEqual(r["versions"],{"fastapi":"0.168.1","h11":"0.16.0"})
            self.assertIn("not_service_attestation",r["scope"])
            self.assertEqual(r["status"],"ok")
    def test_absent_and_multiple_venv_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.assertEqual(m.inventory(root)["status"],"unavailable")
            for v in ("python3.11","python3.12"):(root/".venv/lib"/v/"site-packages").mkdir(parents=True)
            self.assertEqual(m.inventory(root)["status"],"ambiguous_or_unavailable")
    def test_symlink_venv_not_read(self):
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as x:
            root=Path(d);(root/".venv").symlink_to(Path(x),target_is_directory=True)
            self.assertEqual(m.inventory(root)["status"],"unavailable")

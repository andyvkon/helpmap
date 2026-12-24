"""App-only CI and synthetic worker AST contract; no operator source in repo."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import shutil

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("contract_check",ROOT/"scripts/check_staging_intake_contract.py")
CHECK=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)
CONTRACT=ROOT/"docs/staging_intake_contract_v1.json"
MANIFEST=json.loads(CONTRACT.read_text())

def fake_worker(old=False):
    c=MANIFEST
    base=[x for x in c["queue_categories"] if x not in c["medical_public_kinds"]]
    result=f"FIELDS={tuple(c['queue_fields'])!r}\nPENDING={c['pending_status']!r}\nCATEGORIES=frozenset({' '.join(base)!r}.split())\n"
    if not old:
        result+=f"MEDICAL_KINDS={c['medical_public_kinds']!r}\nCATEGORIES=CATEGORIES.union(MEDICAL_KINDS)\n"
    result+="""def parse(row):
    if row['category'] not in CATEGORIES: raise Stop('Category not permitted in P0 queue')
"""
    if not old:
        result+="    if row['category'] in MEDICAL_KINDS and row['location_kind'] != MEDICAL_KINDS[row['category']]: raise Stop('Public medical subtype scope not established')\n"
    result+="""    if row['preview_review']!=PENDING: raise Stop('Only previously qualified pending-review records permitted')
    if row['category']=='snap' and row['location_kind']!='public_snap_application_office': raise Stop('SNAP office scope not established')
    if row['category']=='emergency-shelter' and row['location_kind']!='public_shelter_intake':raise Stop('Public shelter intake not established')
"""
    return result

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)
        self.app=self.p/"app";self.app.mkdir()
        for name in ("staging_review_import.py","resource_categories.py"):
            shutil.copyfile(ROOT/"app"/name,self.app/name)
        self.worker=self.p/"worker.py"
    def check(self,source):
        self.worker.write_text(source)
        return CHECK.check(CONTRACT,self.app,self.worker)
    def rewrite(self,name,old,new):
        p=self.app/name
        text=p.read_text()
        self.assertIn(old,text)
        p.write_text(text.replace(old,new,1))
    def test_app_only_ci(self):
        r=CHECK.check(CONTRACT,self.app)
        self.assertFalse(r["errors"])
        self.assertFalse(r["queue_checked"])
        self.assertEqual(r["status"],"app_contract_match_queue_unverified")
    def test_old_worker_rejected(self):
        r=self.check(fake_worker(old=True))
        self.assertEqual(r["status"],"mismatch")
        self.assertTrue(any("missing=" in e and "free-clinics" in e for e in r["errors"]))
    def test_new_worker_compatible(self):
        self.assertEqual(self.check(fake_worker())["status"],"source_contract_match")
    def test_worker_guard_drift(self):
        r=self.check(fake_worker().replace("raise Stop('Public medical subtype scope not established')","pass"))
        self.assertIn("worker medical kind rejection guard drift",r["errors"])
    def test_wrong_medical_mapping(self):
        r=self.check(fake_worker().replace("public_free_clinic","private_address"))
        self.assertIn("worker medical kind mapping drift",r["errors"])
    def test_api_mapping_drift(self):
        self.rewrite("staging_review_import.py",' "free-clinics": "public_free_clinic"',' "free-clinics": "private_address"')
        self.assertIn("API medical kind mapping drift",self.check(fake_worker())["errors"])
    def test_new_api_category_needs_review(self):
        self.rewrite("resource_categories.py","LABELS = {",'LABELS = {"new-category":"New Category",')
        self.assertIn("unreviewed API taxonomy/queue exclusion drift",self.check(fake_worker())["errors"])
    def test_optional_hours_not_silently_enabled(self):
        r=self.check(fake_worker().replace("'last_checked')", "'last_checked','working_hours')"))
        self.assertTrue(any("worker CSV header drift" in e for e in r["errors"]))
        p=self.app/"staging_review_import.py"
        if "HOURS_FIELDS =" not in p.read_text():
            with p.open("a") as f:f.write("\nHOURS_FIELDS = "+repr(tuple(MANIFEST["optional_hours_fields"]))+"\n")
        r=self.check(fake_worker())
        self.assertFalse(r["errors"])
        self.assertIn("queue hours disabled",r["hours_status"])
        self.assertIn("API optional hours declared",r["hours_status"])
    def test_no_execution_of_worker(self):
        marker=self.p/"never"
        source=f"open({str(marker)!r},'w').write('not allowed')\n"+fake_worker()
        self.assertFalse(self.check(source)["errors"])
        self.assertFalse(marker.exists())

if __name__=="__main__": unittest.main()

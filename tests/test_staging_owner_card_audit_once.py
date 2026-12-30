"""Synthetic tests for aggregate-only one-shot CLI; no server/secret access."""
import importlib.util,json,pathlib,subprocess,sys,unittest
from unittest.mock import patch
P=pathlib.Path(__file__).with_name("staging_owner_card_audit_once.py")
spec=importlib.util.spec_from_file_location("one",P);a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
SHA="a"*40
def fixture():
    return {"schema_version":1,"revision":SHA,"quick_check":"ok","mapped":2,
      "rows":[["QA_SECRET_TITLE","QA_SECRET_ADDRESS",123456],["QA_SECRET_RAW"]],
      "counts":{f:{"Available":1,"Fail":0,"Protected":1,"Unknown":0} for f in a.FEATURES},
      "backend_crosscheck":{"rows":2,"backend_favorites_map_allowed":2,"backend_directions_200":1,"backend_directions_404":1,"published_rows":0},
      "free_backend_crosscheck":{"rows":1,"backend_favorites_map_allowed":1,"backend_directions_200":1,"backend_directions_404":0,"published_rows":0},
      "ledger_bound_unknown_rows":0,"explicitly_protected_ledger_rows":1,
      "sampled_utc":"QA_SECRET_TIME","extra":"QA_SECRET_EXTRA"}
class Once(unittest.TestCase):
    def test_aggregate_never_exports_rows_or_arbitrary_metadata(self):
        got=a.aggregate(fixture(),SHA)
        payload=json.dumps(got)
        self.assertNotIn("QA_SECRET",payload);self.assertNotIn("123456",payload)
        self.assertFalse(got["owner_rows_emitted"])
        self.assertTrue(got["backend_counters_complete"])
        self.assertEqual(got["counts"]["favorite"]["Protected"],1)
        self.assertEqual(got["backend_crosscheck"]["backend_favorites_map_allowed"],2)
        self.assertEqual(set(got),{"status","revision","mapped","quick_check","policy_basis","counts","backend_crosscheck","free_backend_crosscheck","ledger_bound_unknown_rows","explicitly_protected_ledger_rows","backend_counters_complete","owner_rows_emitted"})
    def test_mismatched_revision_count_or_privacy_fails_closed(self):
        for update in ({"revision":"b"*40},{"mapped":3},{"quick_check":"not_ok"},{"rows":[]},{"explicitly_protected_ledger_rows":2},{"mapped":True}):
            with self.subTest(update=update):
                with self.assertRaises(a.AuditError):a.aggregate({**fixture(),**update},SHA)
        bad=fixture();bad["counts"]["share"]["Available"]=2
        with self.assertRaises(a.AuditError):a.aggregate(bad,SHA)
        bad=fixture();bad["backend_crosscheck"]["backend_directions_200"]=2
        with self.assertRaises(a.AuditError):a.aggregate(bad,SHA)
        bad=fixture();bad["free_backend_crosscheck"]["rows"]=3
        with self.assertRaises(a.AuditError):a.aggregate(bad,SHA)
    def test_unknown_ledger_not_complete(self):
        got=a.aggregate({**fixture(),"ledger_bound_unknown_rows":1},SHA)
        self.assertFalse(got["backend_counters_complete"])
    def test_zero_population_explicit(self):
        x=fixture();x.update(mapped=0,rows=[],counts={f:{s:0 for s in a.OUTCOMES} for f in a.FEATURES},
                             backend_crosscheck={},free_backend_crosscheck={},explicitly_protected_ledger_rows=0)
        self.assertEqual(a.aggregate(x,SHA)["mapped"],0)
    def test_offhost_cli_denies_before_import_or_data_access(self):
        r=subprocess.run([sys.executable,"-I","-B",str(P),"--staging-check-only","--expected-head",SHA],capture_output=True,text=True,timeout=5)
        self.assertEqual(r.returncode,2)
        d=json.loads(r.stdout);self.assertEqual(d["status"],"INCOMPLETE")
        self.assertIn(d["reason"],("NOT_STAGING_DEPLOY_USER","NOT_EXACT_STAGING_PATH"))
        self.assertFalse(d["owner_rows_emitted"])
        self.assertEqual(r.stderr,"")
    def test_tracked_code_hash_exact_synthetic(self):
        import tempfile,hashlib
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);names=("a.py","b.py")
            lines=[]
            for name in names:
                data=name.encode();(root/name).write_bytes(data)
                sha=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
                lines.append(f"100644 blob {sha}\t{name}".encode()+b"\0")
            with patch.object(a,"APP",root),patch.object(a,"TRACKED",names),patch.object(a,"git",return_value=b"".join(lines)):
                a.verify_tracked(SHA)
                (root/"a.py").write_text("changed")
                with self.assertRaisesRegex(a.AuditError,"TRACKED_CODE_MISMATCH"):a.verify_tracked(SHA)
    def test_app_loader_compiles_verified_bytes_not_disk_or_pyc(self):
        import tempfile,types
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);(root/"app").mkdir()
            (root/"app/foo.py").write_text("VALUE='untrusted disk'")
            loader=a.PinnedAppLoader({"app/__init__.py":b"","app/foo.py":b"VALUE='verified bytes'"})
            with patch.object(a,"APP",root):
                spec=loader.find_spec("app.foo");module=importlib.util.module_from_spec(spec)
                loader.exec_module(module);self.assertEqual(module.VALUE,"verified bytes")
                with self.assertRaisesRegex(a.AuditError,"UNREVIEWED_APP_IMPORT"):loader.find_spec("app.other")
                self.assertIsNone(loader.find_spec("json"))
if __name__=="__main__":unittest.main()

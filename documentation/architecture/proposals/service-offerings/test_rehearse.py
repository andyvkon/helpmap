import hashlib,json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
from rehearse import migrate, public_projection, rehearsal, RehearsalError, sha, rows_digest
DIR=Path(__file__).resolve().parent

# Exact current legacy grants/resource_source_records/resource_feedback column shapes.
SCHEMA="""
CREATE TABLE grants (id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,summary TEXT,
status TEXT CHECK(status IN ('draft','published')) NOT NULL DEFAULT 'draft',lat REAL,lng REAL,
category TEXT NOT NULL,working_hours TEXT,weekly_service_hours REAL,url TEXT,address TEXT,source_name TEXT,
source_url TEXT,source_record_id TEXT,phone TEXT,city TEXT,county_geoid TEXT,state TEXT,zip TEXT,
verification_date TEXT,imported_at TEXT);
CREATE TABLE resource_source_records (id INTEGER PRIMARY KEY AUTOINCREMENT,resource_id INTEGER NOT NULL,
source_name TEXT NOT NULL,source_record_id TEXT NOT NULL,raw_data TEXT,needs_review INTEGER NOT NULL DEFAULT 0,
FOREIGN KEY(resource_id) REFERENCES grants(id),UNIQUE(source_name,source_record_id));
CREATE TABLE resource_feedback (id INTEGER PRIMARY KEY AUTOINCREMENT,submission_id TEXT UNIQUE NOT NULL,
resource_id INTEGER NOT NULL REFERENCES grants(id),accurate INTEGER NOT NULL CHECK(accurate IN (0,1)),reasons TEXT NOT NULL,
note TEXT NOT NULL DEFAULT '',created_at INTEGER NOT NULL,reviewed_at INTEGER);
"""
SOURCE='https://source.example.test/fixture'
class RehearsalTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name);self.source=self.root/'legacy.snapshot.sqlite3'
        with sqlite3.connect(self.source) as c:
            c.executescript(SCHEMA)
            entries=[
              (1,'Multi-service', 'jobs','published',42,-88,'IL'),
              (2,'Sliding clinic','medical','published',42.001,-88,'IL'),
              (3,'Property','affordable-housing','published',42.002,-88,'IL'),
              (4,'Unknown cost location','education','published',42.003,-88,'IL'),
              (5,'Commercial paid','legal','published',42.004,-88,'IL'),
              (6,'Protected service','domestic-violence','published',42.005,-88,'IL'),
              (7,'Draft location','jobs','draft',42.007,-88,'IL'),
              (8,'Ambiguous legacy housing','shelter','published',42.008,-88,'IL'),
              (9,'Admin only','benefits','published',42.009,-88,'IL'),
              (10,'Remote','jobs','published',31,-97,'TX'),
              (11,'Public emergency shelter','emergency-shelter','published',42.011,-88,'IL'),
              (12,'same address candidate','jobs','published',42,-88,'IL'),
              (13,'Closed site','food','published',42.013,-88,'IL'),
            ]
            for i,title,cat,status,lat,lng,state in entries:
                c.execute("""INSERT INTO grants(id,title,category,status,lat,lng,state,address,source_name,source_url,source_record_id,verification_date)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(i,title,cat,status,lat,lng,state,'Same address' if i in(1,12) else str(i),'Fixture',SOURCE,str(i),'2026-01-01'))
                c.execute('INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,?)',(i,'Fixture',str(i),json.dumps({'id':i}),status=='draft'))
            c.execute("INSERT INTO resource_feedback(submission_id,resource_id,accurate,reasons,created_at) VALUES ('fx',1,1,'ok',1)")
        self.original=sha(self.source)
        self.output=self.root/'candidate.rehearsal.sqlite3'
    def execute_cli(self,*extra):
        return subprocess.run([sys.executable,str(DIR/'rehearse.py'),'--workspace',str(self.root),'--source',str(self.source),*extra],capture_output=True,text=True)
    def copy(self):
        r=self.execute_cli('--output',str(self.output));self.assertEqual(r.returncode,0,r.stderr)
        c=sqlite3.connect(self.output);self.addCleanup(c.close);c.execute('PRAGMA foreign_keys=ON');return c
    def review_location(self,c,i,safety='reviewed_public'):
        c.execute("UPDATE hm_organization SET identity_state='reviewed' WHERE organization_id=?",(i,))
        c.execute("""UPDATE hm_location SET identity_state='reviewed',public_safety=?,location_evidence_url=?,location_checked_date='2026-12-23',location_review_note='Synthetic reviewer evidence; public access confirmed' WHERE location_id=?""",(safety,SOURCE,i))
    def review_offer(self,c,i,cost='unknown',kind='direct',availability='unknown'):
        c.execute("""UPDATE hm_offering SET review_status='verified',service_kind=?,availability=?,source_url=?,checked_date='2026-12-23',
          review_note='synthetic documented offering',cost_model=?,cost_evidence_basis=?,eligibility_notes='Synthetic eligibility conditions',cost_notes=?,cost_evidence_url=? WHERE offering_id=?""",
                  (kind,availability,SOURCE,cost,{'unknown':'not_confirmed','free_if_eligible':'explicit_no_charge','sliding_scale':'sliding_policy','subsidized':'subsidy_policy','paid':'ordinary_fee'}[cost],'synthetic explicit fee evidence' if cost!='unknown' else None,SOURCE if cost!='unknown' else None,i))
        fields=['title','category','source_name','source_url','source_record_id','address','city','state','zip','lat','lng']
        assignments=','.join("evidence_grant_"+f+"=(SELECT "+f+" FROM grants WHERE id=hm_offering_provenance.grant_id)" for f in fields)
        c.execute("UPDATE hm_offering_provenance SET evidence_url=?,checked_date='2026-12-23',"+assignments+" WHERE offering_id=?",(SOURCE,i))
    def add_offer(self,c,offer,location,anchor,category,cost):
        # Explicit synthetic reviewed second offering at already reviewed physical site.
        c.execute("""INSERT INTO hm_offering(offering_id,location_id,service_category,program_name) VALUES(?,?,?,'Reviewed fixture program')""",(offer,location,category))
        c.execute("INSERT INTO hm_offering_provenance(offering_id,grant_id) VALUES(?,?)",(offer,anchor))
        self.review_offer(c,offer,cost)
    def test_cli_dryrun_no_write(self):
        result=self.execute_cli();self.assertEqual(result.returncode,0,result.stderr)
        o=json.loads(result.stdout);self.assertEqual(o['counts']['hm_location'],13)
        self.assertEqual(o['reviewed_public_locations'],0);self.assertFalse(o['output_retained'])
        self.assertEqual(sha(self.source),self.original);self.assertEqual(list(self.root.iterdir()),[self.source])
    def test_copy_replay_and_legacy_exact(self):
        c=self.copy(); before={x:rows_digest(c,x) for x in ('grants','resource_source_records','resource_feedback')}
        for x in ('hm_organization','hm_location','hm_offering','hm_legacy_grant_link','hm_offering_provenance'):
            self.assertEqual(c.execute("SELECT count(*) FROM "+x).fetchone()[0],13)
        self.assertEqual(c.execute("SELECT cost_model,availability,review_status FROM hm_offering WHERE offering_id=1").fetchone(),('unknown','unknown','pending_review'))
        self.assertEqual(c.execute("SELECT original_visibility,original_source_record_id FROM hm_legacy_grant_link WHERE grant_id=7").fetchone(),('draft','7'))
        migrate(c)
        self.assertEqual(before,{x:rows_digest(c,x) for x in before})
        self.assertEqual(sha(self.source),self.original)
        self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
    def test_filter_counts_multi_service_and_mixed_cost(self):
        c=self.copy()
        for i,cost in [(1,'free_if_eligible'),(2,'sliding_scale'),(3,'subsidized'),(4,'unknown'),(5,'paid'),(6,'free_if_eligible'),(7,'free_if_eligible'),(8,'unknown'),(9,'free_if_eligible'),(10,'free_if_eligible'),(11,'unknown'),(13,'unknown')]:
            self.review_location(c,i,'protected' if i==6 else 'reviewed_public')
            self.review_offer(c,i,cost,'administrative_only' if i==9 else 'direct','closed' if i==13 else 'unknown')
        self.add_offer(c,-1,1,1,'education','free_if_eligible')
        self.add_offer(c,-2,1,1,'legal','paid')
        self.add_offer(c,-3,1,1,'medical','sliding_scale')
        c.commit()
        r=public_projection(c)
        self.assertEqual(r['unique_locations'],6);self.assertEqual(r['offering_count'],8)
        self.assertEqual([m['location_id'] for m in r['markers']],[1,2,3,4,10,11])
        multi=r['markers'][0];self.assertEqual({o['service_category'] for o in multi['offerings']},{'jobs','education','medical'})
        f=public_projection(c,cost='free_if_eligible');self.assertEqual(f['unique_locations'],2);self.assertEqual(f['offering_count'],3)
        self.assertTrue(all(o['cost_model']=='free_if_eligible' for m in f['markers'] for o in m['offerings']))
        self.assertEqual(public_projection(c,cost='free_if_eligible',state='IL')['offering_count'],2)
        self.assertEqual(public_projection(c,cost='free_if_eligible',radius=(42,-88,10))['unique_locations'],1)
        self.assertEqual(public_projection(c,categories=['jobs','education'],state='IL')['unique_locations'],2)
        self.assertEqual(public_projection(c,categories=['affordable-housing'])['unique_locations'],1)
        self.assertEqual(public_projection(c,categories=['emergency-shelter'])['unique_locations'],1)
        self.assertRaises(ValueError,public_projection,c,cost='paid')
        self.assertRaises(ValueError,public_projection,c,categories=['shelter'])
        # A new offer on a public location anchored to a draft grant never enters public.
        self.add_offer(c,-4,1,7,'food','free_if_eligible');c.commit()
        self.assertEqual(public_projection(c,categories=['food'])['offering_count'],0)
        # Withdrawal is immediate through the dynamic predicate.
        c.execute("UPDATE grants SET status='draft' WHERE id=1");c.commit()
        self.assertNotIn(1,[m['location_id'] for m in public_projection(c)['markers']])
        # Withdraw an already verified fee-bearing offering without destroying historical price evidence.
        c.execute("UPDATE hm_offering SET review_status='withdrawn' WHERE offering_id=10");c.commit()
        self.assertEqual(c.execute("SELECT cost_model FROM hm_offering WHERE offering_id=10").fetchone()[0],'free_if_eligible')
        self.assertNotIn(10,[m['location_id'] for m in public_projection(c)['markers']])
        # Changed legacy location/source identity invalidates the prior source evidence.
        c.execute("UPDATE grants SET address='changed fixture' WHERE id=2");c.commit()
        self.assertNotIn(2,[m['location_id'] for m in public_projection(c)['markers']])
        self.assertEqual(sha(self.source),self.original)
    def test_no_price_without_evidence(self):
        c=self.copy()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE hm_offering SET cost_model='free_if_eligible' WHERE offering_id=1")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE hm_offering SET review_status='verified',service_kind='direct',cost_model='free_if_eligible' WHERE offering_id=1")
        # A syntactically valid URL + generic policy still cannot qualify a free filter.
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE hm_offering SET review_status='verified',service_kind='direct',source_url=?,checked_date='2026-12-23',review_note='fixture',cost_model='free_if_eligible',cost_evidence_url=?,cost_notes='fixture',cost_evidence_basis='sliding_policy' WHERE offering_id=1",(SOURCE,SOURCE))
    def test_rollback_ddl_and_data(self):
        c=sqlite3.connect(self.source);self.addCleanup(c.close)
        # Rollback on separate disposable copy instead of source.
        dst=sqlite3.connect(self.root/'rollback.sqlite3');self.addCleanup(dst.close)
        c.backup(dst);self.assertRaises(RehearsalError,migrate,dst,inject_failure=True)
        self.assertEqual(dst.execute("SELECT count(*) FROM sqlite_master WHERE name LIKE 'hm_%'").fetchone()[0],0)
        self.assertEqual(dst.execute('SELECT count(*) FROM grants').fetchone()[0],13)
        self.assertEqual(sha(self.source),self.original)
    def test_refuses_live_like_or_existing_target(self):
        self.output.write_text("do not overwrite")
        r=self.execute_cli('--output',str(self.output));self.assertNotEqual(r.returncode,0)
        self.assertEqual(self.output.read_text(),'do not overwrite')
        link=self.root/'linked.snapshot.sqlite3';link.symlink_to(self.source)
        with self.assertRaises(RehearsalError): rehearsal(link,self.root)
        source_live=self.root/'data.db';source_live.write_bytes(self.source.read_bytes())
        with self.assertRaises(RehearsalError): rehearsal(source_live,self.root)
        self.assertEqual(sha(self.source),self.original)
if __name__=='__main__':unittest.main(verbosity=2)

"""Regression: grouped selected totals preserve the prior exact SQL response."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import db, nearby_resources as api, staging_preview as preview, staging_review_import as intake
from app.statistics import STATES_DC

def reference(state, categories, pending, limit, offset):
    # Exact prior route query shapes, not the candidate conditional aggregate.
    where = (" FROM grants WHERE status='published' AND lat BETWEEN -90 AND 90 "
             "AND lng BETWEEN -180 AND 180 AND (lat<>0 OR lng<>0)")
    selected = tuple(dict.fromkeys(categories or ()))
    with db.get_conn() as conn:
        conn.execute("BEGIN")
        if pending:
            where = where.replace("status='published'", preview.scope(conn, state=state), 1)
        if state is None:
            f, params = api.filter_categories(where, [], selected)
            return {"states":[{"state":c,"count":n} for c,n in conn.execute(
                "SELECT upper(trim(state)), COUNT(*)" + f + " GROUP BY 1", params) if c in STATES_DC]}
        where += " AND upper(trim(state))=?"
        area=api.grouped_area(conn,where,[state],selected)
        f,params=api.filter_categories(where,[state],selected)
        total=conn.execute("SELECT COUNT(*)"+f,params).fetchone()[0] if selected else area["total"]
        fields="""id, title, summary, lat, lng, category, working_hours, weekly_service_hours,
          url, address, source_name, source_url, source_record_id, phone, city, state, zip, verification_date, status"""
        rows=conn.execute("SELECT "+fields+f+" ORDER BY id LIMIT ? OFFSET ?",[*params,limit,offset])
        return {"state":state,"total":total,"offset":offset,"area_counts":area,"resources":[dict(r) for r in rows]}

class PublicStateCoverageQueryTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        root=Path(temp.name);path=root/"fixture.db"
        for obj,name,value in ((db,"DB_PATH",path),(intake,"STAGING_DB",path),(preview,"DATA",root)):
            p=patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
        db.init_db()
        rows=[
            ('jobs',' il ','published'),('JOBS','IL','published'),
            ('job training','IL','published'),('shelter','IL','published'),
            ('Homeless shelter','IL','published'),('Affordable Housing','IL','published'),
            ('Rental Assistance','IL','published'),('\tjobs\t','IL','published'),
            ('JÖBS','IL','published'),('','IL','published'),(' unknown ','IL','published'),
            ('food','CA','published'),('jobs','CA','published'),('jobs','XX','published'),
            ('jobs','IL','draft'),('food','IL','draft'),('shelter','IL','draft'),
            ('domestic-violence','IL','draft'),('jobs','IL','draft'),('jobs','IL','draft'),
            ('jobs','IL','published'),('jobs','IL','published')]
        with db.get_conn() as c:
            for i,(category,state,status) in enumerate(rows,1):
                coords=(0,0) if i==21 else (91,-88) if i==22 else (42,-88)
                c.execute("""INSERT INTO grants(id,title,category,state,status,lat,lng,source_name,source_record_id,
                  address,city,zip,source_url) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (i,f'Synthetic {i}',category,state,status,*coords,'Test',str(i),f'{i} Test Rd','Test','60000','https://example.invalid'))
            for i in (15,16,17,18):
                c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,?)",
                          (i,'Test',str(i),json.dumps({'preview_review':'REVIEW_ONLY_RELEASE_PENDING'}),1))
            # 19 explicit approval, 20 no ledger or approval. Withdrawal for 15 wins over ledger.
            fp=lambda i:preview.identity(c.execute("SELECT * FROM grants WHERE id=?",(i,)).fetchone())
            (root/'approved_draft_fingerprints.txt').write_text(fp(19)+'\n')
            (root/'withdrawn_draft_fingerprints.txt').write_text(fp(15)+'\n')
    def test_exact_dictionary_equivalence(self):
        for pending in (False,True):
            for state in ('IL','CA','AK',None):
                for cats in (None,['jobs'],['shelter'],['rental-assistance'],['jobs','shelter'],['jobs','jobs']):
                    for limit,offset in ((3,0),(3,2)):
                        with self.subTest(pending=pending,state=state,categories=cats,offset=offset):
                            expected=reference(state,cats,pending,limit,offset)
                            got=api.state_coverage(state=state,categories=cats,include_pending=pending,limit=limit,offset=offset)
                            self.assertEqual(got,expected)
    def test_visibility_guards_unchanged(self):
        for pending in (False,True):
            r=api.state_coverage(state='IL',categories=None,include_pending=pending,limit=100,offset=0)
            ids={row['id'] for row in r['resources']}
            self.assertEqual(ids & {15,16,17,18,19,20}, {16,19} if pending else set())
            self.assertFalse(ids & {21,22})

import hashlib,json,re,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from app import db, staging_preview as preview, staging_review_import as intake

def original(row):
 try:
  parts=[re.sub(r"\s+", " ", str(row[f] or "").strip()).casefold() for f in preview.IDENTITY_FIELDS]
  parts.extend(format(float(row[f]), ".5f") for f in ("lat","lng"))
  return hashlib.sha256(json.dumps(parts,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
 except (ValueError,TypeError,KeyError,IndexError):return None

class FingerprintTest(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.path=self.root/'fixture.db'
  for obj,attr,value in ((db,'DB_PATH',self.path),(intake,'STAGING_DB',self.path),(preview,'DATA',self.root)):
   p=patch.object(obj,attr,value);p.start();self.addCleanup(p.stop)
  db.init_db()
  with db.get_conn() as c:
   c.execute("INSERT INTO grants(title,category,status,lat,lng,source_name,source_record_id,address,city,state,zip,source_url) VALUES('Synthetic test','food','draft',42,-88,'Test','abc','1 Test Rd','Test','IL','60000','https://example.invalid')")
  self.approved=self.root/'approved_draft_fingerprints.txt';self.withdrawn=self.root/'withdrawn_draft_fingerprints.txt'
  self.approved.write_text('');self.withdrawn.write_text('')
 def row(self):
  with db.get_conn() as c:return dict(c.execute('SELECT * FROM grants WHERE id=1').fetchone())
 def visible(self):
  with db.get_conn() as c:return c.execute('SELECT count(*) FROM grants WHERE '+preview.scope(c)).fetchone()[0]
 def test_exact_fingerprint_equivalence_and_coordinates(self):
  row=self.row()
  variants=[row,{**row,'title':' Straße\u2003TEST '},{**row,'lat':42.123456},{**row,'source_record_id':None},{**row,'lat':'bad'}]
  for r in variants:self.assertEqual(preview.identity(r),original(r))
 def test_current_approvals_withdrawals_and_row_change(self):
  row=self.row();fp=preview.identity(row);self.approved.write_text(fp+'\n')
  self.assertEqual(self.visible(),1);self.assertEqual(self.visible(),1)
  self.withdrawn.write_text(fp+'\n');self.assertEqual(self.visible(),0)
  self.withdrawn.write_text('');self.assertEqual(self.visible(),1)
  with db.get_conn() as c:c.execute("UPDATE grants SET address='2 Test Rd' WHERE id=1")
  self.assertEqual(self.visible(),0)
  fp2=preview.identity(self.row());self.approved.write_text(fp2+'\n');self.assertEqual(self.visible(),1)
  self.approved.write_text('');self.assertEqual(self.visible(),0)
 def test_ledger_changes_and_withdrawal_wins(self):
  with db.get_conn() as c:c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(1,'Test','abc',?,1)",(json.dumps({'preview_review':'REVIEW_ONLY_RELEASE_PENDING'}),))
  self.assertEqual(self.visible(),1)
  self.withdrawn.write_text(preview.identity(self.row())+'\n');self.assertEqual(self.visible(),0)
  self.withdrawn.write_text('')
  with db.get_conn() as c:c.execute('UPDATE resource_source_records SET needs_review=0')
  self.assertEqual(self.visible(),0)
 def test_unicode_whitespace_equivalence(self):
  # re's Unicode whitespace and str.split recognize the same codepoints.
  whitespace="".join(chr(i) for i in range(0x110000) if chr(i).isspace())
  self.assertEqual(set(whitespace),{chr(i) for i in range(0x110000) if re.fullmatch(r"\s",chr(i))})
  row={**self.row(),"title":whitespace+"Straße"+whitespace+"Test"+whitespace}
  self.assertEqual(preview.identity(row),original(row))
 def test_bounded_scope_preserves_withdrawal_and_approval_in_same_geography(self):
  with db.get_conn() as c:
   c.execute("INSERT INTO grants(title,category,status,lat,lng,source_name,source_record_id,address,city,state,zip,source_url) VALUES('Far synthetic','jobs','draft',33,-112,'Test','far','2 Test Rd','Test','AZ','85001','https://example.invalid')")
   c.execute("INSERT INTO grants(title,category,status,lat,lng,source_name,source_record_id,address,city,state,zip,source_url) VALUES('Wrap synthetic','food','draft',52,179,'Test','wrap','3 Test Rd','Test','AK','99501','https://example.invalid')")
   c.execute("INSERT INTO grants(title,category,status,lat,lng,source_name,source_record_id,address,city,state,zip,source_url) VALUES('West wrap synthetic','food','draft',52,-179,'Test','west','4 Test Rd','Test','AK','99501','https://example.invalid')")
   rows=c.execute("SELECT * FROM grants ORDER BY id").fetchall()
   for r in rows:
    c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(r["id"],r["source_name"],r["source_record_id"],json.dumps({"preview_review":"REVIEW_ONLY_RELEASE_PENDING"})))
  self.approved.write_text("\n".join(preview.identity(r) for r in rows)+"\n")
  self.withdrawn.write_text(preview.identity(rows[0])+"\n"+preview.identity(rows[3])+"\n")
  with db.get_conn() as c:
   c.execute("BEGIN")
   for selector,params,options in [
     ("lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?",[40,44,-90,-86],{"bounds":(40,44,-90,-86)}),
     ("lat BETWEEN ? AND ? AND (lng >= ? OR lng <= ?)",[51,53,178,-178],{"bounds":(51,53,178,-178)}),
     ("lat BETWEEN ? AND ?",[51,53],{"bounds":(51,53)}),
     ("upper(trim(state))=?",["AK"],{"state":"AK"}),
     ("upper(trim(state))=?",["AZ"],{"state":"AZ"})]:
    query="SELECT id FROM grants WHERE {} AND "+selector+" ORDER BY id"
    self.assertEqual(c.execute(query.format(preview.scope(c)),params).fetchall(),c.execute(query.format(preview.scope(c,**options)),params).fetchall())
   self.assertEqual([r[0] for r in c.execute("SELECT id FROM grants WHERE "+preview.scope(c,bounds=(51,53,178,-178))+" AND lat BETWEEN 51 AND 53 AND (lng>=178 OR lng<=-178)")],[3])
   # Even a missing outer geographic clause cannot make an outside held draft visible.
   self.assertEqual([r[0] for r in c.execute("SELECT id FROM grants WHERE "+preview.scope(c,bounds=(51,53,178,-178)))],[3])
   self.assertEqual(c.execute("SELECT count(*) FROM grants WHERE "+preview.scope(c,state="AK' OR 1=1 --")).fetchone()[0],0)
  self.withdrawn.write_text("")
  self.approved.write_text("")
  with patch.object(preview,"identity",side_effect=AssertionError("empty fingerprint lists must avoid scanning")):
   self.assertEqual(self.visible(),4)

 def test_staging_guard_unchanged(self):
  preview.identity(self.row())
  with patch.object(intake,'STAGING_DB',self.root/'not-stage.db'):
   with self.assertRaises(Exception):self.visible()
if __name__=='__main__':unittest.main()

import csv
import tempfile
import unittest
from pathlib import Path
from parse_hrsa_snapshot import REQUIRED_INPUT, format_row, normalize, phone, website

ROW = dict(zip(REQUIRED_INPUT, (
    'BPS-H80-01','Example Clinic','1 Health Rd','Boston','MA','02108-1234','617-555-0123','example.org/clinic',
    '-71.06','42.36','Federally Qualified Health Center (FQHC)','Active','Service Site','Permanent','Freestanding',
    'Year-Round','12/14/2026','Example Operator'
)))
TIME = '2026-12-15T03:15:24Z'

class HRSAIngestionTests(unittest.TestCase):
    def test_provenance_contact_and_coordinates(self):
        reason, item = format_row(ROW,TIME)
        self.assertFalse(reason)
        self.assertEqual(item['zip'],'02108')
        self.assertEqual(item['phone'],'+16175550123')
        self.assertEqual(item['url'],'https://example.org/clinic')
        self.assertEqual((item['lat'],item['lon']),(42.36,-71.06))
        self.assertEqual(item['source_updated'],'2026-12-14')
        self.assertEqual(item['verification_status'],'official_registry_candidate')
        self.assertEqual(item['source_retrieved_at'],TIME)
    def test_reject_restricted_mobile_and_bad_addresses(self):
        for field, value, reason in (
            ('Health Center Service Delivery Site Location Setting Description','Co-located with a Domestic Violence Shelter','restricted_or_unknown_setting'),
            ('Health Center Service Delivery Site Location Setting Description','Co-located with School','restricted_or_unknown_setting'),
            ('Health Center Location Type Description','Mobile','nonpermanent_or_seasonal'),
            ('Site Address','P.O. Box 42','missing_or_mailing_address'),
            ('Site Postal Code','bad','invalid_zip'),
            ('Geocoding Artifact Address Primary X Coordinate','NaN','invalid_coordinates'),
            ('Site Status Description','Inactive','not_active_service_site'),
        ):
            with self.subTest(field=field):
                self.assertEqual(format_row({**ROW,field:value},TIME),(reason,None))
    def test_deduplication_and_reporting(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)/'raw.csv'
            export = Path(directory)/'out.csv'
            with raw.open('w',newline='') as f:
                w = csv.DictWriter(f,fieldnames=REQUIRED_INPUT)
                w.writeheader()
                w.writerows([ROW,{**ROW,'BPHC Assigned Number':'BPS-H80-99'}])
            report = normalize(raw,export,TIME)
            self.assertEqual(report['accepted_rows'],1)
            self.assertEqual(report['input_rows'],2)
            self.assertEqual(report['accepted_by_state'],{'MA':1})
            self.assertEqual(report['rejection_reasons'],{'duplicate_id_or_same_name_and_address':1})
            with export.open() as f:
                self.assertEqual(next(csv.DictReader(f))['source_id'],'BPS-H80-01')
    def test_malformed_contacts(self):
        self.assertEqual(phone('000-000-0000'),'')
        self.assertEqual(website('Not available'),'')
        self.assertEqual(website('https://test@real.example'),'')
if __name__ == '__main__':
    unittest.main()

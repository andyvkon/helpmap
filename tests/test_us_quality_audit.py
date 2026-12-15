import csv
import json
from pathlib import Path
import tempfile
import unittest

from scripts.audit_us_quality import (
    APPROVED_URLS, EXPECTED, STATES, IgnoreRedirect, audit, check_approved_links, location_quality,
    normalize_title, phone_quality, url_quality, write_report,
)
from unittest.mock import patch

class QualityAuditTest(unittest.TestCase):
    def test_field_format_classification(self):
        self.assertEqual(normalize_title("  Ａcme, Inc. "), "acme inc")
        for coords, result in [({},'missing'),({'lat':'39'},'incomplete'),({'lat':'NaN','lng':'-71'},'invalid'),
                               ({'lat':'-91','lng':'-71'},'invalid'),({'lat':'0','lng':'0'},'invalid'),
                               ({'lat':'42','lng':'-71'},'valid_range_only')]:
            self.assertEqual(location_quality(coords),result)
        self.assertEqual(phone_quality("+1 (617) 555-0199 ext. 123"),"valid_nanp_format_only")
        self.assertEqual(phone_quality("not a phone"),"invalid_nanp_format")
        self.assertEqual(phone_quality(""),"missing")
        self.assertEqual(url_quality("https://help.example.org/resources"),"valid_http_format_only")
        self.assertEqual(url_quality("https://name:password@help.example.org"),"invalid_http_format")
    def fixture(self,directory, omit=(), mismatch=False):
        path=Path(directory)
        staging=path/'staging.csv'
        coverage=path/'coverage.json'
        data=[dict(title="Ａcme Help!",category="food",state="IL",review_status="map_candidate",lat="40",lng="-89",phone="bad",source_name="Source 1",source_record_id="1",source_updated="2026-07-20"),
              dict(title="acme help",category="food",state="IL",review_status="referral_only",source_name="Source 2",source_record_id="1")]
        with staging.open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=[x for x in EXPECTED if x not in omit],extrasaction='ignore')
            writer.writeheader()
            writer.writerows(data)
        coverage.write_text(json.dumps(dict(counts=dict(map_candidate=1,referral_only=1),categories=dict(food={
            s:dict(count=1,states_inc_dc_covered=1,missing_states_inc_dc=sorted(STATES-{"IL"}),by_jurisdiction={"IL":2 if mismatch else 1})
            for s in ("map_candidate","referral_only")}))))
        return staging,coverage
    def test_completeness_reconciliation_and_read_only(self):
        with tempfile.TemporaryDirectory() as folder:
            csv_path,cov=self.fixture(folder)
            before=(csv_path.read_bytes(),cov.read_bytes())
            report=audit(csv_path,cov)
            self.assertEqual(before,(csv_path.read_bytes(),cov.read_bytes()))
            self.assertTrue(report['coverage_reconciliation']['matches'])
            self.assertEqual(report['organization_metric']['normalized_resource_titles_proxy'],1)
            self.assertIsNone(report['organization_metric']['confirmed_distinct_legal_organizations'])
            self.assertEqual(report['overall']['coordinate_quality'],dict(missing=1,valid_range_only=1))
            self.assertEqual(report['overall']['source_updated_values'],{"2026-07-20":1})
            self.assertEqual(report['by_source']['Source 1']['field_completeness']['phone']['percent'],100)
            self.assertEqual(report['overall']['phone_quality']['invalid_nanp_format'],1)
            self.assertEqual(report['by_review_status']['referral_only']['field_completeness']['lat']['missing'],1)
            self.assertEqual(report['link_checks']['mode'],'not_requested')
            self.assertEqual(report['coverage_chart']['category_status'][0]['states_plus_dc_covered'],1)
            with self.assertRaises(FileExistsError):
                write_report(report,csv_path)
    def test_schema_and_coverage_disagreement(self):
        with tempfile.TemporaryDirectory() as folder:
            csv_path,cov=self.fixture(folder,omit={'source_url','phone'},mismatch=True)
            report=audit(csv_path,cov)
            self.assertEqual(report['schema']['missing_required_columns'],['source_url'])
            self.assertEqual(report['schema']['missing_expected_columns'],['phone','source_url'])
            self.assertFalse(report['coverage_reconciliation']['matches'])
            self.assertEqual(report['coverage_reconciliation']['differences'][0]['field'],'by_jurisdiction')
    def test_link_checks_are_fixed_head_requests(self):
        self.assertIsNone(IgnoreRedirect().redirect_request(None,None,302,None,None,"https://127.0.0.1/"))
        with patch('scripts.audit_us_quality.request.build_opener') as mock:
            mock.return_value.open.return_value.__enter__.return_value.status=200
            result=check_approved_links()
            actual=[(call.args[0].full_url,call.args[0].get_method(),call.kwargs["timeout"]) for call in mock.return_value.open.call_args_list]
            self.assertEqual(actual,[(url,"HEAD",5) for url in APPROVED_URLS])
            self.assertIn("not verification",result['note'])

if __name__=="__main__":
    unittest.main()

import csv
from pathlib import Path
import tempfile
import unittest

from scripts.sources.build_ca_dor_cohort import build, key


class CaliforniaDORTest(unittest.TestCase):
    def test_normalizes_postal_suffixes_but_preserves_direction(self):
        self.assertEqual(key('500 North Main Street, Yreka, CA, 96097'),
                         key('500 N MAIN ST, YREKA, CA, 96097'))
        self.assertNotEqual(key('500 North Main Street'), key('500 South Main Street'))

    def test_non_exact_county_and_direction_do_not_get_a_pin(self):
        fact=('a','Example','10 N Main St','Placeholder','90001','8885550100','')
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            g=d/'in.csv'
            with g.open('w',newline='') as f:
                csv.writer(f).writerow(['a','','Match','Exact','10 S MAIN ST, PLACEHOLDER, CA, 90001','-118,34','','','06','037'])
            result=build([fact],g,d/'out.csv',d/'county.csv','2026-12-15')
            self.assertEqual(result,{'address_review':1})
            with (d/'out.csv').open(newline='') as f:
                row=next(csv.DictReader(f))
            self.assertFalse(row['lat'])
            self.assertTrue(row['application_url'].endswith('/HowToApply'))

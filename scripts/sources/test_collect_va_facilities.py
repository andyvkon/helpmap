import unittest
from pathlib import Path
from collect_va_facilities import extract_index, parse_detail

class VAFacilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows=list(extract_index((Path(__file__).parent/'fixtures/va_priority_index_excerpt.html').read_text()))
        cls._rows=rows
        cls.row=next(i for i in rows if i[0]=='vha_580GJ')
        cls.body=(Path(__file__).parent/'fixtures/va_texas_city_detail_excerpt.html').read_text()

    def test_index_is_priority_official_and_fixed_sites(self):
        self.assertEqual({x[3] for x in self._rows},{'TX','IL','NV','CA'})
        self.assertTrue(all(x[-1].startswith('https://www.va.gov/') for x in self._rows))
        self.assertTrue(all('mobile' not in (x[1]+' '+x[4]).lower() for x in self._rows))

    def test_real_texas_city_structured_data_not_corrupted_index_numbers(self):
        got=parse_detail(self.body,self.row,'2026-12-15')
        self.assertEqual(got['source_record_id'],'vha_580GJ')
        self.assertEqual(got['category'],'veterans')
        self.assertEqual(got['source_updated'],'2026-12-08')
        self.assertTrue(got['address'].startswith('9300 Emmett'))
        self.assertAlmostEqual(got['lat'],29.40042519)
        self.assertAlmostEqual(got['lng'],-95.01444942)

    def test_mismatched_branch_state_and_out_of_bounds_fail_closed(self):
        self.assertIsNone(parse_detail(self.body.replace('"branchCode":"vha_580GJ"','"branchCode":"vha_other"'),self.row,'2026-12-15'))
        self.assertIsNone(parse_detail(self.body.replace('"addressRegion":"TX"','"addressRegion":"ZZ"'),self.row,'2026-12-15'))
        self.assertIsNone(parse_detail(self.body.replace('"latitude":29.40042519','"latitude":0'),self.row,'2026-12-15'))

if __name__=='__main__': unittest.main()

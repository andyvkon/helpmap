import unittest
from parse_cms_cmhc import certified_cmhc, exact_result, official_site

class CmsCmhcTests(unittest.TestCase):
    def setUp(self):
        self.record=dict(prvdr_type_id="14",prvdr_num="014678",fed_crtfctn_stus_name="Certified",
                         trmntn_exprtn_dt="Not Available",state_cd="AL",zip_cd="35501",
                         st_adr="545 2ND AVENUE, SUITE 120",city_name="JASPER",phne_num="2055550100",
                         fac_name="Example Center")

    def test_scope(self):
        self.assertTrue(certified_cmhc(self.record))
        self.assertFalse(certified_cmhc(dict(self.record, fed_crtfctn_stus_name="Terminated")))
        self.assertFalse(certified_cmhc(dict(self.record, prvdr_type_id="13")))
        self.assertFalse(certified_cmhc(dict(self.record, prvdr_num="010001")))

    def test_location(self):
        self.assertEqual(official_site(self.record)[-1], "545 2ND AVENUE")
        self.assertIsNone(official_site(dict(self.record,st_adr="PO BOX 915")))

    def test_exact_geocode(self):
        row=["014678","545 2ND AVENUE, JASPER, AL, 35501","Match","Exact",
             "545 2ND AVE, JASPER, AL, 35501","-87.02,33.82","123","L"]
        self.assertEqual(exact_result(row,"AL","35501"),(33.82,-87.02))
        self.assertIsNone(exact_result(row,"AL","35502"))
        row[3]="Non_Exact"
        self.assertIsNone(exact_result(row,"AL","35501"))

if __name__=="__main__":
    unittest.main()

from datetime import date
import json
from pathlib import Path
import tempfile
import unittest

from scripts.sources.build_ca_sud_outpatient import parse, build

TODAY = date(2026,12,15)


def feature(**overrides):
    attrs = dict(Type_of_Application="Certified", Program_Code="NON",
                 Expiration_Date="12/31/2027", Application_Number="AB123",
                 Facility_Name="Community clinic", Facility_Address1="100 Market St",
                 Facility_City="Oakland", Facility_State="CA", Facility_Zip="94607",
                 Facility_Phone="5105550100", CountyName="Alameda County")
    return {"attributes":{**attrs,**overrides},"geometry":{"x":-122.25,"y":37.78}}


class TestCaSud(unittest.TestCase):
    def test_preserves_category_and_does_not_claim_open_or_free(self):
        parsed, reason = parse(feature(), TODAY)
        self.assertIsNone(reason)
        row = parsed[-1]
        self.assertEqual(row["category"], "substance-use")
        self.assertEqual(row["phone"], "+15105550100")
        self.assertIn("confirm intake", row["summary"])
        self.assertNotIn("free", row["summary"])

    def test_program_and_expiration_filters(self):
        cases = [(dict(Program_Code="RES"),"not_certified_nonresidential"),
                 (dict(Type_of_Application="Licensed"),"not_certified_nonresidential"),
                 (dict(Expiration_Date="12/15/2026"),"expired_or_same_day_certification"),
                 (dict(Expiration_Date="unavailable"),"invalid_certification_date")]
        for fields, expected in cases:
            self.assertEqual(parse(feature(**fields), TODAY), (None, expected))

    def test_restricts_sensitive_locations_and_requires_public_contact(self):
        cases = [(dict(Facility_Name="Confidential Center"),"restricted_or_nonstreet_location"),
                 (dict(Facility_Address1="PO Box 11"),"restricted_or_nonstreet_location"),
                 (dict(Facility_Phone=""),"incomplete_location_or_contact")]
        for fields, expected in cases:
            self.assertEqual(parse(feature(**fields), TODAY), (None, expected))

    def test_incomplete_arcgis_output_fails_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            source=p/"source.json"
            source.write_text(json.dumps({"spatialReference":{"wkid":4326},"features":[feature()],"exceededTransferLimit":True}))
            with self.assertRaises(ValueError):
                build(source,1,p/"boundary.zip",p/"out.csv",p/"counties.csv",TODAY,date(2026,11,12))
            self.assertFalse((p/"out.csv").exists())

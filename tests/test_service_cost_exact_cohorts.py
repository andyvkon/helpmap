"""Exact existing-source fee policies; no live DB or network."""
import json
import unittest
from pathlib import Path
from collections import Counter
from app.service_cost import service_cost
class ExistingCostPolicyTests(unittest.TestCase):
    def test_exact_168_positive_and_spoof_guard(self):
        rows=json.loads(Path(__file__).with_name("service_cost_exact_cohorts.json").read_text())
        self.assertEqual(Counter(r[-1] for r in rows), {"lsc":128,"il_liheap":11,"ccc":10,"nd_education":10,"nd_workforce":9})
        self.assertEqual(len(set(tuple(r[:6]) for r in rows)),168)
        for r in rows:
            values=r[:6]
            self.assertEqual(service_cost(*values),"free",values)
            for i in range(6):
                spoof=values.copy();spoof[i]+="__spoof__"
                self.assertEqual(service_cost(*spoof),"unknown",spoof)
        self.assertEqual(service_cost("affordable-housing","Private HUD apartment","IL","U.S. HUD","https://hud.gov/","unknown"),"unknown")
        self.assertEqual(service_cost("legal","Closeout","TN","Legal Services Corporation","https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json","lsc:TN-4"),"unknown")
        self.assertEqual(service_cost("emergency-shelter","Generic Shelter","IL","Unknown nonprofit","https://example.invalid","unknown"),"unknown")

    def test_exact_prior_imported_132_policy_and_spoof_guard(self):
        rows=json.loads(Path(__file__).with_name("service_cost_imported_cohorts.json").read_text())
        self.assertEqual(Counter((r[0],r[2]) for r in rows),{("snap","PA"):46,("snap","CA"):38,("wic","IL"):18,("wic","CO"):12,("wic","NV"):11,("wic","TX"):4,("wic","DC"):3})
        self.assertEqual(len(set(tuple(r[:6]) for r in rows)),132)
        for r in rows:
            values=r[:6]
            self.assertEqual(service_cost(*values),"free",values)
            for i in range(6):
                spoof=values.copy();spoof[i]+="__spoof__"
                self.assertEqual(service_cost(*spoof),"unknown",spoof)

    def test_exact_existing_imported_79_and_spoof_guard(self):
        rows=json.loads(Path(__file__).with_name("service_cost_existing_imported_79.json").read_text())
        self.assertEqual(Counter(r[-1] for r in rows),{"mn_careerforce":40,"mn_abe":26,"nd_education":7,"ccc":4,"morton":1,"llcc":1})
        self.assertEqual(len(set(tuple(r[:6]) for r in rows)),79)
        for r in rows:
            values=r[:6]
            self.assertEqual(service_cost(*values),"free",values)
            for i in range(6):
                spoof=values.copy();spoof[i]+="__spoof__"
                self.assertEqual(service_cost(*spoof),"unknown",spoof)

    def test_exact_10_food_services_and_52_wioa_price_unknown(self):
        food=json.loads(Path(__file__).with_name("service_cost_food_10.json").read_text())
        wioa=json.loads(Path(__file__).with_name("wioa_guidance_52.json").read_text())
        self.assertEqual(len(food),10)
        self.assertEqual(len(wioa),52)
        for r in food:
            self.assertEqual(service_cost(*r[:6]),"free",r)
            for i in range(6):
                spoof=r[:6].copy();spoof[i]+="__spoof__"
                self.assertEqual(service_cost(*spoof),"unknown",spoof)
        for r in wioa:self.assertEqual(service_cost(*r),"unknown",r)

    def test_cost_policy_category_fastpath_has_all_supported_cohorts(self):
        from app.service_cost import COST_POLICY_CATEGORIES, ADDITIONAL_FREE_SERVICES
        self.assertTrue({r[0] for r in ADDITIONAL_FREE_SERVICES} <= COST_POLICY_CATEGORIES)
        self.assertTrue({"snap","utility","benefits","jobs","wic","childcare","free-clinics","health-insurance-enrollment"} <= COST_POLICY_CATEGORIES)
        for category in ("affordable-housing","medical","emergency-shelter","dental","domestic-violence","financial","unknown",None):
            self.assertEqual(service_cost(category,"Synthetic resource","IL","Illinois Department of Human Services","https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5","X"),"unknown")

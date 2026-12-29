"""Exact signed candidate fee policy: no category, source or identity inference."""
import json
import unittest
from pathlib import Path
from app.service_cost import service_cost, ADDITIONAL_FREE_SERVICES
F=('category','title','state','source_name','source_url','source_record_id')
FIXTURE=json.loads((Path(__file__).parent/'fee_candidate_39.json').read_text())
class FeeCandidate39Tests(unittest.TestCase):
    def test_exact_candidate_profiles(self):
        self.assertEqual(len(FIXTURE),230)
        self.assertEqual(sum(x['newProfile'] is not None for x in FIXTURE),39)
        for x in FIXTURE:
            vals=tuple(x['resource'][k] for k in F)
            self.assertEqual(service_cost(*vals),x['expected'],vals)
            if x['newProfile']:
                self.assertIn(vals,ADDITIONAL_FREE_SERVICES)
    def test_each_spoof_is_unknown(self):
        for x in FIXTURE:
            if not x['newProfile']:continue
            vals=tuple(x['resource'][k] for k in F)
            for i in range(6):
                changed=list(vals);changed[i]={0:'unsupported',2:'XX',4:'https://invalid.example.test'}.get(i,vals[i]+'-changed')
                self.assertEqual(service_cost(*changed),'unknown',(i,changed))
if __name__=='__main__':unittest.main()

"""Price performance fast path must not hide positive evidence or infer fees."""
import unittest
from app import service_cost as m

class CostURLGateTests(unittest.TestCase):
    def test_broad_positive_rules_and_url_normalization(self):
        clinic_id,clinic_name=next(iter(m.CA_FREE_CLINIC_NAMES.items()))
        cms_id,(cms_state,cms_name)=next(iter(m.CMS_ENROLLMENT_OFFICES.items()))
        rows=[
          ('snap','Illinois DHS SNAP application office - Fixture','IL','Illinois Department of Human Services',m.IL_SNAP_URL,'123'),
          ('utility','HEAP application office','MA','Synthetic source',m.MA_HEAP_URL,'123'),
          ('benefits','Social Security field office - Fixture','IL','Social Security Administration',m.SSA_URL,'A12'),
          ('jobs','Fixture Job Corps','IL','U.S. Department of Labor / Job Corps',m.JOBCORPS_URL,'123'),
          ('wic','Fixture WIC','NY','New York State Department of Health',m.NY_WIC_URL,'123-12'),
          ('wic','Fixture WIC Clinic','TX','Austin Public Health',m.AUSTIN_WIC_URL,'fixture'),
          ('childcare','Fixture Head Start','IL','HHS Administration for Children and Families / Office of Head Start',m.HEADSTART_URL,'123'),
          ('free-clinics',clinic_name,'CA',m.CA_FREE_CLINIC_SOURCE,m.CA_FREE_CLINIC_URL,clinic_id),
          ('health-insurance-enrollment',cms_name,cms_state,m.CMS_ENROLLMENT_SOURCE,m.CMS_ENROLLMENT_URL,cms_id),
        ]
        for cat,title,state,source,url,sid in rows:
            with self.subTest(category=cat,url=url):
                self.assertEqual(m.service_cost(cat,title,state,source,url,sid),'free')
                self.assertEqual(m.service_cost(' '+cat.upper()+'\t',title,state,source,' '+url+'\n',sid),'free')
                for spoof in (url+'/',url.upper(),None,'https://example.invalid'):
                    self.assertEqual(m.service_cost(cat,title,state,source,spoof,sid),'unknown')
    def test_exact_reviewed_tuples_remain_reachable(self):
        for row in m.ADDITIONAL_FREE_SERVICES:
            self.assertIn((row[0],row[4]),m.COST_POLICY_CATEGORY_URLS)
            self.assertEqual(m.service_cost(*row),'free')
            changed=list(row);changed[4]+='__spoof__'
            self.assertEqual(m.service_cost(*changed),'unknown')

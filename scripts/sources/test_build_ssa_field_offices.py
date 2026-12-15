import unittest
from scripts.sources.build_ssa_field_offices import safe_match, checked_county

class FieldOfficeMatchTest(unittest.TestCase):
    def test_requires_exact_street_direction_state_and_zip(self):
        r=dict(address="80 North Main Street",city="Wheaton",state="IL",zip="60187")
        m=["R01","","Match","Exact","80 N MAIN ST, WHEATON, IL, 60187","-88,42","","","17","043"]
        self.assertTrue(safe_match(r,m))
        for i,x in [(3,"Non_Exact"),(4,"80 S MAIN ST, WHEATON, IL, 60187"),(4,"80 N MAIN ST, WHEATON, IL, 60189"),(8,"19")]:
            new=m.copy()
            new[i]=x
            self.assertFalse(safe_match(r,new))


    def test_connecticut_uses_independent_modern_planning_region(self):
        g=["id","","Match","Exact","35 COURTLAND ST, BRIDGEPORT, CT, 06604","-73,41","","","09","001"]
        self.assertTrue(checked_county("09120",g))
        self.assertFalse(checked_county("17031",g))
        self.assertFalse(checked_county(None,g))

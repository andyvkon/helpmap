import unittest
from scripts.coverage_target import rows

class CoverageTargetTest(unittest.TestCase):
    def test_surplus_never_fills_another_state_or_uses_referrals(self):
        baseline={"categories":{"food":{"map_candidate":{"by_jurisdiction":{"IL":4}}}}}
        current={"categories":{"food":{"map_candidate":{"by_jurisdiction":{"IL":105,"TX":1}},
                                      "referral_only":{"by_jurisdiction":{"TX":400}}}}}
        r={(row[0],row[1]):row for row in rows(current,baseline)}
        self.assertEqual(len(r),51)
        self.assertEqual(r["IL","food"][2:],(4,105,101,100,0))
        self.assertEqual(r["TX","food"][2:],(0,1,1,100,99))

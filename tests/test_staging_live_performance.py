import math,unittest
from staging_live_performance import LIMITS,score,choose_fixture,fixture_key
def report(seconds=.3,status="measured"):
 return {"protocol":"HM-UX-v1","status":status,"measurement_series":{k:[{"status":"pass","seconds":seconds} for _ in range(3)] for k in LIMITS}}
class PerformanceContract(unittest.TestCase):
 def test_score_ceiling_floor_and_medians(self):
  self.assertEqual(score(report())["score_out_of_20"],20)
  self.assertEqual(score(report(10))["score_out_of_20"],4)
  r=report();r["measurement_series"]["cold_map"][0]["seconds"]=9
  self.assertEqual(score(r)["score_out_of_20"],20)
  for trials in r["measurement_series"].values():
   for t in trials:t["status"]="functional_fail"
  self.assertEqual(score(r)["score_out_of_20"],1)
 def test_exact_thresholds(self):
  r=report()
  for k,b in LIMITS.items():
   for trial in r["measurement_series"][k]:trial["seconds"]=b[1]
  self.assertEqual(score(r)["score_out_of_20"],16)
 def test_missing_or_four_trials_na(self):
  for mutate in (lambda r:r["measurement_series"]["cold_map"].pop(),lambda r:r["measurement_series"]["cold_map"].append({"status":"pass","seconds":.3})):
   r=report();mutate(r);self.assertIsNone(score(r)["score_out_of_20"])
 def test_invalid_numeric_or_noncomparable_na(self):
  for n in (float("nan"),float("inf"),-1,True):
   r=report();r["measurement_series"]["cold_map"][0]["seconds"]=n
   self.assertIsNone(score(r)["score_out_of_20"])
  for status in ("incomplete","count_changed","blocked"):
   self.assertIsNone(score(report(status=status))["score_out_of_20"])
 def test_stable_fixture_key_pin_and_missing(self):
  a={"id":8,"name":"Alpha","source":"Registry","sourceUrl":"https://source.example","source_record_id":"x"}
  b={**a,"id":9,"name":"Beta"}
  self.assertEqual(choose_fixture([a,b]),choose_fixture([b,a]))
  k=fixture_key(a);self.assertEqual(choose_fixture([b,a],k),(k,a))
  self.assertEqual(choose_fixture([b],k),(None,None))
  self.assertEqual(choose_fixture([{"id":None}]),(None,None))
if __name__=="__main__":unittest.main()

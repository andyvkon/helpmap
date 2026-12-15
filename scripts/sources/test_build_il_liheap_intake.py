import unittest
from build_il_liheap_intake import coordinates


class TestCensusGate(unittest.TestCase):
    def test_approximate_only_if_exact_and_zip_agrees(self):
        exact = ["id", "query", "Match", "Exact", "721 S QUENTIN RD, PALATINE, IL, 60067", "-88.06,42.09"]
        self.assertEqual(coordinates(exact, "60067"), ("42.09", "-88.06"))
        self.assertEqual(coordinates(exact, "60187"), ("", ""))
        self.assertEqual(coordinates(exact[:3] + ["Non_Exact"] + exact[4:], "60067"), ("", ""))
    def test_bad_coordinates_and_tie(self):
        self.assertEqual(coordinates(["id", "query", "Tie"], "60067"), ("", ""))
        self.assertEqual(coordinates(["id", "query", "Match", "Exact", "A, IL, 60067", "nan,42.09"], "60067"), ("", ""))

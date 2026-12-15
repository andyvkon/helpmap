import csv
from pathlib import Path
import tempfile
import unittest

from shapely.geometry import box
from shapely.strtree import STRtree

from county_coverage import join_point, register_key, write_assignments


class CountyJoinTests(unittest.TestCase):
    def setUp(self):
        self.counties = [
            ('01001', 'Example County', 'AL', box(-87, 32, -86, 33)),
            ('01003', 'Next County', 'AL', box(-86, 32, -85, 33)),
            ('13001', 'Example County', 'GA', box(-85, 32, -84, 33)),
        ]
        self.polygons = [g for _,_,_,g in self.counties]
        self.tree = STRtree(self.polygons)

    def join(self, state, lat, lng):
        return join_point(self.tree, self.polygons, self.counties, state, lat, lng)

    def test_preserves_leading_zero_geoid(self):
        self.assertEqual(self.join('AL',32.5,-86.5), ('01001','assigned_approximately'))

    def test_exact_and_near_boundary_remain_unknown(self):
        for lng in (-86.0,-86.0001):
            self.assertEqual(self.join('AL',32.5,lng), (None,'border_or_overlap'))

    def test_mismatch_and_outlying_remain_unknown(self):
        self.assertEqual(self.join('AL',32.5,-84.5), (None,'source_state_disagrees_with_polygon'))
        self.assertEqual(self.join('AL',0.5,-1), (None,'no_county_polygon_hit'))

    def test_territory_missing_and_invalid_remain_unknown(self):
        self.assertEqual(self.join('PR',32.5,-86.5), (None,'territory_out_of_scope'))
        self.assertEqual(self.join('',32.5,-86.5), (None,'missing_or_unrecognized_state'))
        self.assertEqual(self.join('AL','nan',-86.5), (None,'invalid_or_missing_point'))


class AssignmentTests(unittest.TestCase):
    def test_exact_key_and_leading_zero_round_trip_and_no_extra_data(self):
        keys = {}
        row = dict(source_name="Source — Exact ", source_record_id="0004", category="medical", lat=25, phone="fake")
        self.assertTrue(register_key(keys, row, "01001"))
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/"join.csv"
            write_assignments(p, keys)
            with p.open(encoding="utf-8") as source:
                rows = list(csv.DictReader(source))
        self.assertEqual(rows, [dict(source_name="Source — Exact ", source_record_id="0004", category="medical", county_geoid="01001")])

    def test_disagreement_and_missing_key_not_emitted(self):
        keys = {}
        row = dict(source_name="Source", source_record_id="A", category="medical")
        register_key(keys, row, "01001")
        register_key(keys, row, None)
        register_key(keys, row, "01001")
        self.assertIsNone(keys[("Source","A","medical")])
        self.assertFalse(register_key(keys, dict(row,source_record_id=""), "01001"))


if __name__ == '__main__':
    unittest.main()

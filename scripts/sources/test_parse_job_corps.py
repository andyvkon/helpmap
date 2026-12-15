import json
import unittest

from parse_job_corps import normalize


def fixture(state="NM", source_id=302, name="Albuquerque Job Corps Center", city="Albuquerque",
            postal="87104", coordinates=(35.10879, -106.66229)):
    return dict(nid=source_id, title=name, address_one="1500 Indian School Rd NW", city=city, state=state,
                zip=postal, position=dict(lat=coordinates[0], lng=coordinates[1]), info_url="https://albuquerque.jobcorps.gov")


def raw(*entries):
    return json.dumps(dict(status="success", data=dict(map_data=entries))).encode()


class ParserTests(unittest.TestCase):
    def test_preserves_all_locations_once_and_audits_coverage(self):
        rows, report = normalize(raw(fixture(), fixture()), {}, '2026-12-15')
        self.assertEqual((1, 1, 2), (len(rows), report["states_covered"], report["upstream_records"]))
        self.assertEqual(("jobs", "87104", 35.10879, -106.66229), tuple(rows[0][k] for k in ("category", "zip", "lat", "lng")))
        self.assertEqual("", rows[0]["phone"])

    def test_does_not_invent_nonexistent_coordinates(self):
        rows, report = normalize(raw(fixture(coordinates=(0, 0))), {}, '2026-12-15')
        self.assertEqual([], rows)
        self.assertEqual(1, len(report['rejected']))

    def test_uses_documented_wind_river_correction_and_main_phone(self):
        data = raw(fixture(state="IA", source_id=322, name="Wind River Job Corps Center", city="Riverton",
                           postal="82501", coordinates=(43.044724, -108.4399)))
        region = {4: b"<tr><td><strong>Wind River Job Corps Center</strong><br>4200 Airport Rd<br>Riverton, WY 82501<br>307-857-9700<br>Fax: 307-856-9839</td><td>Other details</td></tr>"}
        rows, report = normalize(data, region, '2026-12-15')
        self.assertEqual("WY", rows[0]["state"])
        self.assertEqual("307-857-9700", rows[0]["phone"])
        self.assertEqual("IA", report["corrections"][0]["before"])
        self.assertEqual([], normalize(data, {}, '2026-12-15')[0])


if __name__ == '__main__':
    unittest.main()

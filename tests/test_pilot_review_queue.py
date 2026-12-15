from datetime import date
import unittest

from scripts.pilot_review_queue import render, select

TODAY = date(2026, 12, 15)


def row(**changes):
    data = dict(title="Clinic", category="medical", county_geoid="17031", state="IL",
                city="Chicago", zip="60601", address="1 Main Street", lat="41.88", lng="-87.63",
                input_file="clinics.csv", source_name="Source", source_url="https://example.org/source",
                source_record_id="001", retrieved="2026-12-14", phone="3125550100",
                review_status="map_candidate")
    return {**data, **changes}


class PilotQueueTest(unittest.TestCase):
    def run_queue(self, rows, limit=3):
        return select(enumerate(rows), "17031", {"medical", "domestic-violence"}, limit, TODAY)

    def test_excludes_protected_stale_non_map_wrong_county(self):
        result = self.run_queue([row(), row(category="domestic-violence"), row(source_record_id="003", retrieved="2024-01-01"),
                                 row(source_record_id="004", review_status="address_review"), row(source_record_id="005", county_geoid="17043"),
                                 row(source_record_id="006", summary="Confidential safe house")])
        self.assertEqual([r["source_record_id"] for r in result["medical"]], ["001"])
        self.assertNotIn("domestic-violence", result)

    def test_duplicate_outside_county_rejected_globally(self):
        result = self.run_queue([row(), row(county_geoid="17043"), row(source_record_id="002")])
        self.assertEqual([r["source_record_id"] for r in result["medical"]], ["002"])

    def test_capped_and_prefers_direct_provider_url(self):
        records = [row(title="A"), row(title="Z", source_record_id="002", url="https://example.org/provider")]
        self.assertEqual(self.run_queue(records, 1), self.run_queue(list(reversed(records)), 1))
        self.assertEqual(self.run_queue(records, 1)["medical"][0]["title"], "Z")

    def test_escaped_and_no_non_https_href(self):
        markup = render({"medical": [row(title="<script>alert(1)</script>", url="javascript:alert(1)",
                                        application_url="http://example.org/insecure")]}, "17031", TODAY)
        self.assertIn("&lt;script&gt;", markup)
        self.assertNotIn("<script>", markup)
        self.assertNotIn('href="javascript:', markup)
        self.assertNotIn('href="http:', markup)
        self.assertIn("Not approved for publication", markup)
        self.assertIn("Listed hours:", markup)
        self.assertIn("Listed eligibility:", markup)

import csv
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts.release_gate import audit, fingerprint, read_decisions, source_key


DAY = date(2026, 11, 20)


def candidate(**changes):
    row = {
        "title": "Fixture Program", "category": "medical", "address": "123 Fixture Street",
        "city": "Palatine", "state": "IL", "zip": "60074", "lat": "42.10", "lng": "-88.0",
        "review_status": "map_candidate", "source_name": "Fixture Publisher", "input_file": "source.csv",
        "source_url": "https://example.test/dataset#record", "source_record_id": "fixture",
        "retrieved": "2026-11-13T12:08:00+00:00", "source_updated": "2026-10-01",
        "source_status": "directory-listed", "phone": "+18475550110", "url": "https://example.test/provider",
        "input_row": "7", "summary": "Fixture description",
    }
    row.update(changes)
    return row


def source_for(row, **changes):
    f, name, url = source_key(row)
    source = {
        "input_file": f, "source_name": name, "source_url": url, "decision": "approve", "reviewer": "fixture-reviewer",
        "approved_on": "2026-11-01", "expires_on": "2026-12-01", "reuse_basis": "synthetic mock",
        "rights_evidence_url": "https://example.test/rights", "public_row_reuse_permitted": True,
    }
    source.update(changes)
    return source


def review_for(row, **changes):
    review = {
        "record_fingerprint": fingerprint(row), "decision": "approve", "reviewer": "fixture-reviewer",
        "reviewed_on": "2026-11-18", "intake_evidence_url": "https://example.test/intake",
        "public_address_confirmed": True, "public_contact_confirmed": True, "current_service_confirmed": True,
        "eligibility_confirmed": True, "contains_sensitive_data": False,
        "intake_mode": "by_appointment", "intake_notes": "Synthetic fixture appointment",
        "eligibility_summary": "Illustrative fixture eligibility",
    }
    review.update(changes)
    return review


class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.csv = self.root / "resource_review.csv"

    def write(self, *rows):
        keys = list(dict.fromkeys(k for row in rows for k in row))
        with self.csv.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)

    def run_gate(self, *rows, sources=(), reviews=()):
        self.write(*rows)
        return audit([self.csv], {source_key(r): r for r in sources},
                     {r["record_fingerprint"]: r for r in reviews}, DAY)

    def test_default_deny_redacted_and_readonly(self):
        row = candidate()
        result = self.run_gate(row)
        self.assertEqual(result["eligible_for_manual_release"], 0)
        self.assertEqual(result["block_reasons_nonexclusive"], {"record_not_approved": 1, "source_not_approved": 1})
        result_text = json.dumps(result)
        self.assertNotIn(row["title"], result_text)
        self.assertNotIn(row["address"], result_text)
        self.assertNotIn(row["source_url"], result_text)
        self.assertEqual(0, result["published"])
        self.assertEqual([self.csv], list(self.root.iterdir()))

    def test_requires_both_reviews_and_reports_eligibility_only(self):
        row = candidate()
        source, review = source_for(row), review_for(row)
        self.assertEqual(self.run_gate(row, sources=[source])["blocked"], 1)
        self.assertEqual(self.run_gate(row, reviews=[review])["blocked"], 1)
        passed = self.run_gate(row, sources=[source], reviews=[review])
        self.assertEqual(passed["eligible_for_manual_release"], 1)
        self.assertEqual(passed["published"], 0)
        self.assertEqual(passed["eligible_identifiers_only"][0]["record_fingerprint"], fingerprint(row))
        self.assertNotIn(row["address"], json.dumps(passed))

    def test_row_change_invalidates_exact_review(self):
        row = candidate()
        source, review = source_for(row), review_for(row)
        changed = dict(row, address="456 Fixture Street")
        result = self.run_gate(changed, sources=[source], reviews=[review])
        self.assertEqual(result["blocked"], 1)
        self.assertEqual(result["unused_record_reviews"], 1)
        self.assertEqual(fingerprint(dict(row, input_row="100")), fingerprint(row))

    def test_source_expiration_and_review_date_are_independent(self):
        row = candidate()
        for changes, reason in [
            ({"reviewed_on": "2026-10-18"}, "record_review_stale_or_invalid"),
            ({"reviewed_on": "2026-11-21"}, "record_review_stale_or_invalid"),
            ({"reviewed_on": "2026-11-12"}, "record_review_stale_or_invalid"),
            ({"public_address_confirmed": "yes"}, "record_review_incomplete_or_unsafe"),
            ({"eligibility_confirmed": False}, "record_review_incomplete_or_unsafe"),
            ({"contains_sensitive_data": True}, "record_review_incomplete_or_unsafe"),
            ({"public_contact_confirmed": False}, "record_review_incomplete_or_unsafe"),
        ]:
            with self.subTest(changes=changes):
                result = self.run_gate(row, sources=[source_for(row)], reviews=[review_for(row, **changes)])
                self.assertIn(reason, result["block_reasons_nonexclusive"])
        result = self.run_gate(row, sources=[source_for(row, expires_on="2026-11-10")], reviews=[review_for(row)])
        self.assertIn("source_approval_incomplete_or_expired", result["block_reasons_nonexclusive"])

    def test_no_override_for_sensitive_referral_or_incomplete_rows(self):
        for changes, reason in [
            ({"category": "domestic-violence"}, "protected_or_sensitive"),
            ({"summary": "Address withheld for safety"}, "protected_or_sensitive"),
            ({"review_status": "referral_only"}, "not_map_candidate"),
            ({"lat": "nan"}, "missing_or_invalid_point_fields"),
            ({"address": "Post Office Box 42"}, "missing_or_invalid_point_fields"),
            ({"source_updated": "2022-02-01"}, "invalid_or_stale_source_update"),
            ({"retrieved": ""}, "invalid_or_stale_retrieval"),
            ({"source_status": "temporarily_closed", "source_updated": "2026-09-12"}, "inactive_or_unreliable_source_status"),
            ({"phone": "", "url": ""}, "missing_public_contact"),
        ]:
            with self.subTest(changes=changes):
                row = candidate(**changes)
                result = self.run_gate(row, sources=[source_for(row)], reviews=[review_for(row)])
                self.assertEqual(result["eligible_for_manual_release"], 0)
                self.assertIn(reason, result["block_reasons_nonexclusive"])

    def test_duplicate_identity_blocks_all_copies(self):
        one, two = candidate(), candidate(address="999 Fixture Street")
        result = self.run_gate(one, two, sources=[source_for(one)], reviews=[review_for(one), review_for(two)])
        self.assertEqual(result["block_reasons_nonexclusive"], {"duplicate_staged_snapshot": 2})
        self.assertEqual(result["eligible_for_manual_release"], 0)

    def test_us_territory_can_have_negative_latitude(self):
        row = candidate(city="Pago Pago", state="AS", zip="96799", lat="-14.28", lng="-170.70")
        self.assertEqual(self.run_gate(row, sources=[source_for(row)], reviews=[review_for(row)])
                         ["eligible_for_manual_release"], 1)

    def test_invalid_decisions_are_input_errors(self):
        entry = source_for(candidate())
        path = self.root / "permissions.json"
        path.write_text(json.dumps([entry, entry]))
        with self.assertRaises(ValueError):
            read_decisions(path, kind="source approvals")
        path.write_text('[{"decision":"hold","decision":"approve"}]')
        with self.assertRaises(ValueError):
            read_decisions(path, kind="source approvals")

    def test_cli_reports_failure_without_any_write(self):
        self.write(candidate())
        cwd = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, "-m", "scripts.release_gate", "report", str(self.csv),
                                 "--as-of", DAY.isoformat(), "--fail-on-blocked"],
                                cwd=cwd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(json.loads(result.stdout)["published"], 0)
        self.assertEqual([self.csv], list(self.root.iterdir()))


if __name__ == "__main__":
    unittest.main()

"""Audit HelpMap staging for manual release eligibility. Never writes data or publishes."""
import argparse
from collections import Counter
import csv
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
import unicodedata

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.stage_us_resources import CATEGORIES, STATES, TERRITORIES, normalize_public_phone

CANONICAL_INPUT = frozenset({"input_file", "source_name", "source_url", "source_record_id", "category", "review_status",
                             "title", "address", "city", "state", "zip", "lat", "lng", "retrieved"})
SOURCE_KEY = ("input_file", "source_name", "source_url")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
HASH_IGNORED = frozenset({"input_row"})
PRIVATE = re.compile(r"\b(?:confidential|protected\s+shelter|address\s+withheld|private\s+(?:address|residence|home)|"
                     r"non[ -]?public\s+(?:location|site|address)|safe[ -]?house)\b", re.I)
INACTIVE = re.compile(r"\b(?:historical|legacy|closed|inactive|seasonal|temporary|expired|suspended|archived|temporarily closed|"
                      r"non[ -]?public|appointment\s+unavailable|private|temporary_closed)\b", re.I)
MAILING = re.compile(r"^\s*(?:P\s*\.?\s*O\s*\.?\s*Box\b|Post\s+Office\s+Box\b|(?:PMB|BOX)\s+\d|"
                     r"(?:RR|Rural Route|HC)\s*\d+\s+Box\b)", re.I)
INTAKE = frozenset({"walk_in", "by_appointment", "contact_first"})
PROTECTED_CATEGORIES = frozenset({"domestic-violence"})
VERSION = "helpmap-release-gate/1"
MAX_REVIEW_DAYS = 30
MAX_SOURCE_DAYS = 366


def value(row, key):
    raw = row.get(key)
    return raw.strip() if isinstance(raw, str) else ""


def clean_url(raw, *, remove_fragment=False):
    if not raw or any(c.isspace() or ord(c) < 32 for c in raw) or "\\" in raw:
        return ""
    try:
        p = urlsplit(raw)
        _ = p.port
        if (p.scheme not in {"http", "https"} or not p.hostname or
                p.username is not None or p.password is not None):
            return ""
    except ValueError:
        return ""
    return (p._replace(fragment="") if remove_fragment else p).geturl()


def normalized_file(raw):
    return raw if raw not in {"", ".", ".."} and "/" not in raw and "\\" not in raw and not any(ord(c) < 32 for c in raw) else ""


def source_key(row):
    return normalized_file(value(row, "input_file")), value(row, "source_name"), clean_url(value(row, "source_url"), remove_fragment=True)


def fingerprint(row):
    # Bind the decision to the entire staging row except volatile upstream line numbering.
    canonical = {k: unicodedata.normalize("NFC", v or "").strip()
                 for k, v in row.items() if k is not None and k not in HASH_IGNORED}
    stable = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256((VERSION + "\n" + stable).encode("utf-8")).hexdigest()


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        if len(set(header)) != len(header) or not CANONICAL_INPUT.issubset(header):
            raise ValueError("invalid staging header; expected the resource_review.csv export")
        for index, row in enumerate(reader, 1):
            if None in row or any(item is None for item in row.values()):
                raise ValueError(f"malformed CSV data row {index}")
            yield index, row


def parse_date(text, allow_time=False):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    if allow_time and re.fullmatch(r"\d{4}-\d{2}-\d{2}T.+", text):
        try:
            when = datetime.fromisoformat(text)
            if when.tzinfo is not None:
                return when.astimezone(timezone.utc).date()
        except ValueError:
            pass
    return None


def reject_duplicate_fields(pairs):
    out = {}
    for key, value_ in pairs:
        if key in out:
            raise ValueError("duplicate JSON key in reviewer decisions")
        out[key] = value_
    return out


def read_decisions(path, *, kind):
    if path is None:
        return {}
    raw = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=reject_duplicate_fields)
    if not isinstance(raw, list):
        raise ValueError(f"{kind} must be a JSON array")
    result = {}
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError(f"{kind} entries must be objects")
        if entry.get("decision") not in {"approve", "hold", "deny"}:
            raise ValueError(f"invalid {kind} decision; use approve, hold or deny")
        if kind == "source approvals":
            key = source_key(entry)
            if not all(key) or value(entry, "source_url") != key[-1]:
                raise ValueError("source approvals require exact input_file, source_name and source_url with no fragment")
        else:
            key = value(entry, "record_fingerprint")
            if not DIGEST.fullmatch(key):
                raise ValueError("record reviews require a valid record_fingerprint")
        if key in result:
            raise ValueError(f"duplicate entry in {kind}; resolve conflict before auditing")
        result[key] = entry
    return result


def coordinates_ok(row):
    try:
        lat, lng = float(value(row, "lat")), float(value(row, "lng"))
        return math.isfinite(lat) and math.isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180 and (lat, lng) != (0, 0)
    except ValueError:
        return False


def assess(row, source, review, as_of):
    reasons = set()
    category = value(row, "category")
    if value(row, "review_status") != "map_candidate":
        reasons.add("not_map_candidate")
    safety_text = " ".join(value(row, k).replace("_", " ") for k in (
        "location_kind", "location_type", "source_setting", "address_status", "source_status",
        "service_name", "title", "address", "summary"
    ))
    if category in PROTECTED_CATEGORIES or PRIVATE.search(safety_text):
        reasons.add("protected_or_sensitive")
    if any(INACTIVE.search(value(row, k).replace("_", " "))
           for k in ("source_status", "location_type", "record_status", "detail_type", "verification_status")):
        reasons.add("inactive_or_unreliable_source_status")
    street = value(row, "address")
    if (not value(row, "title") or category not in CATEGORIES or not value(row, "source_record_id") or
            not all(source_key(row)) or not street or MAILING.search(street) or not value(row, "city") or
            value(row, "state") not in STATES | TERRITORIES or not re.fullmatch(r"[0-9]{5}", value(row, "zip")) or
            not coordinates_ok(row)):
        reasons.add("missing_or_invalid_point_fields")
    urls = [value(row, k) for k in ("url", "application_url", "source_url")]
    if any(url and not clean_url(url) for url in urls):
        reasons.add("invalid_web_url")
    if not normalize_public_phone(value(row, "phone")) and not any(clean_url(url) for url in urls[:2]):
        reasons.add("missing_public_contact")
    retrieved = parse_date(value(row, "retrieved"), allow_time=True)
    if not retrieved or not (0 <= (as_of - retrieved).days <= MAX_SOURCE_DAYS):
        reasons.add("invalid_or_stale_retrieval")
    source_date_str = value(row, "source_updated")
    if source_date_str:
        source_date = parse_date(source_date_str, allow_time=True)
        if not source_date or not (0 <= (as_of - source_date).days <= MAX_SOURCE_DAYS):
            reasons.add("invalid_or_stale_source_update")

    if source is None or source.get("decision") != "approve":
        reasons.add("source_not_approved")
    else:
        approved = parse_date(value(source, "approved_on"))
        expires = parse_date(value(source, "expires_on"))
        if (not value(source, "reviewer") or not value(source, "reuse_basis") or
                not clean_url(value(source, "rights_evidence_url")).startswith("https://") or
                not approved or not expires or not approved <= as_of <= expires or
                source.get("public_row_reuse_permitted") is not True):
            reasons.add("source_approval_incomplete_or_expired")

    if review is None or review.get("decision") != "approve":
        reasons.add("record_not_approved")
    else:
        reviewed = parse_date(value(review, "reviewed_on"))
        if (not reviewed or not (0 <= (as_of - reviewed).days <= MAX_REVIEW_DAYS) or
                retrieved is not None and reviewed < retrieved):
            reasons.add("record_review_stale_or_invalid")
        if (not value(review, "reviewer") or
                not clean_url(value(review, "intake_evidence_url")).startswith("https://") or
                not value(review, "eligibility_summary") or not value(review, "intake_notes") or
                review.get("public_address_confirmed") is not True or
                review.get("public_contact_confirmed") is not True or
                review.get("current_service_confirmed") is not True or
                review.get("eligibility_confirmed") is not True or
                review.get("contains_sensitive_data") is not False or
                value(review, "intake_mode") not in INTAKE):
            reasons.add("record_review_incomplete_or_unsafe")
    return reasons


def audit(paths, source_permissions, reviews, as_of):
    counts, deny_reasons = Counter(), Counter()
    outcomes = []
    used_reviews, used_sources = set(), set()
    identities = Counter()
    # Pass one detects duplicates before allowing any row. No row details are emitted.
    for path in paths:
        for _, row in read_rows(path):
            identities[source_key(row), value(row, "source_record_id"), value(row, "category")] += 1
    for file_no, path in enumerate(paths, 1):
        for index, row in read_rows(path):
            digest = fingerprint(row)
            key = source_key(row)
            if key in source_permissions:
                used_sources.add(key)
            if digest in reviews:
                used_reviews.add(digest)
            blocked = assess(row, source_permissions.get(key), reviews.get(digest), as_of)
            if identities[key, value(row, "source_record_id"), value(row, "category")] != 1:
                blocked.add("duplicate_staged_snapshot")
            counts["scanned"] += 1
            if blocked:
                counts["blocked"] += 1
                deny_reasons.update(blocked)
            else:
                counts["eligible_for_manual_release"] += 1
                outcomes.append({"input_number": file_no, "staged_data_row": index, "record_fingerprint": digest})
    return {
        "gate_version": VERSION, "as_of_utc": as_of.isoformat(), "wrote_database": False, "published": 0,
        "scanned": counts["scanned"], "blocked": counts["blocked"],
        "eligible_for_manual_release": counts["eligible_for_manual_release"],
        "block_reasons_nonexclusive": dict(sorted(deny_reasons.items())),
        "unused_source_approvals": len(source_permissions.keys() - used_sources),
        "unused_record_reviews": len(reviews.keys() - used_reviews),
        "eligible_identifiers_only": outcomes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make_key = sub.add_parser("fingerprint", help="show an opaque fingerprint for one row of an internal staging CSV")
    make_key.add_argument("staging", type=Path)
    make_key.add_argument("--row", required=True, type=int, help="one-based logical data row, excluding the header")
    report = sub.add_parser("report", help="produce an aggregate, read-only JSON eligibility report")
    report.add_argument("staging", nargs="+", type=Path)
    report.add_argument("--sources", type=Path, help="explicit source reuse reviews; omitted means deny all sources")
    report.add_argument("--reviews", type=Path, help="explicit row audits; omitted means deny all rows")
    report.add_argument("--as-of", help="audit UTC day (YYYY-MM-DD; future dates are rejected)")
    report.add_argument("--fail-on-blocked", action="store_true", help="exit 3 if any record was blocked or input was empty")
    a = parser.parse_args()
    try:
        if a.command == "fingerprint":
            for index, row in read_rows(a.staging):
                if a.row == index:
                    print(fingerprint(row))
                    return 0
            raise ValueError("requested staged data row does not exist")
        today = datetime.now(timezone.utc).date()
        run_date = parse_date(a.as_of) if a.as_of else today
        if not run_date or run_date > today:
            raise ValueError("audit date must be a valid ISO date and not in the future")
        result = audit(a.staging, read_decisions(a.sources, kind="source approvals"),
                       read_decisions(a.reviews, kind="record reviews"), run_date)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 3 if a.fail_on_blocked and (result["blocked"] or result["scanned"] == 0) else 0
    except (OSError, ValueError, csv.Error) as exc:
        # Do not echo input paths, secrets or row addresses from parser exceptions.
        parser.exit(2, f"Release gate rejected input: {exc if type(exc) is ValueError else type(exc).__name__}\n")


if __name__ == "__main__":
    sys.exit(main())

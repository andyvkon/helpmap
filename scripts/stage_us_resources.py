"""Normalize review-only CSV snapshots; never publish or write a database."""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

STATES = frozenset("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split())
TERRITORIES = frozenset("AS GU MP PR VI".split())
CATEGORIES = ("food", "shelter", "medical", "legal", "jobs", "clothing", "wic")
FIELDS = ("title", "category", "address", "city", "state", "zip", "lat", "lng", "phone", "url",
          "source_name", "source_url", "source_record_id", "source_updated", "retrieved", "summary", "working_hours",
          "review_status", "input_file", "input_row")


def value(row, *keys):
    return next((str(row[k]).strip() for k in keys if row.get(k) is not None and str(row[k]).strip()), "")


def web_url(value):
    try:
        parsed = urlparse(value)
        return value if parsed.scheme in ("http", "https") and parsed.hostname else ""
    except ValueError:
        return ""


def normalize(row, filename, line):
    title = value(row, "title", "name")
    category = value(row, "category").lower()
    category = {"clothes": "clothing", "housing": "shelter", "health": "medical", "employment": "jobs"}.get(category, category)
    source_name = value(row, "source_name", "source")
    source_url = web_url(value(row, "source_url", "source_catalog_url", "provenance_url"))
    state = value(row, "state").upper()
    address = value(row, "address", "street_address")
    city = value(row, "city")
    zipcode = value(row, "zip", "zip_code", "zipcode")
    if re.fullmatch(r"\d{5}(-\d{4})?", zipcode):
        zipcode = zipcode[:5]
    if not title or category not in CATEGORIES or not source_name or not source_url:
        return None, "missing_required_identity"
    if state and state not in STATES | TERRITORIES:
        return None, "invalid_jurisdiction"
    record_id = value(row, "source_record_id", "source_id", "id")
    if not record_id:
        key = "\x1f".join([category, title, address, city, state, zipcode, source_url]).casefold()
        record_id = hashlib.sha256(key.encode()).hexdigest()[:24]
    try:
        lat = float(value(row, "lat", "latitude"))
        lng = float(value(row, "lng", "lon", "longitude"))
        if not (math.isfinite(lat) and math.isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180) or (lat, lng) == (0, 0):
            raise ValueError("non-coordinate")
    except ValueError:
        lat = lng = None
    hint = " ".join(value(row, key).lower() for key in ("record_type", "record_status", "status", "review_status", "verification_status", "geocode_status", "location_kind", "location_type"))
    directory = any(flag in hint for flag in ("referral_only", "directory_only", "service_area_only", "service_area_referral", "non_pin"))
    has_address = address and city and state and re.fullmatch(r"\d{5}", zipcode) and not re.match(r"(?i)^P\.?\s*O\.?\s+BOX\b", address)
    stale_or_temporary = "historical" in hint or "legacy" in hint or value(row, "detail_type").lower() in ("temporary", "seasonal")
    status = "referral_only" if directory or not has_address else "address_review" if lat is None or stale_or_temporary else "map_candidate"
    if status != "map_candidate":
        lat = lng = None
    summary = value(row, "summary", "service_note", "notes", "description", "intake_notes")
    detail = value(row, "detail_type", "subtype")
    if not summary and category == "food":
        summary = "Directory listing. Call ahead or check the operator website before visiting."
        if detail.lower() == "food bank":
            summary += " This may be a distribution hub rather than a public pantry."
    if not summary and category == "wic":
        summary = "WIC directory listing. Contact the local agency to confirm eligibility and clinic visits."
    record = dict(
        title=title, category=category, address=address, city=city, state=state, zip=zipcode,
        lat=lat, lng=lng, phone=value(row, "phone", "telephone"), url=web_url(value(row, "url", "website", "referral_url")),
        source_name=source_name, source_url=source_url, source_record_id=record_id,
        source_updated=value(row, "source_updated", "source_date"),
        retrieved=value(row, "retrieved", "source_retrieved_at", "retrieved_at", "last_checked"),
        summary=summary,
        working_hours=value(row, "working_hours", "hours"),
        review_status=status, input_file=filename, input_row=line,
    )
    return record, None


def stage(inputs, out):
    out.mkdir(parents=True, exist_ok=True)
    coverage = defaultdict(Counter)
    skips = Counter()
    files = []
    seen = set()
    count = Counter()
    with (out / "resource_review.csv").open("w", newline="", encoding="utf-8") as table, (
        out / "map_candidates.json"
    ).open("w", encoding="utf-8") as pins:
        writer = csv.DictWriter(table, fieldnames=FIELDS)
        writer.writeheader()
        pins.write("[\n")
        is_first = True
        for src in inputs:
            files.append({"file": src.name, "sha256": hashlib.sha256(src.read_bytes()).hexdigest()})
            with src.open(newline="", encoding="utf-8-sig") as stream:
                for line, raw in enumerate(csv.DictReader(stream), 2):
                    record, error = normalize(raw, src.name, line)
                    if error:
                        skips[f"{src.name}:{error}"] += 1
                        continue
                    key = (record["source_name"].casefold(), record["source_record_id"], record["category"])
                    if key in seen:
                        skips[f"{src.name}:duplicate_id"] += 1
                        continue
                    seen.add(key)
                    writer.writerow(record)
                    status, category = record["review_status"], record["category"]
                    coverage[(category, status)][record["state"] or "UNSPECIFIED"] += 1
                    count[status] += 1
                    if status == "map_candidate":
                        record.pop("review_status")
                        record["status"] = "draft"
                        record["_source_raw"] = raw
                        if not is_first:
                            pins.write(",\n")
                        is_first = False
                        pins.write(json.dumps(record, ensure_ascii=False, allow_nan=False))
        pins.write("\n]\n")
    summary = {
        "input_files": files, "counts": dict(count), "skipped": dict(skips),
        "definitions": {
            "map_candidate": "Has source, postal address and usable coordinates. Draft-only, not individually verified.",
            "address_review": "Has postal address but missing exact coordinates, or the source marks it historical/temporary.",
            "referral_only": "Not suitable as a physical map pin; may represent a directory or service area.",
        },
        "categories": {
            cat: {
                status: {
                    "count": sum(coverage[(cat, status)].values()),
                    "states_inc_dc_covered": len(coverage[(cat, status)].keys() & STATES),
                    "missing_states_inc_dc": sorted(STATES - coverage[(cat, status)].keys()),
                    "by_jurisdiction": dict(sorted(coverage[(cat, status)].items())),
                } for status in ("map_candidate", "address_review", "referral_only")
            } for cat in CATEGORIES
        },
    }
    (out / "coverage.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path, nargs="+")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    result = stage(args.csv, args.output)
    print(json.dumps({"counts": result["counts"], "skipped": result["skipped"]}, indent=2))


if __name__ == "__main__":
    main()

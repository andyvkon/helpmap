"""Build private pantry drafts from public operator facts and conservative Census matches."""
import argparse
from collections import Counter
import csv
from datetime import date
import math
from pathlib import Path

from scripts.release_gate import clean_url
from scripts.stage_us_resources import normalize_public_phone

FIELDS = ("title", "category", "address", "city", "state", "zip", "lat", "lng",
          "phone", "source_name", "source_url", "source_record_id", "organization_name",
          "service_name", "last_checked", "source_status", "summary", "working_hours", "eligibility", "location_kind")
BOUNDS = {"TX": ("48", -107, -93, 25, 37), "CA": ("06", -125, -113, 32, 43),
          "IL": ("17", -92, -87, 36, 43), "NV": ("32", -121, -113, 34, 43)}


def point(row, match, bounds=BOUNDS):
    expected = f"{row['address']}, {row['city']}, {row['state']}, {row['zip']}".upper()
    fips, west, east, south, north = bounds[row["state"]]
    if (len(match) < 10 or match[2:4] != ["Match", "Exact"] or match[4].upper() != expected
            or match[8] != fips or len(row["county"]) != 5 or ''.join(match[8:10]) != row["county"]):
        return "", ""
    try:
        lng, lat = map(float, match[5].split(","))
    except ValueError:
        return "", ""
    if not all(map(math.isfinite, (lng, lat))) or not (west < lng < east and south < lat < north):
        return "", ""
    return str(lat), str(lng)


def build(facts, geocodes, out, checked):
    if date.fromisoformat(checked).isoformat() != checked:
        raise ValueError("use a YYYY-MM-DD observation date")
    matches, seen, counts = {}, set(), Counter()
    with geocodes.open(newline="", encoding="utf-8") as f:
        for r in csv.reader(f):
            if r:
                if r[0] in matches:
                    raise ValueError("duplicate Census ID")
                matches[r[0]] = r
    with facts.open(newline="", encoding="utf-8") as f, out.open("x", newline="", encoding="utf-8") as o:
        writer = csv.DictWriter(o, fieldnames=FIELDS)
        writer.writeheader()
        for row in csv.DictReader(f, delimiter="\t"):
            identifier, mode = row["id"], row["mode"]
            url = clean_url(row["source_url"])
            if (not identifier or identifier in seen or row["state"] not in BOUNDS
                    or mode not in {"point", "referral"} or not url.startswith("https://")
                    or not all(row[k].strip() for k in ("title", "organization", "summary", "eligibility"))):
                raise ValueError("invalid reviewed operator row")
            seen.add(identifier)
            lat, lng = point(row, matches.get(identifier, [])) if mode == "point" else ("", "")
            counts["candidate" if lat else "referral" if mode == "referral" else "address_review"] += 1
            summary = row["summary"] + (" Approximate Census street-range location." if lat else "")
            writer.writerow(dict(title=row["title"], category="food", state=row["state"], city=row["city"],
                                 zip=row["zip"] if mode=="point" else "", address=row["address"] if mode=="point" else "",
                                 lat=lat, lng=lng, phone=normalize_public_phone(row["phone"]),
                                 source_name=row["organization"], source_url=url, source_record_id=identifier,
                                 organization_name=row["organization"], service_name="Food pantry",
                                 last_checked=checked, source_status="provider_page_reviewed_publication_pending",
                                 summary=summary, working_hours=row["hours"], eligibility=row["eligibility"],
                                 location_kind="referral_only" if mode=="referral" else ""))
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("facts", "geocodes", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--checked", required=True)
    a = p.parse_args()
    print(dict(build(a.facts, a.geocodes, a.output, a.checked)))

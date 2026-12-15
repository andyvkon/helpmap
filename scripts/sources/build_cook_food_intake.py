"""Convert hand-reviewed public Cook County pantry facts plus Census responses into private drafts."""
import argparse
import csv
from datetime import date
import math
from pathlib import Path
from urllib.parse import urlsplit

FIELDS = ("title", "category", "address", "city", "state", "zip", "lat", "lng",
          "phone", "source_name", "source_url", "source_record_id", "organization_name",
          "service_name", "last_checked", "source_status", "summary", "working_hours", "eligibility")


def exact_point(row, match):
    expected = f"{row['address']}, {row['city']}, IL, {row['zip']}".upper()
    if (len(match) < 10 or match[2:4] != ["Match", "Exact"]
            or match[4].upper() != expected or match[8:10] != ["17", "031"]):
        return "", ""
    try:
        lng, lat = map(float, match[5].split(","))
    except ValueError:
        return "", ""
    if not all(map(math.isfinite, (lng, lat))) or not (-89 < lng < -87 and 41 < lat < 43):
        return "", ""
    return str(lat), str(lng)


def build(facts, census, output, checked):
    if date.fromisoformat(checked).isoformat() != checked:
        raise ValueError("Use an ISO observation date")
    matches = {}
    with census.open(newline="", encoding="utf-8") as stream:
        for match in csv.reader(stream):
            if match:
                if match[0] in matches:
                    raise ValueError("Duplicate census response ID")
                matches[match[0]] = match
    seen = set()
    with facts.open(newline="", encoding="utf-8") as stream, output.open("x", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS)
        writer.writeheader()
        for row in csv.DictReader(stream, delimiter="\t"):
            key = row["id"]
            url = urlsplit(row["source_url"])
            if (not key or key in seen or url.scheme != "https" or not url.hostname
                    or url.username is not None or not all(row[k].strip() for k in
                    ("organization", "title", "address", "city", "zip", "phone", "summary", "eligibility"))):
                raise ValueError("Invalid reviewed pantry fact")
            seen.add(key)
            lat, lng = exact_point(row, matches.get(key, []))
            summary = row["summary"]
            summary += " Approximate Census street-range location." if lat else " Map point withheld pending address-coordinate verification."
            writer.writerow(dict(title=row["title"], category="food", address=row["address"], city=row["city"],
                                 state="IL", zip=row["zip"], lat=lat, lng=lng, phone=row["phone"],
                                 source_name=row["organization"], source_url=row["source_url"],
                                 source_record_id=key, organization_name=row["organization"],
                                 service_name="Public food pantry", last_checked=checked,
                                 source_status="provider_page_reviewed_publication_pending", summary=summary,
                                 working_hours=row["working_hours"], eligibility=row["eligibility"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("facts", "census", "output"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--checked", required=True)
    args = parser.parse_args()
    build(args.facts, args.census, args.output, args.checked)

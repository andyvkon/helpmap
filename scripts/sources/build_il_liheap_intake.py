"""Build a review-only cohort from manually compared local provider facts and Census matches."""
import argparse
import csv
import math
from pathlib import Path

COUNTY = "https://www.dupagecounty.gov/liheap"
PALATINE = "https://palatinetownship-il.gov/services/general-assistance/"
FIELDS = ("title", "organization_name", "category", "service_name", "address", "city", "state", "zip",
          "phone", "lat", "lng", "source_name", "source_url", "source_record_id", "last_checked",
          "source_status", "application_url", "summary")


def coordinates(reply, postal):
    if len(reply) < 6 or reply[2:4] != ["Match", "Exact"] or not reply[4].endswith(", IL, " + postal):
        return "", ""
    try:
        lng, lat = map(float, reply[5].split(","))
    except ValueError:
        return "", ""
    if not all(map(math.isfinite, (lng, lat))) or not (-89 < lng < -87 and 41 < lat < 43):
        return "", ""
    return str(lat), str(lng)


def build(facts, matches, output, checked):
    with matches.open(newline="", encoding="utf-8") as f:
        replies = {row[0]: row for row in csv.reader(f) if row}
    with facts.open(newline="", encoding="utf-8") as f, output.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS)
        writer.writeheader()
        seen = set()
        for row in csv.DictReader(f, delimiter="\t"):
            key = row["id"]
            if not key or key in seen:
                raise ValueError("Missing or repeated source ID")
            seen.add(key)
            lat, lng = coordinates(replies.get(key, ()), row["zip"])
            is_palatine = key == "palatine"
            source = PALATINE if is_palatine else COUNTY
            address = row["address"] + {"dupage-county": ", Third Floor", "palatine": " Ste 101",
                                        "xilin": " Unit 610"}.get(key, "")
            summary = "Call the provider to confirm the appointment, address, documents and availability before visiting."
            if lat:
                summary += " The map uses an approximate Census street-range location."
            writer.writerow(dict(title=row["name"] + " — LIHEAP", organization_name=row["name"], category="utility",
                                 service_name="Low Income Home Energy Assistance Program (LIHEAP)",
                                 address=address, city=row["city"], state="IL", zip=row["zip"],
                                 phone=row["phone"], lat=lat, lng=lng,
                                 source_name="Palatine Township" if is_palatine else "DuPage County Community Services — LIHEAP",
                                 source_url=source, source_record_id=key, last_checked=checked,
                                 source_status="provider_page_reviewed_publication_pending",
                                 application_url=source, summary=summary))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("facts", "matches", "output"):
        p.add_argument(key, type=Path)
    p.add_argument("--checked", required=True)
    a = p.parse_args()
    build(a.facts, a.matches, a.output, a.checked)

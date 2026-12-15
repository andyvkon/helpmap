"""Build a review-only California LIHEAP cohort. Document drop-offs are not walk-in appointments."""
import argparse
import csv
import math
from pathlib import Path

NOTES = {
    "dropbox": "Document drop box only. The provider does not offer in-person intake appointments. Confirm drop box access before visiting.",
    "pace_dropoff": "Completed application drop-off. In-person assistance is limited to emergency disconnections; call before visiting.",
    "office_dropoff": "Listed place to drop off an application; check current access and hours with the provider.",
    "scheduled": "Occasional staff assistance only. Check the provider schedule and confirm before making a trip.",
    "web_referral": "Open the provider's official information for the correct application route. This is not a map location.",
    "call_first_referral": "Call for required telephone screening before an appointment. No walk-in map location is listed here.",
    "outage_referral": "Provider reports its online application is unavailable. Contact it for the current status; do not assume new intake is available.",
}
FIELDNAMES = ("title", "category", "address", "city", "state", "zip", "lat", "lng", "phone",
              "source_name", "source_url", "source_record_id", "organization_name", "service_name",
              "application_url", "last_checked", "source_status", "summary", "location_kind")


def location(row, reply):
    mode = row["mode"]
    if mode == "paused":
        return None
    if mode not in NOTES:
        raise ValueError("Unexpected intake designation")
    if mode.endswith("_referral"):
        return "", "", "", "referral_only"
    address = " ".join(filter(None, (row["address"], row["unit"])))
    if not address:
        raise ValueError("No physical contact supplied")
    if len(reply) < 6 or reply[2:4] != ["Match", "Exact"] or not reply[4].endswith(", CA, " + row["zip"]):
        return address, "", "", ""
    try:
        lng, lat = map(float, reply[5].split(","))
    except ValueError:
        return address, "", "", ""
    if not all(map(math.isfinite, (lng, lat))) or not (-125 < lng < -113 and 32 < lat < 43):
        return address, "", "", ""
    return address, str(lat), str(lng), ""


def build(facts, match_file, output, checked):
    with match_file.open(newline="", encoding="utf-8") as stream:
        matches = {r[0]: r for r in csv.reader(stream) if r}
    with facts.open(newline="", encoding="utf-8") as stream, output.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDNAMES)
        writer.writeheader()
        seen = set()
        for row in csv.DictReader(stream, delimiter="\t"):
            key = row["id"]
            if not key or key in seen:
                raise ValueError("Empty or duplicate reviewed contact ID")
            seen.add(key)
            loc = location(row, matches.get(key, ()))
            if loc is None:
                continue
            address, lat, lng, kind = loc
            source = row["source_url"]
            summary = NOTES[row["mode"]]
            if lat:
                summary += " Approximate Census street-range location."
            writer.writerow(dict(title=row["title"], category="utility", address=address, city=row["city"],
                                 state="CA", zip=row["zip"], lat=lat, lng=lng, phone=row["phone"],
                                 source_name=row["organization"], source_url=source, source_record_id=key,
                                 organization_name=row["organization"], service_name="Low Income Home Energy Assistance Program (LIHEAP)",
                                 application_url=source, last_checked=checked,
                                 source_status="provider_page_reviewed_publication_pending",
                                 summary=summary, location_kind=kind))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("facts", "matches", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--checked", required=True)
    a = p.parse_args()
    build(a.facts, a.matches, a.output, a.checked)

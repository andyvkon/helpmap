"""Build a review-only Texas utility cohort; a paused program is never emitted."""
import argparse
import csv
import math
from pathlib import Path

NOTES = {
    "limited": "Call this Travis County contact before visiting. The county reports limited funding.",
    "appointment": "Dallas County lists CEAP intake by appointment only. Call to confirm availability; no walk-ins.",
    "official_referral": "Use the official program link to find the current application route. This is not a map location.",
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
    if mode == "official_referral":
        return "", "", "", "referral_only"
    address = " ".join(filter(None, (row["address"], row["unit"])))
    if not address:
        raise ValueError("No physical contact supplied")
    if len(reply) < 6 or reply[2:4] != ["Match", "Exact"] or not reply[4].endswith(", TX, " + row["zip"]):
        return address, "", "", ""
    try:
        lng, lat = map(float, reply[5].split(","))
    except ValueError:
        return address, "", "", ""
    if not all(map(math.isfinite, (lng, lat))) or not (-107 < lng < -93 and 25 < lat < 37):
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
            apply_url = ("https://www.traviscountytx.gov/health-human-services/apply-for-assistance/utility-assistance"
                         if row["mode"] == "limited" else source)
            summary = NOTES[row["mode"]]
            if lat:
                summary += " Approximate Census street-range location."
            writer.writerow(dict(title=row["title"], category="utility", address=address, city=row["city"],
                                 state="TX", zip=row["zip"], lat=lat, lng=lng, phone=row["phone"],
                                 source_name=row["organization"], source_url=source, source_record_id=key,
                                 organization_name=row["organization"], service_name=row["program"],
                                 application_url=apply_url, last_checked=checked,
                                 source_status="provider_page_reviewed_publication_pending",
                                 summary=summary, location_kind=kind))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("facts", "matches", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--checked", required=True)
    a = p.parse_args()
    build(a.facts, a.matches, a.output, a.checked)

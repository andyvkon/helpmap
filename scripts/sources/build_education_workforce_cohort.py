"""Stage individually sourced public program intake locations for review."""
import argparse
from collections import Counter
import csv
from datetime import date
import io
from pathlib import Path

from scripts.release_gate import clean_url
from scripts.sources.build_pantry_cohort import point
from scripts.stage_us_resources import normalize_public_phone

OPTIONS = {"disability": (
    "Vocational rehabilitation application assistance",
    "Eligibility and any accommodations are determined by VR Nevada. An application does not guarantee enrollment, benefits, or employment.",
    "https://vrnevada.nv.gov/applications/",
), "education": (
    "Adult education intake",
    "CCC lists tuition-free adult education classes for eligible learners. Check placement, documentation and term dates; examination fees may apply.",
    "https://www.ccc.edu/site/enrollmentinfo/",
), "jobs": (
    "Public career center",
    "Contact the center for service-specific eligibility and appointment instructions; funding and placement are not guaranteed.",
    "",
), "wic": (
    "WIC enrollment clinic",
    "Call the operator to confirm appointment availability and application requirements. This site is a WIC clinic, not a food retailer.",
    "",
)}
TX_VR = (
    "Vocational rehabilitation application assistance",
    "The Texas program determines eligibility. A request for services is not approval for enrollment, benefits, or employment.",
    "https://www.workforcesolutionsalamo.org/disabilities/vocational-rehabilitation-services-2/",
)
FIELDS = ("title", "category", "address", "city", "state", "zip", "lat", "lng", "phone",
          "source_name", "source_url", "source_record_id", "organization_name", "service_name",
          "application_url", "last_checked", "source_status", "summary", "eligibility")


def build(facts, matches, output, assignments, checked):
    date.fromisoformat(checked)
    lookup = {}
    for row in csv.reader(io.StringIO(matches.read_text(encoding="utf-8"))):
        if row:
            if row[0] in lookup:
                raise ValueError("duplicate geocoder ID")
            lookup[row[0]] = row
    seen, stats = set(), Counter()
    with facts.open(newline="",encoding="utf-8") as f, output.open("x",newline="",encoding="utf-8") as o, assignments.open("x",newline="",encoding="utf-8") as a:
        c, w = csv.writer(a), csv.DictWriter(o, fieldnames=FIELDS)
        c.writerow(("source_name","source_record_id","category","county_geoid"))
        w.writeheader()
        for row in csv.DictReader(f,delimiter="\t"):
            key, category, state = row["id"], row["category"], row["state"]
            url, phone = clean_url(row["source_url"]), normalize_public_phone(row["phone"])
            if (not key or key in seen or (category,state) not in {("education","IL"),("jobs","TX"),("wic","TX"),("disability","NV"),("disability","TX")}
                    or not url.startswith("https://") or not phone):
                raise ValueError("invalid independently reviewed intake facts")
            seen.add(key)
            title, eligibility, enrollment = TX_VR if (category, state) == ("disability", "TX") else OPTIONS[category]
            lat, lng = point(row, lookup.get(key, []))
            summary = row["summary"]
            if lat:
                c.writerow((row["organization"],key,category,row["county"]))
                summary += " Approximate Census street-range location."
            else:
                summary += " Coordinate match unresolved; no map pin."
            stats[category + ("_points" if lat else "_address_review")] += 1
            w.writerow({k: row[k] for k in ("title","category","address","city","state","zip")} |
                       dict(lat=lat,lng=lng,phone=phone,source_name=row["organization"],source_url=url,
                            source_record_id=key,organization_name=row["organization"],service_name=title,
                            application_url=enrollment,last_checked=checked,source_status="provider_page_reviewed_publication_pending",
                            summary=summary,eligibility=eligibility))
    return dict(stats)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("facts","matches","output","assignments"):
        p.add_argument(key,type=Path)
    p.add_argument("--checked",required=True)
    a=p.parse_args()
    print(build(a.facts,a.matches,a.output,a.assignments,a.checked))

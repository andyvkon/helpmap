"""Build private review rows for individually checked public services."""
import argparse
import csv
from datetime import date
from pathlib import Path
import re

from scripts.sources.build_education_workforce_cohort import FIELDS
from scripts.sources.build_pantry_cohort import point, BOUNDS
from scripts.release_gate import clean_url
from scripts.stage_us_resources import normalize_public_phone

LOCAL_BOUNDS = BOUNDS | {"DE": ("10", -76, -74, 38, 40), "WY": ("56", -112, -103, 41, 46),
    "ND": ("38", -105, -96, 45, 50), "VT": ("50", -74, -71, 42, 46),
    "HI": ("15", -161, -154, 18, 23)}
SERVICES = {"food": "Food pantry", "rental-assistance": "Rent assistance intake",
            "dental": "Low-cost dental intake", "education": "Adult education intake", "jobs": "Public workforce center", "refugee": "Refugee support office",
            "transportation": "Transit fare assistance registration", "financial": "Financial assistance intake",
            "emergency-shelter": "Public emergency shelter intake"}


def build(facts, census, output, counties, checked):
    date.fromisoformat(checked)
    with census.open(newline="", encoding="utf-8") as f:
        index = {}
        for r in csv.reader(f):
            if not r:
                continue
            if r[0] in index:
                raise ValueError("duplicate Census identifier")
            index[r[0]] = r
    seen = set()
    with facts.open(newline="", encoding="utf-8") as f, output.open("x", newline="", encoding="utf-8") as o, counties.open("x", newline="", encoding="utf-8") as c:
        out = csv.DictWriter(o, fieldnames=(*FIELDS, "working_hours", "detail_type", "location_kind"))
        out.writeheader()
        cw = csv.writer(c)
        cw.writerow(("source_name","source_record_id","category","county_geoid"))
        for r in csv.DictReader(f, delimiter="\t"):
            geo_id, cat = r["id"], r["category"]
            identity = (geo_id, cat)
            location_kind = r.get("location_kind") or ""
            detail_type = r.get("detail_type") or ""
            if cat == "emergency-shelter" and location_kind != "public_shelter_intake":
                raise ValueError("only explicit public emergency shelter intake is permitted")
            source = clean_url(r["source_url"])
            sms = re.fullmatch(r"sms:(\d{10})", r["phone"])
            phone = "" if sms else normalize_public_phone(r["phone"])
            if (identity in seen or cat not in SERVICES or r["state"] not in LOCAL_BOUNDS
                    or not (phone or sms) or not source.startswith("https://")):
                raise ValueError("invalid or duplicate operator fact")
            seen.add(identity)
            service_id = geo_id + ":" + cat
            lat, lng = point(r, index.get(geo_id, []), LOCAL_BOUNDS)
            if detail_type in ("temporary", "seasonal"):
                lat = lng = ""
            if lat:
                cw.writerow((r["organization"], service_id, cat, r["county"]))
            out.writerow({k:r[k] for k in ("title","category","address","city","state","zip","eligibility","working_hours")} |
                         dict(source_record_id=service_id, source_name=r["organization"], source_url=source,
                              organization_name=r["organization"], phone=phone, service_name="Public community meal" if cat == "food" and location_kind == "public_community_meal" else SERVICES[cat],
                              last_checked=checked, source_status="operator_reviewed_release_pending",
                              summary=r["summary"]+(" SMS only; do not dial." if sms else "")+(" Approximate Census street-range point." if lat else
                              " Time-limited service; no pin." if detail_type in ("temporary", "seasonal") else " Address discrepancy; no pin."),
                              detail_type=detail_type, location_kind=location_kind,
                              lat=lat, lng=lng, application_url=r["application_url"]))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("facts","census","output","counties"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--checked",required=True)
    args=parser.parse_args()
    build(args.facts,args.census,args.output,args.counties,args.checked)

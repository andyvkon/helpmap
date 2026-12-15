"""Stage CA DHCS certified nonresidential program locations, never publish."""
import argparse
from collections import Counter
import csv
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re

from shapely.strtree import STRtree
from scripts.county_coverage import join_point, load_boundaries, write_assignments
from scripts.release_gate import MAILING, PRIVATE
from scripts.stage_us_resources import normalize_public_phone

SOURCE = "California Department of Health Care Services"
URL = "https://publish.data.ca.gov/dataset/sud-recovery-treatment-facilities"
CATEGORY = "substance-use"
FIELDS = ("title", "category", "state", "city", "zip", "address", "lat", "lng", "phone",
          "source_name", "source_url", "source_record_id", "organization_name", "service_name",
          "source_updated", "retrieved", "summary", "source_status")
RESTRICTED = re.compile(r"\b(?:residential|residence|group\s+home|jail|correctional|prison|detention|juvenile\s+hall|"
                        r"student[- ]only|school[- ]based|sober\s+living|shelter|DUI[- ]only)\b", re.I)


def text(row, field):
    return " ".join(str(row.get(field) or "").split())


def normalized(value):
    return " ".join(re.findall(r"[A-Z0-9]+", value.upper()))


def parse(feature, as_of):
    a = feature.get("attributes") or {}
    if text(a, "Type_of_Application") != "Certified" or text(a, "Program_Code") != "NON":
        return None, "not_certified_nonresidential"
    try:
        expiry = datetime.strptime(text(a, "Expiration_Date"), "%m/%d/%Y").date()
    except ValueError:
        return None, "invalid_certification_date"
    if expiry <= as_of:
        return None, "expired_or_same_day_certification"
    number, title = text(a, "Application_Number"), text(a, "Facility_Name")
    street, suite = text(a, "Facility_Address1"), text(a, "Facility_Address2")
    city, state, postal = (text(a, f) for f in ("Facility_City", "Facility_State", "Facility_Zip"))
    county = text(a, "CountyName")
    public_phone = normalize_public_phone(text(a, "Facility_Phone"))
    if not all((number, title, street, city, county, public_phone)) or state != "CA" or not re.fullmatch(r"\d{5}(?:-\d{4})?", postal):
        return None, "incomplete_location_or_contact"
    identification = f"{title} {street} {suite}"
    if PRIVATE.search(identification) or RESTRICTED.search(identification) or MAILING.search(street) or not re.match(r"^\d", street):
        return None, "restricted_or_nonstreet_location"
    geom = feature.get("geometry") or {}
    lat, lng = geom.get("y"), geom.get("x")
    address = " ".join(filter(None, (street, suite)))
    key = (normalized(street), normalized(city), postal[:5])
    stable = sha256("|".join((number,*key)).encode()).hexdigest()[:16]
    data = dict(title=title, category=CATEGORY, state=state, city=city, zip=postal[:5], address=address,
                lat=lat, lng=lng, phone=public_phone, source_name=SOURCE, source_url=URL,
                source_record_id=f"ca-dhcs-{number}-{stable}", organization_name="",
                service_name="Nonresidential substance use treatment",
                summary="Listed as a certified nonresidential program by California DHCS. Contact the provider to confirm intake, eligibility, cost and availability. Not emergency care.",
                source_status="official_directory_provider_confirmation_pending")
    return (key, county, expiry, data), None


def build(source, limit, boundary, out, assignments, as_of, snapshot_updated):
    if snapshot_updated > as_of:
        raise ValueError("source date cannot be in the future")
    raw = json.loads(source.read_text())
    if raw.get("error") or raw.get("exceededTransferLimit") or raw.get("spatialReference", {}).get("wkid") != 4326:
        raise ValueError("state response was incomplete, erroneous or not WGS84")
    features = raw["features"]
    if len(features) != limit:
        raise ValueError("downloaded count differs from the official filtered count")
    all_counties, _ = load_boundaries(boundary)
    counties = [entry for entry in all_counties if entry[2] == "CA"]
    geoms = [geom for _,_,_,geom in counties]
    tree = STRtree(geoms)
    names = {geoid: name for geoid,name,_,_ in counties}
    rows, counts = {}, Counter()
    for feature in features:
        parsed, reason = parse(feature, as_of)
        if reason:
            counts[reason] += 1
            continue
        key, declared_county, expiry, row = parsed
        geoid, _ = join_point(tree, geoms, counties, "CA", row["lat"], row["lng"])
        county_norm = lambda n: normalized(n).removesuffix(" COUNTY")
        if not geoid or county_norm(declared_county) != county_norm(names[geoid]):
            counts["county_or_coordinates_unresolved"] += 1
            continue
        row["source_updated"] = snapshot_updated.isoformat()
        row["retrieved"] = as_of.isoformat()
        rank = (expiry, row["source_record_id"])
        if key in rows:
            counts["duplicate_street_location"] += 1
        if key not in rows or rank > rows[key][0]:
            rows[key] = (rank, geoid, row)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(entry[2] for _,entry in sorted(rows.items()))
    write_assignments(assignments, {(SOURCE,row["source_record_id"],CATEGORY): geoid for _,geoid,row in rows.values()})
    counts["map_candidates"] = len(rows)
    counts["covered_counties"] = len({geoid for _,geoid,_ in rows.values()})
    return dict(counts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "boundary", "out", "assignments"):
        p.add_argument(key, type=Path)
    p.add_argument("--expected", type=int, required=True)
    p.add_argument("--checked", type=date.fromisoformat, required=True)
    p.add_argument("--source-updated", type=date.fromisoformat, required=True)
    a = p.parse_args()
    print(json.dumps(build(a.source, a.expected, a.boundary, a.out, a.assignments, a.checked, a.source_updated), indent=2))

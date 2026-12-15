"""Join reusable federal field-office facts to independently checked street coordinates."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re

from scripts.county_coverage import load_boundaries, join_point, STRtree, STATE_FIPS
from scripts.sources.build_ca_dor_cohort import key
from scripts.sources.build_education_workforce_cohort import FIELDS
from scripts.stage_us_resources import normalize_public_phone

NAME = "Social Security Administration"
SOURCE = "https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html"
LOCATOR = "https://www.ssa.gov/locator"
DATE = "2026-03-09"


def address_key(s):
    return key(s.replace(",", " "))


def safe_match(row, m):
    expected = f'{row["address"]}, {row["city"]}, {row["state"]}, {row["zip"]}'
    return len(m) >= 10 and m[2:4] == ["Match", "Exact"] and m[8] in STATE_FIPS and STATE_FIPS[m[8]] == row["state"] and address_key(m[4]) == address_key(expected)


def checked_county(geoid, match):
    legacy = "".join(match[8:10])
    if geoid and geoid == legacy:
        return True
    # Census changed CT from historical counties to regional equivalents.
    # The locator may return the old vintage. Preserve the independent
    # modern polygon assignment, not a guessed one-to-one crosswalk.
    return bool(geoid and re.fullmatch(r"091[1-9]0", geoid)
                and re.fullmatch(r"090(?:0[13579]|1[135])", legacy))


def build(source, census, boundaries, output, counties):
    records, total = {}, Counter()
    with census.open(newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row:
                continue
            if row[0] in records:
                raise ValueError("duplicate Census match")
            records[row[0]] = row
    polys, _ = load_boundaries(boundaries)
    shapes = [r[3] for r in polys]
    tree = STRtree(shapes)
    seen, places = set(), set()
    with source.open(newline="", encoding="utf-8") as f, output.open("x", newline="", encoding="utf-8") as s, counties.open("x", newline="", encoding="utf-8") as t:
        out = csv.DictWriter(s, fieldnames=(*FIELDS, "source_updated"))
        out.writeheader()
        cw = csv.writer(t)
        cw.writerow(("source_name","source_record_id","category","county_geoid"))
        for r in csv.DictReader(f):
            ident = r["id"]
            if not re.fullmatch(r"[A-Z0-9]{2,8}",ident) or not re.fullmatch(r"\d{5}",r["zip"]) or ident in seen:
                raise ValueError(f"invalid or duplicated office code: {ident}")
            seen.add(ident)
            if r["state"] not in STATE_FIPS.values():
                total["not_in_50_states_dc"] += 1
                continue
            place = (address_key(r["address"]), address_key(r["city"]), r["state"], r["zip"])
            if place in places:
                total["shared_address"] += 1
                continue
            places.add(place)
            match = records.get(ident, [])
            lat = lng = ""
            if safe_match(r, match):
                try:
                    x,y=map(float,match[5].split(","))
                except ValueError:
                    pass
                else:
                    geoid, reason = join_point(tree, shapes, polys, r["state"], y, x)
                    if checked_county(geoid, match):
                        cw.writerow((NAME,ident,"benefits",geoid))
                        lat, lng = y,x
                    else:
                        total["county_unresolved"] += 1
            state_label = "map_candidate" if lat != "" else "address_review"
            total[state_label] += 1
            out.writerow(dict(
                title=f'Social Security field office – {r["name"].title()}', category="benefits", state=r["state"],
                city=r["city"], address=r["address"], zip=r["zip"], lat=lat, lng=lng,
                phone=normalize_public_phone(r["phone"]), organization_name=NAME, source_name=NAME,
                source_url=SOURCE, source_record_id=ident, source_updated=DATE,
                source_status="agency_directory_release_pending", last_checked="2026-12-15",
                service_name="Social Security and SSI field office", application_url=LOCATOR,
                eligibility="SSA assesses eligibility. Check the official locator and call first for appointment and closure information.",
                summary=("Public Social Security benefits office; agency source snapshot dated March 2026. Approximate street-range point."
                         if lat != "" else "Agency field office; exact street or county match unresolved. No map point.")))
    return dict(total)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "census", "boundaries", "output", "counties"):
        p.add_argument(name,type=Path)
    a = p.parse_args()
    print(json.dumps(build(a.source,a.census,a.boundaries,a.output,a.counties),indent=2))

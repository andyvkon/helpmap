"""Build narrow, dated Staging-only factual feeds from the owner's Dec 16 master.

Usage: python scripts/sources/build_master_priority_feeds.py MASTER.csv COUNTY.zip OUTPUT
No network or database writes; the pinned Staging importer performs live dedup.
"""
import csv
import gzip
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from scripts.county_coverage import load_boundaries, join_point, STRtree

FIELDS = ("source_record_id", "category", "title", "state", "city", "address", "zip",
          "lat", "lng", "phone", "source_name", "source_url", "location_kind", "preview_review", "last_checked")
# Exact source, category, URL, service scope, documented source-check date.
COHORTS = (
    ("ssa_field_offices", "benefits", "Social Security Administration",
     "https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html",
     "Social Security and SSI field office", "public_social_security_field_office", "2026-12-15"),
    ("ny_wic_permanent", "wic", "New York State Department of Health",
     "https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx",
     "Permanent", "public_permanent_wic_clinic", "2026-12-20"),
    ("ca_vocational_rehab", "disability", "California Department of Rehabilitation",
     "https://www.dor.ca.gov/Home/ContactUs", "Vocational rehabilitation application assistance",
     "public_vocational_rehabilitation_office", "2026-12-15"),
    ("wy_workforce", "jobs", "Wyoming Department of Workforce Services",
     "https://dws.wyo.gov/dws-division/workforce-centers-and-program-operations/contact/",
     None, "public_workforce_center", "2026-12-15"),
    ("vt_workforce", "jobs", "Vermont Department of Labor",
     "https://labor.vermont.gov/workforce-development/job-centers",
     None, "public_workforce_center", "2026-12-15"),
    ("tx_gulf_workforce", "jobs", "Workforce Solutions Gulf Coast",
     "https://www.wrksolutions.com/find-a-career-office",
     None, "public_workforce_center", "2026-12-16"),
    ("nv_workforce", "jobs", "Nevadaworks", "https://nevadaworks.com/career-seekers/",
     None, "public_workforce_center", "2026-12-16"),
    ("nd_liheap", "utility", "North Dakota Health and Human Services",
     "https://www.hhs.nd.gov/applyforhelp/liheap", None,
     "public_energy_assistance_intake", "2026-12-16"),
)
def norm(value):
    return re.sub(r"[^a-z0-9]+", "", value.casefold())
def main(master, boundaries, output):
    master, boundaries, output = map(Path, (master, boundaries, output))
    output.mkdir(parents=True, exist_ok=True)
    with master.open(encoding="utf-8-sig", newline="") as f:
        src = list(csv.DictReader(f))
    counties, _ = load_boundaries(boundaries)
    polygons = [r[3] for r in counties]
    tree = STRtree(polygons)
    manifest = {"master_sha256": sha256(master.read_bytes()).hexdigest(),
                "master_rows": len(src), "boundary_sha256": sha256(boundaries.read_bytes()).hexdigest(), "feeds": []}
    for label, cat, name, url, service, kind, checked in COHORTS:
        counts, result, seen, places, states = Counter(), [], set(), set(), Counter()
        for r in src:
            if (r["category"], r["source_name"], r["source_url"]) != (cat, name, url):
                continue
            counts["source_candidates"] += 1
            if service and r["service_name"] != service:
                counts["wrong_service_scope"] += 1
                continue
            if cat in {"jobs", "utility"} and not ("reviewed" in r["source_status"] and r["last_checked"][:10] == checked):
                counts["missing_prior_operator_review"] += 1
                continue
            if cat == "wic" and r["source_updated"] != "2026-04-30":
                counts["wrong_snapshot"] += 1
                continue
            if cat == "benefits" and r["source_updated"] != "2026-03-09":
                counts["wrong_snapshot"] += 1
                continue
            if not all(r[k].strip() for k in ("source_record_id", "title", "state", "city", "address", "zip", "lat", "lng")):
                counts["missing_location_or_facts"] += 1
                continue
            if not re.fullmatch(r"\d{5}(?:-\d{4})?", r["zip"]):
                counts["invalid_zip"] += 1
                continue
            if re.search(r"\b(?:P\.?\s*O\.?\s+BOX|POST OFFICE BOX)\b", r["address"], re.I):
                counts["mailing_address"] += 1
                continue
            geoid, reason = join_point(tree, polygons, counties, r["state"], r["lat"], r["lng"])
            if not geoid:
                counts[reason] += 1
                continue
            if r["county_geoid"] and r["county_geoid"] != geoid:
                counts["county_mismatch"] += 1
                continue
            # This is a cautious exact within-feed screen, not the live DB dedup.
            rid = r["source_record_id"].strip()
            place = (r["state"], norm(r["city"]), norm(r["address"]), r["zip"][:5])
            if rid.casefold() in seen or place in places:
                counts["repeated_source_or_location"] += 1
                continue
            seen.add(rid.casefold())
            places.add(place)
            item = {k: r[k].strip() for k in FIELDS if k in r}
            # Keep the precise program meaning obvious in the title.
            if cat == "wic" and "wic" not in item["title"].casefold():
                item["title"] += " — WIC"
            item.update(phone="", location_kind=kind, preview_review="REVIEW_ONLY_RELEASE_PENDING", last_checked=checked)
            result.append(item)
            states[r["state"]] += 1
        if not result:
            raise RuntimeError(f"No eligible rows in {label}")
        result.sort(key=lambda r: (r["state"], r["city"], r["source_record_id"]))
        path = output / f"master_20261220_{label}.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(result)
        raw = path.read_bytes()
        if len(result) >= 100:
            compressed = path.with_suffix(path.suffix + ".gz")
            compressed.write_bytes(gzip.compress(raw, mtime=0))
            path.unlink()
            path = compressed
        manifest["feeds"].append(dict(file=path.name, sha256=sha256(raw).hexdigest(), rows=len(result),
                                     source_name=name, source_url=url, category=cat, kind=kind, checked=checked,
                                     screening=dict(counts), states=dict(sorted(states.items()))))
    (output / "master_20261220_priority_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps([{"file": f["file"], "rows": f["rows"], "screening": f["screening"], "states": len(f["states"])} for f in manifest["feeds"]], indent=2))
if __name__ == "__main__":
    main(*sys.argv[1:])

"""Conservative school-site projection of the official OHS national CSV.

This is not a full Head Start inventory. It excludes non-school-labeled locations
because the source does not expose a reliable center/home-based modality flag.
"""
import csv
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

from scripts.county_coverage import load_boundaries, join_point, STRtree

SOURCE = "https://headstart.gov/about-us/article/head-start-service-location-datasets"
NAME = "HHS Office of Head Start — Service Location Dataset"
CHECKED = "2026-12-20"
FIELDS = ("source_record_id", "category", "title", "state", "city", "address", "zip", "lat", "lng", "phone",
          "source_name", "source_url", "location_kind", "preview_review", "last_checked")
SCHOOL = re.compile(r"\b(?:elementary(?:\s+school)?|public\s+school|school\s+district|middle\s+school|high\s+school|primary\s+school|community\s+college|technical\s+college|school\s+campus|university\s+campus)\b", re.I)
PRIVATE = re.compile(r"\b(?:home|family\s+child\s+care|fcc|home[- ]?based|residence|residential|private\s+home|mobile|virtual|apartment|apt|private\s+school)\b", re.I)
def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.casefold())
def county_key(s):
    return norm(re.sub(r"\b(?:county|parish|borough|census area|municipality|city and borough)\b", "", s, flags=re.I))
def build(source, boundaries, output):
    source,boundaries,output = map(Path,(source,boundaries,output))
    output.mkdir(parents=True, exist_ok=True)
    counties, _ = load_boundaries(boundaries)
    shapes = [r[3] for r in counties]
    tree = STRtree(shapes)
    county_names = {r[0]:r[1] for r in counties}
    counts,stat = Counter(),Counter()
    by_site=defaultdict(list)
    with source.open(encoding="utf-8-sig",newline="") as stream:
        for r in csv.DictReader(stream):
            counts["source_rows"]+=1
            if r["status"] != "Open":
                counts["not_open"]+=1
                continue
            title,addr,secondary=r["service_location_name"].strip(),r["address_line_one"].strip(),r["address_line_two"].strip()
            if not SCHOOL.search(title) or PRIVATE.search(" ".join([title,addr,secondary])):
                counts["not_explicit_school_or_private_indicator"]+=1
                continue
            if not (re.match(r"^\d+\s+\S", addr) and re.fullmatch(r"\d{5}",r["zip"]) and r["city"].strip()
                    and r["grant_Number"].strip() and r["program_type"] in {"1","2","3","4","5","6"}):
                counts["invalid_or_incomplete_public_street"]+=1
                continue
            if re.search(r"\b(?:P\.?\s*O\.?\s+BOX|POST OFFICE BOX)\b",addr,re.I):
                counts["mailing_address"]+=1
                continue
            geoid,reason=join_point(tree,shapes,counties,r["state"],r["latitude"],r["longitude"])
            if not geoid:
                counts[reason]+=1
                continue
            if not r["county"].strip() or county_key(r["county"])!=county_key(county_names[geoid]):
                counts["county_name_missing_or_mismatch"]+=1
                continue
            key=(r["state"],norm(r["city"]),norm(addr),r["zip"])
            by_site[key].append(r)
    out=[]
    for key, rows in sorted(by_site.items()):
        pts={(round(float(r["latitude"]),4),round(float(r["longitude"]),4)) for r in rows}
        if len(pts)>1:
            # Do not choose arbitrarily between differing same-address coordinates.
            counts["same_address_coordinate_conflict"]+=len(rows)
            continue
        row=sorted(rows,key=lambda r:(r["service_location_name"].casefold(),r["grant_Number"]))[0]
        program_types={r["program_type"] for r in rows}
        label=[]
        if program_types & {"1","5"}:label.append("Head Start")
        if program_types & {"2","6"}:label.append("Early Head Start")
        if program_types & {"3","4"}:label.append("Migrant and Seasonal Head Start")
        title=" / ".join(label)+" — "+row["service_location_name"].strip()
        rid="ohs-school-"+sha256(json.dumps(key,separators=(",",":")).encode()).hexdigest()[:24]
        out.append(dict(source_record_id=rid, category="childcare", title=title,state=row["state"],city=row["city"].strip(),
                        address=row["address_line_one"].strip(),zip=row["zip"],lat=row["latitude"],lng=row["longitude"],phone="",
                        source_name=NAME,source_url=SOURCE,location_kind="public_school_head_start_service_location",
                        preview_review="REVIEW_ONLY_RELEASE_PENDING",last_checked=CHECKED))
        stat[row["state"]]+=1
        counts["co_located_service_rows_collapsed"]+=len(rows)-1
    if not out:raise RuntimeError("No acceptable school sites")
    manifest={"source_url":SOURCE,"source_sha256":sha256(source.read_bytes()).hexdigest(),
              "boundary_sha256":sha256(boundaries.read_bytes()).hexdigest(),"source_rows":counts["source_rows"],
              "screening":dict(counts),"state_totals":dict(sorted(stat.items())),"feeds":[]}
    # The importer has a bounded 2,000 rows per transaction. This is a chunk size, not a cap.
    for start in range(0,len(out),2000):
        chunk=out[start:start+2000]
        buf=io.StringIO(newline="")
        wr=csv.DictWriter(buf,fieldnames=FIELDS,lineterminator="\n")
        wr.writeheader();wr.writerows(chunk)
        raw=buf.getvalue().encode("utf-8")
        path=output/f"ohs_20261220_school_sites_{start//2000+1:02}.csv.gz"
        path.write_bytes(gzip.compress(raw,mtime=0))
        manifest["feeds"].append(dict(file=path.name,sha256=sha256(raw).hexdigest(),rows=len(chunk),source_name=NAME,source_url=SOURCE,
                                     category="childcare",kind="public_school_head_start_service_location",checked=CHECKED))
    (output/"ohs_20261220_school_sites_manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"screening":dict(counts),"eligible_unique_school_sites":len(out),"jurisdictions":len(stat)},indent=2))
if __name__=="__main__":
    build(*sys.argv[1:])

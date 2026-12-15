"""Stage the CMS iQIES Certified Community Mental Health Centers subset with exact Census address matches."""
from collections import Counter
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

DATA = ("https://data.cms.gov/sites/default/files/2026-10/d7e32873-6bf0-4719-9048-376972900d5c/"
        "POS_iQIES.DATA.Q3_2026.csv")
SOURCE = ("https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/"
          "provider-of-services-file-internet-quality-improvement-and-evaluation-system")
CENSUS = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
STATES = set("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY AS GU MP PR VI".split())
FIELDS = ("title category subtype description address city state zip lat lng phone url source_name "
          "source_url source_record_id source_updated retrieved verification_status coordinate_source coordinate_precision").split()


def certified_cmhc(row):
    if row["prvdr_type_id"] != "14":
        return False
    ccn = row["prvdr_num"].strip()
    number = int(ccn[2:]) if re.fullmatch(r"\d{6}", ccn) else 0
    return ((4600 <= number <= 4799 or 4900 <= number <= 4999)
            and row["fed_crtfctn_stus_name"].strip() == "Certified"
            and row["trmntn_exprtn_dt"].strip() == "Not Available")


def official_site(row):
    state = row["state_cd"].strip()
    rawzip = row["zip_cd"].strip()
    street = row["st_adr"].strip()
    city = row["city_name"].strip()
    phone = re.sub(r"\D", "", row["phne_num"])
    if (state not in STATES or not re.fullmatch(r"\d{5}(?:-?\d{4})?", rawzip)
            or not city or len(phone) != 10 or not re.match(r"^\d+\s", street)
            or not row["fac_name"].strip()):
        return None
    # Preserve unit in original address; map only the full street address without unit.
    geocode_street = re.sub(r"(?:,?\s+(?:SUITE|STE\.?|UNIT|APT\.?|#)\s*\S+.*)$", "", street, flags=re.I)
    return state, rawzip[:5], street, city, phone, geocode_street


def exact_result(result, state, zip_code):
    if len(result) < 8 or result[2:4] != ["Match", "Exact"]:
        return None
    matched = re.search(r",\s*([A-Z]{2}),\s*(\d{5})(?:-\d{4})?$", result[4])
    if not matched or matched.groups() != (state, zip_code):
        return None
    try:
        lng, lat = map(float, result[5].split(","))
    except ValueError:
        return None
    if (not math.isfinite(lng) or not math.isfinite(lat) or not (15 <= lat <= 72)
            or not (-180 <= lng <= -60)):
        return None
    return round(lat, 6), round(lng, 6)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--outdir", type=Path, default=Path("."))
    p.add_argument("--source-csv", type=Path, help="local copy of the Q3 2026 source CSV")
    p.add_argument("--geocode-csv", type=Path, help="local official Census batch response")
    args = p.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    rejected, coverage = Counter(), Counter()
    candidates = {}
    fetched_cmhc = 0
    retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        data = args.source_csv or tmp / "cms.csv"
        if args.source_csv is None:
            subprocess.run(["curl","-fsSL","--max-time","180",DATA,"-o",str(data)],check=True)
        with data.open("rb") as f:
            source_sha256 = hashlib.file_digest(f,"sha256").hexdigest()
        with data.open(encoding="utf-8-sig", newline="") as f:
            for raw in csv.DictReader(f):
                if not certified_cmhc(raw):
                    continue
                fetched_cmhc += 1
                parsed = official_site(raw)
                if not parsed:
                    rejected["invalid physical address or phone"] += 1
                    continue
                sid = raw["prvdr_num"].strip()
                if sid in candidates:
                    raise ValueError(f"duplicate official CMS Certification Number {sid}")
                candidates[sid] = raw, parsed
        if not candidates:
            raise ValueError("no certified provider candidates; check source file")
        address_batch = tmp / "cms-cmhc-addresses.csv"
        with address_batch.open("w",newline="",encoding="utf-8") as f:
            writer = csv.writer(f)
            for sid, (_, (state, z, _, city, _, street)) in candidates.items():
                writer.writerow([sid, street, city, state, z])
        response = args.geocode_csv or tmp / "geocode.csv"
        if args.geocode_csv is None:
            subprocess.run(["curl","-fsSL","--max-time","80",CENSUS,
                            "-F",f"addressFile=@{address_batch}",
                            "-F","benchmark=Public_AR_Current","-o",str(response)],check=True)
        with response.open(encoding="utf-8-sig",newline="") as f:
            matches = {}
            for row in csv.reader(f):
                if not row or row[0] in matches:
                    raise ValueError("invalid or repeat ID in Census response")
                matches[row[0]] = row
        if set(matches) != set(candidates):
            raise ValueError("Census response IDs differ from submitted addresses")
        rows = []
        for sid, (raw, (state,z,street,city,phone,_)) in sorted(candidates.items()):
            coords = exact_result(matches[sid],state,z)
            if not coords:
                rejected["no exact same-state and ZIP Census street match"] += 1
                continue
            coverage[state] += 1
            rows.append(dict(title=raw["fac_name"].strip(), category="mental-health",subtype="certified_cmhc",
                             description="CMS-listed certified Community Mental Health Center. Call for services, "
                             "eligibility, costs and appointments. Not a crisis helpline or a claim of immediate access.",
                             address=street, city=city, state=state, zip=z, lat=coords[0], lng=coords[1],
                             phone=f"{phone[:3]}-{phone[3:6]}-{phone[6:]}", url="",
                             source_name="CMS iQIES Community Mental Health Centers", source_url=SOURCE,
                             source_record_id=sid, source_updated="2026-10-16", retrieved=retrieved,
                             verification_status="official_source_needs_provider_confirmation",
                             coordinate_source=CENSUS, coordinate_precision="Census exact street address match (not rooftop)"))
    if not rows:
        raise ValueError("no publishable coordinates; inspect Census response before running again")
    with (args.outdir / "cms_mental_health.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    report=dict(retrieved=retrieved, source_url=SOURCE, download_url=DATA, source_sha256=source_sha256,
                source_updated="2026-10-16", scope="CMS Q3 2026 certified CMHC subset only; U.S. federal source "
                "does not imply a location in every jurisdiction, live hours, affordability or availability",
                fetched_certified_cmhc=fetched_cmhc, retained=len(rows), excluded=dict(rejected),
                states=dict(sorted(coverage.items())), coordinate_source=CENSUS)
    (args.outdir/"cms_mental_health_coverage.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))

if __name__ == "__main__":
    main()

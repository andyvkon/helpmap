#!/usr/bin/env python3
"""Build moderation-only HelpMap legal referrals from LSC and US DOJ EOIR."""
import argparse
import collections
import csv
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html import unescape
import io
import json
from pathlib import Path
import re
import subprocess
import urllib.request
from urllib.parse import urlsplit

LSC = "https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json"
LSC_LOCATOR = "https://www.lsc.gov/about-lsc/what-legal-aid/i-need-legal-help"
EOIR = "https://www.justice.gov/eoir/media/1398081/dl?inline"
WV = "https://legalaidwv.org/about-us/our-locations/"
WV_INTAKE = "https://legalaidwv.org/get-help/apply-for-help/"
VT = "https://www.aalv-vt.org/contact"
CENSUS = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
JURIS = STATES | set("DC AS GU MP PR VI".split())
FIELDS = """title category address city state zip lat lng phone url source_name source_url source_record_id source_updated retrieved subtype location_kind coverage_code intake_notes recognition_expiration provider_status geocode_status geocode_source crosscheck_url summary""".split()
ORG = re.compile(r"^(.+?)\s{2,}(\d{2}/\d{2}/\d{2})\s+(\d{2}/\d{2}/\d{2})(\*)?\s+(?:\(Pending Renewal\)\s+)?(Active|Inactive|Terminated|Suspended)\s*$")
LOCALITY = re.compile(r"^(.+?),\s*([A-Z]{2})\s+(\d{5})(?:-\d{4})?$")
PHONE = re.compile(r"(?:\+?1[-.\s]+)?(?:\(\d{3}\)|\d{3})[ .-]*\d{3}[ .-]*\d{4}(?:\s*(?:x|ext\.?)\s*\d+)?", re.I)
MAILING = re.compile(r"\b(?:P\s*\.?\s*O\s*\.?\s*Box|Post Office Box|mailing)\b", re.I)
OFFICE = re.compile(r"\b(?:Principal Office|Extension Office)\b", re.I)
STREET = re.compile(r"^\d+[A-Za-z]?(?:[-–]\d+)?[ .]+\S")

def retrieve(url, filename):
    req = urllib.request.Request(url, headers={"User-Agent": "HelpMap/0.1 (public-resource directory import)"})
    with urllib.request.urlopen(req, timeout=60) as response:
        data, modified = response.read(), response.headers.get("Last-Modified")
    filename.write_bytes(data)
    return parsedate_to_datetime(modified).date().isoformat() if modified else ""

def timestamp(s):
    return datetime.strptime(s, "%m/%d/%y").date().isoformat()

def clean(s):
    return " ".join(s.split()).strip()

def normalized_url(s):
    s = s.strip()
    if not s:
        return ""
    if "://" not in s:
        s = "https://" + s
    u = urlsplit(s)
    return s if u.scheme in {"http","https"} and u.hostname and "." in u.hostname else ""

def lsc_rows(path, modified, retrieved):
    rows = []
    for row in json.loads(path.read_text(encoding="utf-8-sig")):
        service_area = row["Serv_Area_ID"]
        area_state = service_area.split("-")[0]
        rows.append(dict(title=clean(row["R_Legalname"]), category="legal",
            state=area_state if area_state in JURIS else "", phone=row["Local_800"] or row["Phone"],
            url=normalized_url(row["Web_URL"]), source_name="Legal Services Corporation",
            source_url=LSC, source_record_id="lsc:"+service_area, source_updated=modified, retrieved=retrieved,
            subtype="civil_legal_aid", location_kind="service_area_referral", coverage_code=service_area,
            summary="Civil legal aid referral for eligible clients. Confirm the service area and intake with the provider; this is not a physical office.",
            intake_notes="Use the official LSC locator to confirm local service area and provider intake. Not a physical office. Eligibility and coverage depend on the provider."))
    assert len({r["source_record_id"] for r in rows}) == len(rows)
    return rows

def eoir_rows(path, retrieved):
    content = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    source_updated = timestamp(re.search(r"Report Last Updated on:\s*(\d{2}/\d{2}/\d{2})", content)[1])
    lines = [(p, line.rstrip()) for p, section in enumerate(content.split("\f"), 1) for line in section.splitlines()]
    rows, seen, skips = [], set(), collections.Counter()
    organization = None
    section = []
    for i, (page, raw) in enumerate(lines):
        if "Accreditation Expiration" in raw and "Accredited Representative" in raw:
            break  # do not retain any individual representative listings
        line = clean(raw)
        if record := ORG.fullmatch(raw):
            title, recognized, expiration, renewal, status = record.groups()
            organization = (clean(title), status, timestamp(expiration), bool(renewal))
            section = []
            continue
        if raw.startswith(" "*30) and line and not line.startswith("(Pending Renewal)"):
            # Area headings and running headers are aligned well right of data columns.
            section = []
            continue
        # The 2026-12-13 EOIR report omits the leading ZIP zero for this
        # exact location; the provider's contact page independently confirms 05401.
        crosscheck_url = ""
        if line == "Burlington, VT 5401" and organization and organization[0] == "Association of Africans Living in Vermont":
            line = "Burlington, VT 05401"
            crosscheck_url = VT
        locality = LOCALITY.fullmatch(line)
        if not locality or MAILING.search(line):
            if line and not line.startswith("(Pending Renewal)"):
                section.append(line)
            continue
        city, state, postal = locality.groups()
        context = section
        section = []
        if state not in JURIS:
            skips["unrecognized_jurisdiction"] += 1
            continue
        if not organization:
            skips["no_recognition"] += 1
            continue
        title, status, expiration, renewal = organization
        if status != "Active":
            skips["not_active"] += 1
            continue
        if expiration < source_updated and not renewal:
            skips["expired_as_of_source"] += 1
            continue
        labels = [j for j, s in enumerate(context) if OFFICE.search(s)]
        if not labels:
            skips["no_office_type"] += 1
            continue
        # Omitted repeated dates are valid only where we can tie them to the previous organization.
        label_index = labels[-1]
        leading = [s for s in context[:label_index] if not PHONE.fullmatch(s)]
        if leading and leading[-1] != title:
            skips["ambiguous_organization"] += 1
            continue
        street_lines = [v for v in context[label_index+1:] if not MAILING.search(v)]
        street_index = next((j for j, item in enumerate(street_lines) if STREET.match(item)), None)
        if street_index is None:
            skips["mailing_or_no_street"] += 1
            continue
        street = ", ".join(street_lines[street_index:])
        # Duplicate principal/extension listings for the same org at the same address collapse.
        normalized_key = "|".join(re.sub(r"[^0-9a-z]", "", v.lower()) for v in [title, street, city, state, postal])
        if normalized_key in seen:
            skips["duplicate"] += 1
            continue
        seen.add(normalized_key)
        phone = ""
        for _, next_line in lines[i+1:i+4]:
            if next_line.strip():
                p = PHONE.search(next_line) if not next_line.startswith(" "*30) and not ORG.fullmatch(next_line) else None
                if p:
                    phone = p.group()
                break
        rows.append(dict(title=title, category="legal", address=street, city=city, state=state, zip=postal, phone=phone,
            source_record_id="eoir:"+hashlib.sha256(normalized_key.encode()).hexdigest()[:24],
            source_name="U.S. DOJ Executive Office for Immigration Review", source_url=f"{EOIR}#page={page}",
            source_updated=source_updated, retrieved=retrieved, subtype="immigration_legal_services",
            crosscheck_url=crosscheck_url, url=crosscheck_url,
            summary="Immigration legal services (not necessarily free). Confirm fees, appointment and service scope before visiting.",
            location_kind="reported_street_address", recognition_expiration=expiration,
            provider_status="active_pending_renewal" if renewal else "active_as_reported",
            intake_notes="Confirm office address, appointment, availability, fees and scope before visiting. Not necessarily free. DOJ recognition does not imply assistance with every case."))
    return rows, skips

def wv_rows(path, retrieved):
    text = path.read_text()
    modified_match = re.search(r'"dateModified":"(\d{4}-\d{2}-\d{2})', text)
    modified = modified_match[1] if modified_match else ""
    remove_tags = lambda s: clean(unescape(re.sub(r"<[^>]*>", "", s)))
    cards = re.findall(r'<div class="title desc"><h2>(.*?)</h2>\s*<p>(.*?)</p>\s*<h6>(.*?)</h6>', text, re.S)
    rows = []
    for name, block, counties in cards:
        lines = [remove_tags(s) for s in re.split(r"<br\s*/?>", block, flags=re.I)]
        for idx, item in enumerate(lines):
            locality = LOCALITY.fullmatch(item)
            if not locality or locality[2] != "WV":
                continue
            city, state, zip_code = locality.groups()
            street = ", ".join(item for item in lines[:idx] if item and not MAILING.search(item))
            if not STREET.match(street):
                break
            phone = next((item for item in lines[idx+1:] if PHONE.fullmatch(item)), "")
            heading = remove_tags(name).replace("(State Administrative Office)", "").strip()
            rows.append(dict(title=f"Legal Aid of West Virginia – {heading}", category="legal",
                address=street, city=city, state=state, zip=zip_code, phone=phone, url=WV_INTAKE,
                source_name="Legal Aid of West Virginia", source_url=WV, source_record_id=f"lawv:{city.lower()}",
                source_updated=modified, retrieved=retrieved, subtype="civil_legal_aid",
                location_kind="provider_listed_office", coverage_code=remove_tags(counties),
                intake_notes="Apply online or call. Walk-in intake is not normally available.",
                summary="Civil legal aid for eligible residents. Apply online or call before visiting."))
            break
    return rows

def geocode(rows, output_dir, use_census):
    """Create a repeatable batch, or optionally obtain exact-match Census results."""
    path = output_dir / "legal_census_input.csv"
    with path.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows((r["source_record_id"],r["address"],r["city"],r["state"],r["zip"]) for r in rows)
    if not use_census:
        return
    result_path = output_dir / "legal_census_results.csv"
    subprocess.run(["curl", "--fail-with-body", "-sS", "--max-time", "280", "-F", f"addressFile=@{path}", "-F", "benchmark=Public_AR_Current", "-o", str(result_path), CENSUS], check=True)
    by_id = {r["source_record_id"]:r for r in rows}
    for item in csv.reader(result_path.open(encoding="utf-8-sig")):
        if len(item) < 6 or item[0] not in by_id or item[2] != "Match" or item[3] != "Exact":
            continue
        found = re.search(r", ([A-Z]{2}), (\d{5})$", item[4])
        row = by_id[item[0]]
        if not found or (found[1], found[2]) != (row["state"], row["zip"]):
            continue
        lng, lat = map(float, item[5].split(","))
        if not (-180 <= lng <= 180 and -90 <= lat <= 90):
            continue
        by_id[item[0]].update(lat=lat, lng=lng, geocode_status="census_exact_address_match", geocode_source=CENSUS)

def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)

def summary(rows):
    count = collections.Counter(r.get("state","") for r in rows)
    return dict(rows=len(rows), states=len(count.keys() & STATES), states_missing=sorted(STATES-count.keys()),
        territories=sorted(count.keys() - STATES - {"DC",""}), dc=count["DC"], by_jurisdiction=dict(sorted(count.items())),
        street_addresses=sum(bool(r.get("address")) for r in rows),
        phone_numbers=sum(bool(r.get("phone")) for r in rows),
        coordinates=sum(bool(r.get("lat")) for r in rows))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    p.add_argument("--offline", action="store_true", help="reuse existing programs.json and eoir.pdf")
    p.add_argument("--retrieved", default=datetime.now(timezone.utc).date().isoformat())
    p.add_argument("--lsc-last-modified", default="", help="only pass if the snapshot HTTP header is known")
    p.add_argument("--geocode", action="store_true", help="optional official Census batch geocoder request")
    a = p.parse_args()
    output_dir = a.output_dir
    output_dir.mkdir(parents=True,exist_ok=True)
    programs = output_dir / "programs.json"
    roster = output_dir / "eoir.pdf"
    lawv = output_dir / "lawv.html"
    modified = a.lsc_last_modified
    if not a.offline:
        modified = retrieve(LSC, programs)
        retrieve(EOIR, roster)
        retrieve(WV, lawv)
    lsc = lsc_rows(programs, modified, a.retrieved)
    eoir, skips = eoir_rows(roster, a.retrieved)
    wv = wv_rows(lawv, a.retrieved)
    assert len(wv) == 12, "unexpected WV source format / partial load"
    assert len(lsc) >= 120, "unexpected LSC schema / partial load"
    assert len(eoir) >= 1000 and len(summary(eoir)["states_missing"]) <= 2, "unexpected EOIR format / partial load"
    write_rows(output_dir / "legal_lsc_referrals.csv", lsc)
    offices = eoir + wv
    geocode(offices, output_dir, False)
    if a.geocode:
        try:
            geocode(offices, output_dir, True)
        except subprocess.CalledProcessError:
            print("Census batch did not return data; retaining checked street address candidates without coordinates.")
    write_rows(output_dir / "legal_eoir_offices.csv", eoir)
    write_rows(output_dir / "legal_wv_offices.csv", wv)
    report = dict(lsc=summary(lsc), eoir=summary(eoir), wv=summary(wv), combined_offices=summary(offices), eoir_exclusions=dict(sorted(skips.items())),
        lsc_file_sha256=hashlib.sha256(programs.read_bytes()).hexdigest(),
        eoir_file_sha256=hashlib.sha256(roster.read_bytes()).hexdigest())
    (output_dir/"legal_coverage.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({key: {k: v for k, v in report[key].items() if k != "by_jurisdiction"} for key in ("lsc","eoir","wv","combined_offices")}, indent=2))

if __name__ == "__main__":
    main()

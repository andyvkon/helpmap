#!/usr/bin/env python3
"""Download EPA food-assistance and official WIC directories into local staging CSVs."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
import argparse, concurrent.futures, csv, json, re, time, unicodedata, io

EPA = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Recipients_Map_3_1/FeatureServer/0"
EPA_INFO = "https://www.epa.gov/sustainable-management-food/excess-food-opportunities-map"
USDA = "https://www.fna.usda.gov/wic/program-contacts"
CHICAGO = "https://data.cityofchicago.org/resource/a7k7-a5bg.json"
NY = "https://health.data.ny.gov/resource/g4i5-r6zx.json"
STATES = dict(k.split(":", 1) for k in """AL:Alabama|AK:Alaska|AZ:Arizona|AR:Arkansas|CA:California|CO:Colorado|CT:Connecticut|DE:Delaware|DC:District of Columbia|FL:Florida|GA:Georgia|HI:Hawaii|ID:Idaho|IL:Illinois|IN:Indiana|IA:Iowa|KS:Kansas|KY:Kentucky|LA:Louisiana|ME:Maine|MD:Maryland|MA:Massachusetts|MI:Michigan|MN:Minnesota|MS:Mississippi|MO:Missouri|MT:Montana|NE:Nebraska|NV:Nevada|NH:New Hampshire|NJ:New Jersey|NM:New Mexico|NY:New York|NC:North Carolina|ND:North Dakota|OH:Ohio|OK:Oklahoma|OR:Oregon|PA:Pennsylvania|RI:Rhode Island|SC:South Carolina|SD:South Dakota|TN:Tennessee|TX:Texas|UT:Utah|VT:Vermont|VA:Virginia|WA:Washington|WV:West Virginia|WI:Wisconsin|WY:Wyoming""".split("|"))
FIELDS = "title category address city state zip lat lng phone url source_name source_url source_record_id source_updated retrieved detail_type record_status hours".split()
TODAY = datetime.now(timezone.utc).date().isoformat()

def get(url, **params):
    target = f"{url}?{urlencode(params)}" if params else url
    for i in range(3):
        try:
            req = Request(target, headers={"User-Agent": "HelpMap data ingestion/1.0 (public source index)"})
            with urlopen(req, timeout=35) as response:
                return response.read()
        except OSError:
            if i == 2:
                raise
            time.sleep(i + 1)

def read_json(url, **params):
    data = json.loads(get(url, **params))
    if isinstance(data, dict) and "error" in data:
        raise ValueError(data["error"])
    return data

def clean(x):
    return " ".join(str(x).split()) if x is not None else ""

def canonical(x):
    return "".join(c for c in unicodedata.normalize("NFKC", clean(x)).casefold() if c.isalnum())

def zip5(x):
    match = re.fullmatch(r"(\d{5})(?:-\d{4})?", clean(x))
    return match.group(1) if match else ""

def url(x):
    x = clean(x)
    if x.startswith("www."):
        x = "https://" + x
    bits = urlsplit(x)
    return x if bits.scheme in ("https", "http") and bits.netloc else ""

def point(lat, lng):
    try:
        y, x = float(lat), float(lng)
        if -90 <= y <= 90 and -180 <= x <= 180 and (y or x):
            return f"{y:.6f}", f"{x:.6f}"
    except (ValueError, TypeError):
        pass
    return "", ""

def stable_id(*parts):
    return sha256("|".join(canonical(p) for p in parts).encode()).hexdigest()[:20]

def epa_state(value, postal, lat, lng):
    state = clean(value).upper()
    # EPA uses both HI and HA. Correct the latter only when independent source
    # fields corroborate an address and coordinates in Hawaiʻi.
    if (state == "HA" and postal.startswith(("967", "968")) and lat and lng
            and 18 < float(lat) < 23 and -161 < float(lng) < -154):
        return "HI"
    return state

def iso_timestamp(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat() if timestamp else ""

def arcgis_points(layer):
    meta = read_json(layer, f="json")
    query = layer + "/query"
    expected = read_json(query, where="1=1", returnCountOnly="true", f="json")["count"]
    edit = meta.get("editingInfo", {}).get("dataLastEditDate")
    updated = iso_timestamp(edit/1000 if edit else None)
    limit = min(1000, meta.get("maxRecordCount", 1000))
    def page(offset):
        return read_json(query, where="1=1", outFields="*", outSR="4326", returnGeometry="true",
                         orderByFields=f"{meta.get('objectIdField','OBJECTID')} ASC", resultOffset=offset,
                         resultRecordCount=limit, f="json")["features"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records = [f for chunk in pool.map(page, range(0, expected, limit)) for f in chunk]
    if len(records) != expected or len({f["attributes"][meta.get("objectIdField","OBJECTID")] for f in records}) != expected:
        raise ValueError("ArcGIS pagination did not return every record exactly once")
    return records, updated

def epa():
    records, updated = arcgis_points(EPA)
    out = []
    for f in records:
        a, g = f["attributes"], f.get("geometry") or {}
        lat, lng = point(g.get("y", a.get("Latitude")), g.get("x", a.get("Longitude")))
        out.append(dict(title=clean(a.get("Name")), category="food", address=clean(a.get("Address")),
                        city=clean(a.get("City")), state=epa_state(a.get("State"), zip5(a.get("Zip_Code")), lat, lng), zip=zip5(a.get("Zip_Code")),
                        lat=lat, lng=lng, url=url(a.get("Website")), detail_type=clean(a.get("Type")),
                        source_name="U.S. EPA Excess Food Opportunities Map / Hunger Free America",
                        source_url=EPA_INFO, source_record_id=clean(a.get("Unique_ID") or a["OBJECTID"]),
                        source_updated=updated, record_status="review_required"))
    return out

class StateParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active_href = ""
        self.current = []
        self.links = {}

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href") or ""
        if tag == "a" and href.startswith("/fns-contacts?") and "fns_contact_state" in href:
            self.active_href = href
            self.current = []

    def handle_data(self, data):
        if self.active_href:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.active_href:
            name = clean(" ".join(self.current))
            if name in STATES.values():
                self.links[name] = urljoin(USDA, self.active_href)
            self.active_href = ""

def usda():
    parser = StateParser()
    parser.feed(get(USDA).decode())
    if set(parser.links) != set(STATES.values()):
        raise ValueError(f"Missing USDA state referrals: {set(STATES.values()) - set(parser.links)}")
    return [dict(title=f"{name} WIC agency and clinic locator", category="wic", state=state,
                 url=parser.links[name], source_name="USDA Food and Nutrition Administration",
                 source_url=USDA, source_record_id=state, detail_type="state_directory",
                 record_status="referral_only") for state, name in STATES.items()]

def socrata(api):
    meta_url = api.replace("/resource/", "/api/views/")
    updated = iso_timestamp(read_json(meta_url).get("rowsUpdatedAt"))
    expected = int(read_json(api, **{"$select": "count(*)"})[0]["count"])
    records = []
    for offset in range(0, expected, 1000):
        records.extend(read_json(api, **{"$limit": 1000, "$offset": offset, "$order": ":id",
                                        "$select": "*,:id AS socrata_id"}))
    if len(records) != expected or len({a["socrata_id"] for a in records}) != expected:
        raise ValueError("Socrata pagination did not return every row exactly once")
    return records, updated

def chicago():
    source = "https://data.cityofchicago.org/Health-Human-Services/Chicago-Department-of-Public-Health-Clinic-Locati/a7k7-a5bg"
    out = []
    records, updated = socrata(CHICAGO)
    for a in records:
        if a.get("wic") != "Y":
            continue
        lat, lng = point(a.get("latitude"), a.get("longitude"))
        out.append(dict(title=clean(a.get("site_name")), category="wic", address=clean(a.get("street_address")),
                        city=clean(a.get("city")), state="IL", zip=zip5(a.get("zip")),
                        lat=lat, lng=lng, phone=clean(a.get("phone_1")), hours=clean(a.get("hours_of_operation")),
                        detail_type="clinic", source_name="Chicago Department of Public Health",
                        source_url=source, source_record_id=clean(a.get("site_number") or a.get("socrata_id")),
                        source_updated=updated, record_status="historical_review_required"))
    return out

def new_york():
    source = "https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx"
    out = []
    records, updated = socrata(NY)
    for a in records:
        coord = a.get("location_1") or {}
        lat, lng = point(coord.get("latitude"), coord.get("longitude"))
        out.append(dict(title=clean(a.get("agency_name")), category="wic", address=clean(a.get("street_address")),
                        city=clean(a.get("city")), state="NY", zip=zip5(a.get("zip")),
                        lat=lat, lng=lng, phone=clean(a.get("phone_number")),
                        url=url((a.get("link_to_website") or {}).get("url")),
                        detail_type=clean(a.get("site_type")), source_name="New York State Department of Health",
                        source_url=source, source_record_id=clean(a.get("site_number") or a.get("socrata_id")),
                        source_updated=updated, record_status="review_required"))
    return out


def florida():
    feed = "https://services1.arcgis.com/CY1LXxl9zlJeBuRZ/ArcGIS/rest/services/WIC_Clinics/FeatureServer/0"
    source = "https://www.arcgis.com/home/item.html?id=7a02f89aac294b2ea9794f00d577a92e"
    records, updated = arcgis_points(feed)
    out = []
    for r in records:
        a, g = r["attributes"], r.get("geometry") or {}
        lat, lng = point(g.get("y", a.get("Y")), g.get("x", a.get("X")))
        title = clean(a.get("CLINIC_NAME"))
        if clean(a.get("LOCAL_AGENCY")):
            title += " | " + clean(a["LOCAL_AGENCY"])
        out.append(dict(title=title, category="wic", address=clean(a.get("ADDRESS")),
                        city=clean(a.get("CITY")), state=clean(a.get("STATE")), zip=zip5(a.get("ZIP")),
                        lat=lat, lng=lng, phone=clean(a.get("CLINIC_PHONE")),
                        detail_type="clinic", source_name="Florida Department of Health",
                        source_url=source, source_record_id=clean(a["ObjectId"]),
                        source_updated=updated, record_status="review_required"))
    return out

def maryland():
    feed = "https://services.arcgis.com/njFNhDsUCentVYJW/ArcGIS/rest/services/clinics_contact/FeatureServer/1"
    source = "https://www.arcgis.com/home/item.html?id=61480cd5c62c4f3aacc635f45307f95c"
    records, updated = arcgis_points(feed)
    out = []
    for r in records:
        a, g = r["attributes"], r.get("geometry") or {}
        lat, lng = point(g.get("y"), g.get("x"))
        address = clean(a.get("Address"))
        match = re.fullmatch(r"(.+),\s*([^,]+),\s*MD\s+(\d{5})(?:-\d{4})?", address, re.I)
        street, city, postal = match.groups() if match else ("", "", "")
        out.append(dict(title=clean(a.get("USER_NAME") or a.get("NAME")), category="wic",
                        address=clean(street), city=clean(city), state="MD", zip=postal,
                        lat=lat, lng=lng, phone=clean(a.get("Phone_Number")),
                        detail_type="clinic", source_name="Maryland Department of Health",
                        source_url=source, source_record_id=clean(a["ObjectID"]),
                        source_updated=updated, record_status="review_required"))
    return out

def washington_referrals():
    from openpyxl import load_workbook
    source = "https://doh.wa.gov/sites/default/files/2025-06/WICClinicLocations.xlsx"
    wb = load_workbook(io.BytesIO(get(source)), read_only=True, data_only=True)
    updated = wb.properties.modified.date().isoformat() if wb.properties.modified else ""
    rows = iter(wb.active.values)
    expected = ("WIC Clinic Name", "Phone", "Address", "City", "State", "Zip Code", "County")
    if next(rows)[:len(expected)] != expected:
        raise ValueError("Washington WIC workbook columns have changed")
    out = []
    for title, phone, source_address, city, state, postal, county, *schedule in rows:
        if not (clean(title) and clean(city) and state == "WA" and zip5(postal) and clean(phone)):
            continue
        # The official workbook field called Address contains city/state/ZIP/county,
        # not a street address. Publish as directory information only, never a pin.
        hours = "; ".join(f"{name}: {clean(value)}" for name, value in
                          zip(("Mon","Tue","Wed","Thu","Fri","Sat","Notes"), schedule)
                          if clean(value))
        out.append(dict(title=clean(title), category="wic", city=clean(city), state=state, zip=zip5(postal),
                        phone=clean(phone), url="https://doh.wa.gov/node/18893", hours=hours,
                        detail_type="directory_contact", record_status="referral_only",
                        source_name="Washington State Department of Health", source_url=source,
                        source_record_id=stable_id(title, city, postal), source_updated=updated))
    wb.close()
    return out

def illinois():
    base = "https://www.dhs.state.il.us/page.aspx"
    params = dict(module="12", officetype="11", county="")
    source = f"{base}?{urlencode(params)}"
    html = get(base, **params).decode()
    match = re.search(r"\bvar officeLocations\s*=\s*(\[.*?\]);", html, re.S)
    if not match:
        raise ValueError("Illinois IDHS office location JSON not found")
    out = []
    for a in json.loads(match.group(1)):
        if a.get("officeType") != "Women, Infants, and Children":
            continue
        lat, lng = point(a.get("lat"), a.get("lng"))
        if not (lat and lng and 36.9 < float(lat) < 42.6 and -91.6 < float(lng) < -87.4):
            lat, lng = "", ""
        postal = zip5(a.get("zip"))
        if not postal.startswith(("60", "61", "62")):
            postal = ""
        city = re.sub(r",\s*IL\s*$", "", clean(a.get("city")), flags=re.I)
        # This De Witt clinic is labeled Clinton, but IDHS supplies a Carlyle
        # address shared by Clinton County HD. Keep it unmapped until confirmed.
        if a.get("id") == 1145:
            lat, lng = "", ""
        out.append(dict(title=clean(a.get("name")), category="wic",
                        address=clean(a.get("address1")).lstrip("*"), city=city,
                        state=clean(a.get("state")), zip=postal, lat=lat, lng=lng, phone=clean(a.get("phone")),
                        detail_type="clinic", source_name="Illinois Department of Human Services",
                        source_url=source, source_record_id=clean(a.get("id")),
                        record_status="review_required"))
    return out

def process(name, fetch, output):
    raw = fetch()
    unique, seen = [], set()
    stats = Counter()
    for row in raw:
        row["retrieved"] = TODAY
        if row["record_status"] != "referral_only":
            if not (row["title"] and row["address"] and row["city"] and row["state"] and row["zip"]):
                stats["missing_required_address_or_name"] += 1
                continue
            if row["state"] not in STATES:
                stats["unsupported_state_code"] += 1
                continue
            key = stable_id(*(row[k] for k in ("title", "address", "city", "state", "zip")))
            if key in seen:
                stats["exact_normalized_duplicates"] += 1
                continue
            seen.add(key)
            if not row["lat"]:
                stats["retained_without_coordinates"] += 1
        if not row.get("source_record_id"):
            row["source_record_id"] = stable_id(row["title"], row.get("address"), row["state"])
        unique.append(row)
    unique.sort(key=lambda r: (r["state"], r.get("city",""), r["title"], r["source_record_id"]))
    with (output / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(unique)
    return {"raw": len(raw), "kept": len(unique), "coordinates": sum(bool(a.get("lat")) for a in unique),
            "states": dict(sorted(Counter(r["state"] for r in unique).items())),
            "source_updated": sorted({r["source_updated"] for r in unique if r.get("source_updated")}),
            "detail_types": dict(sorted(Counter(r.get("detail_type","") for r in unique).items())),
            "with_phone": sum(bool(a.get("phone")) for a in unique),
            "with_url": sum(bool(a.get("url")) for a in unique),
            "record_status": dict(sorted(Counter(r["record_status"] for r in unique).items())),
            "missing_us_states_and_dc": sorted(set(STATES) - {r["state"] for r in unique}),
            "flags": dict(stats)}

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=Path("staging"))
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sources = {"food_epa": epa, "wic_usda_state_referrals": usda, "wic_chicago": chicago, "wic_new_york": new_york, "wic_florida": florida,
               "wic_maryland": maryland, "wic_washington_referrals": washington_referrals,
               "wic_illinois": illinois}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {name: pool.submit(process, name, fetch, args.output) for name, fetch in sources.items()}
        summary = {}
        for name, future in futures.items():
            try:
                summary[name] = future.result()
            except Exception as error:
                summary[name] = {"error": str(error)}
    (args.output / "coverage_food_wic.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return int(any("error" in result for result in summary.values()))

if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Fetch and normalize HUD public housing and housing counseling listings; never shelter beds."""
import argparse
from collections import Counter
import csv
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

BASE = "https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/"
SETS = {
    "pha": ("Public_Housing_Authorities", "Public Housing Authorities", "public_housing_authority",
            "PARTICIPANT_CODE FORMAL_PARTICIPANT_NAME STD_ADDR STD_CITY STD_ST STD_ZIP5 HA_PHN_NUM HA_PROGRAM_TYPE"),
    "hca": ("Single_Family_Housing_Counseling_Agencies", "Single Family Housing Counseling Agencies", "housing_counseling",
            "AGC_HCS_ID AGC_NAME AGC_ADDRESS AGC_CITY AGC_STATE AGC_ZIP_CODE AGC_PHONE_NBR AGC_WEB_SITE COUNSEL_SRV_DESC STD_ST"),
}
STATES = set("AL AK AZ AR CA CO CT DC DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
TERRITORIES = {"AS", "GU", "MP", "PR", "VI"}
FIELDS = "title category subtype description address city state zip lat lng phone url source_name source_url source_record_id source_updated retrieved verification_status".split()
PO_BOX = re.compile(r"\b(?:P[ .]*O[ .]*|POST OFFICE)\s*BOX\b|^\s*(?:R\.?\s*R\.?|RURAL ROUTE|HC)\s*\d+\s+BOX\b|^\s*(?:BOX|PMB)\s*\d", re.I)

def get(url, **params):
    with urlopen(url + "?" + urlencode({"f": "json", **params}), timeout=35) as response:
        data = json.load(response)
    if "error" in data:
        raise RuntimeError(f"{url}: {data['error']}")
    return data

def txt(v):
    return str(v or "").strip()

def site(v):
    v = txt(v)
    if not v or " " in v:
        return ""
    if not re.match(r"^[a-z]+://", v, re.I):
        v = "https://" + v
    try:
        u = urlsplit(v)
        return v if u.scheme in {"http", "https"} and "." in (u.hostname or "") else ""
    except ValueError:
        return ""

def phone(v):
    v = re.sub(r"\D", "", txt(v))
    v = v[1:] if len(v) == 11 and v[0] == '1' else v
    return f"{v[:3]}-{v[3:6]}-{v[6:]}" if len(v) == 10 else ""

def normalize(k, data, geom, layer, source_name, subtype, source_updated, retrieved):
    if k == "pha":
        title, address, city, state, z, contact, raw_id = map(
            data.get, "FORMAL_PARTICIPANT_NAME STD_ADDR STD_CITY STD_ST STD_ZIP5 HA_PHN_NUM PARTICIPANT_CODE".split())
        url = ""
        desc = "HUD-listed public housing authority. Contact the agency to confirm programs, eligibility, waitlists and office access. Not an emergency shelter."
    else:
        title, address, city, state, z, contact, raw_id = map(
            data.get, "AGC_NAME AGC_ADDRESS AGC_CITY STD_ST AGC_ZIP_CODE AGC_PHONE_NBR AGC_HCS_ID".split())
        state = state or data.get("AGC_STATE")
        url = site(data.get("AGC_WEB_SITE"))
        desc = "HUD-listed housing counseling office. Confirm current services, fees if any, and appointment requirements before visiting. Not an emergency shelter."
    title, address, city, state, z, raw_id = map(txt, [title,address,city,state,z,raw_id])
    state = state.upper()
    match = re.fullmatch(r"(\d{5})(?:-?\d{4})?", z)
    if not title or not address or not city or not match or state not in STATES | TERRITORIES:
        return "incomplete or invalid address", None
    if PO_BOX.search(address) or not re.search(r"\d", address):
        return "mailing-only or no numeric street locator", None
    try:
        lat, lng = float(geom["y"]), float(geom["x"])
    except (KeyError, ValueError, TypeError):
        return "missing coordinate", None
    if not (15 <= lat <= 72 or -16 <= lat <= -10) or not (-180 <= lng <= -60 or 143 <= lng <= 180):
        return "coordinate outside US screening bounds", None
    contact = phone(contact)
    if not contact and not url:
        return "missing public contact", None
    return "", dict(title=title, category="affordable-housing", subtype=subtype, description=desc,
                    address=address, city=city, state=state, zip=match[1], lat=round(lat,6), lng=round(lng,6),
                    phone=contact, url=url, source_name=source_name, source_url=layer,
                    source_record_id=raw_id or str(data["OBJECTID"]), source_updated=source_updated,
                    retrieved=retrieved, verification_status="official_source_needs_provider_confirmation")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--outdir", type=Path, default=Path("."))
    args = ap.parse_args()
    args.outdir.mkdir(exist_ok=True, parents=True)
    retrieved = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    rows = []
    stats = {}
    for k, (name, description, subtype, field_names) in SETS.items():
        layer = BASE + name + "/FeatureServer/0"
        meta = get(layer)
        oid = meta["objectIdField"]
        source_updated = dt.datetime.fromtimestamp(meta["editingInfo"]["dataLastEditDate"] / 1000, dt.timezone.utc).isoformat(timespec="seconds")
        ids = sorted(get(layer + "/query", where="1=1", returnIdsOnly="true")["objectIds"])
        kept, skipped, seen = [], Counter(), set()
        for i in range(0, len(ids), 1000):
            requested = ids[i:i+1000]
            results = get(layer + "/query", where="1=1", orderByFields=oid + " ASC", resultOffset=i, resultRecordCount=1000,
                          outFields=",".join([oid, *field_names.split()]), outSR=4326)["features"]
            got = {f["attributes"][oid] for f in results}
            if got != set(requested):
                raise RuntimeError(f"{name}: inconsistent IDs: got {len(got)}, requested {len(requested)}")
            for record in results:
                why, row = normalize(k, record["attributes"], record.get("geometry") or {}, layer,
                                     "U.S. HUD — " + description, subtype, source_updated, retrieved)
                if not row:
                    skipped[why] += 1
                    continue
                key = tuple(str(row[f]).casefold() for f in ("title", "address", "zip"))
                if key in seen:
                    skipped["duplicate title and location"] += 1
                    continue
                seen.add(key)
                kept.append(row)
        rows.extend(kept)
        counts = Counter(x["state"] for x in kept)
        stats[k] = dict(source_url=layer, source_updated=source_updated, fetched=len(ids), kept=len(kept),
                        excluded=dict(skipped), states=dict(sorted(counts.items())),
                        missing_50_states_dc=sorted(STATES-counts.keys()))
    rows.sort(key=lambda r: (r["state"], r["city"], r["zip"], r["title"], r["subtype"]))
    with (args.outdir / "hud_housing_assistance.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    states = Counter(r["state"] for r in rows)
    summary = {"retrieved": retrieved, "rows": len(rows), "states": dict(sorted(states.items())),
               "missing_50_states_dc": sorted(STATES-states.keys()), "sources": stats,
               "scope": "Housing assistance directory candidates, not emergency shelters, bed availability, confidential shelters, guaranteed eligibility, or provider-confirmed listings."}
    (args.outdir / "hud_housing_coverage.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()

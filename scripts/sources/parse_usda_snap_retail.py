"""Build draft-only store candidates from the official USDA SNAP retailer layer."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import time

import requests

LAYER = "https://services1.arcgis.com/RLQu0rK7h4kbsBq5/arcgis/rest/services/snap_retailer_location_data/FeatureServer/0"
ITEM = "8b260f9a10b0459aa441ad8588c2251c"
CATALOG = "https://catalog.data.gov/dataset/snap-retail-locator"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
TYPES = {"Grocery Store", "Super Store", "Supermarket"}
BOUNDS = {"CA": (32.5, 42.01, -124.6, -114.1), "IL": (36.96, 42.52, -91.52, -87.02),
          "NV": (35.0, 42.01, -120.01, -114.02), "TX": (25.81, 36.52, -106.67, -93.48)}
ATTRS = "ObjectId,Record_ID,Store_Name,Store_Street_Address,Additonal_Address,City,State,Zip_Code,County,Store_Type,Latitude,Longitude"
FIELDS = ("title", "category", "subtype", "address", "city", "state", "zip", "lat", "lng", "source_name",
          "source_url", "source_record_id", "source_updated", "retrieved", "description", "source_status",
          "source_license", "coordinate_source", "source_county")


def date_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def text(raw):
    return " ".join(str(raw if raw is not None else "").split())


def normalize(feature, source_updated, retrieved):
    a = feature["attributes"]
    state, name, address, city, zipcode, shop_type = map(
        lambda key: text(a.get(key)),
        ("State", "Store_Name", "Store_Street_Address", "City", "Zip_Code", "Store_Type"),
    )
    if state not in BOUNDS or shop_type not in TYPES:
        return None, "outside_scope"
    if not name or not city or not re.fullmatch(r"[0-9]{5}", zipcode) or not re.match(r"^[0-9]", address):
        return None, "incomplete_street_address"
    try:
        lat, lng = float(a.get("Latitude")), float(a.get("Longitude"))
    except (TypeError, ValueError):
        return None, "malformed_source_coordinate"
    lo, hi, west, east = BOUNDS[state]
    if not all(map(math.isfinite, (lat, lng))) or not (lo <= lat <= hi and west <= lng <= east):
        return None, "outside_state_screening_bounds"
    rid = text(a.get("Record_ID"))
    if not rid:
        return None, "missing_source_id"
    secondary = text(a.get("Additonal_Address"))
    if secondary:
        address += ", " + secondary
    return dict(title=f"{name} (SNAP shopping)", category="snap", subtype=shop_type,
                address=address, city=city, state=state, zip=zipcode, lat=lat, lng=lng,
                source_name="USDA Food and Nutrition Administration — SNAP Retailer Locator",
                source_url=CATALOG, source_record_id=rid, source_updated=source_updated, retrieved=retrieved,
                description="USDA-listed grocery retailer for spending SNAP benefits. Not an application office, free-food pantry, or confirmation of hours or stock. Check USDA's SNAP Retailer Locator before visiting.",
                source_status="authorized_as_listed_in_usda_snapshot",
                source_license=LICENSE, coordinate_source="USDA source fields; screening bounds only",
                source_county=text(a.get("County"))), ""


def client_json(s, url, **params):
    for i in range(3):
        try:
            res=s.get(url, params={"f":"json", **params}, timeout=(8,40))
            if res.status_code not in (429,502,503,504):
                res.raise_for_status()
                obj=res.json()
                if "error" in obj:
                    raise ValueError(f"ArcGIS metadata/query failure: {obj['error'].get('code')}")
                return obj
        except (requests.Timeout, requests.ConnectionError):
            if i==2:
                raise
        if i<2:
            time.sleep(2**i)
    raise RuntimeError("USDA ArcGIS request did not complete")


def get_version(s):
    meta=client_json(s,LAYER)
    if meta.get("serviceItemId")!=ITEM:
        raise ValueError("Unexpected USDA source item ID")
    return meta["editingInfo"]["dataLastEditDate"]


def acquire(out):
    if any(out.iterdir()):
        raise ValueError("Provide a fresh output directory")
    s=requests.Session()
    where="State IN ('CA','IL','NV','TX') AND Store_Type IN ('Grocery Store','Super Store','Supermarket')"
    version=get_version(s)
    edited=datetime.fromtimestamp(version/1000, timezone.utc).isoformat(timespec="seconds")
    retrieved=date_utc()
    expected=client_json(s,LAYER+"/query",where=where,returnCountOnly="true")["count"]
    seen_objects=set(); seen_source_ids=set(); seen_locations=set(); stats=Counter(); counts=Counter()
    raw_path=out/"source.ndjson"
    with raw_path.open("w") as raw, (out/"usda_snap_priority_grocery.csv.tmp").open("w",newline="",encoding="utf-8") as output:
        writer=csv.DictWriter(output,fieldnames=FIELDS); writer.writeheader()
        for offset in range(0,expected,1000):
            page=client_json(s,LAYER+"/query",where=where,outFields=ATTRS,orderByFields="ObjectId ASC",
                             returnGeometry="false", resultOffset=offset,resultRecordCount=1000)["features"]
            if len(page)!=min(1000,expected-offset):
                raise ValueError("Partial source page, do not use output")
            for feature in page:
                oid=feature["attributes"]["ObjectId"]
                if oid in seen_objects:
                    raise ValueError("Repeated source page identity, do not use output")
                seen_objects.add(oid)
                raw.write(json.dumps(feature,ensure_ascii=False)+"\n")
                stats["source_rows"]+=1
                row,reason=normalize(feature,edited,retrieved)
                if reason:
                    stats[reason]+=1; continue
                address=tuple(row[k].casefold() for k in ("title","address","zip"))
                if row["source_record_id"] in seen_source_ids or address in seen_locations:
                    stats["duplicate_source_or_store_address"]+=1; continue
                seen_source_ids.add(row["source_record_id"]); seen_locations.add(address)
                writer.writerow(row); counts[row["state"]]+=1
        if get_version(s)!=version:
            raise RuntimeError("Source changed during the run, do not use output")
    (out/"usda_snap_priority_grocery.csv.tmp").rename(out/"usda_snap_priority_grocery.csv")
    report={"source_layer":LAYER, "item_id":ITEM, "catalog":CATALOG, "source_license":LICENSE,
            "release_policy":"review only; no provider-confirmed availability", "source_updated":edited,
            "retrieved":retrieved,"expected_source_count":expected,"quality_counts":dict(stats),
            "draft_candidates":sum(counts.values()),"by_state":dict(sorted(counts.items())),
            "raw_sha256":hashlib.sha256(raw_path.read_bytes()).hexdigest()}
    (out/"snap_parser_report.json").write_text(json.dumps(report,indent=2)+"\n")
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    out=p.parse_args().output
    out.mkdir(parents=True,exist_ok=True)
    print(json.dumps(acquire(out),indent=2))

"""Add address-range coordinates for exact Census matches to reviewed public provider rows."""
import argparse
import csv
from datetime import datetime, timezone
import io
from pathlib import Path

import requests

GEOCODER = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
BENCHMARK = "Public_AR_Current"


def exact_matches(data):
    return {
        row[0]: (row[5].split(",")[1], row[5].split(",")[0])
        for row in csv.reader(io.StringIO(data))
        if len(row) >= 6 and row[2:4] == ["Match", "Exact"] and len(row[5].split(",")) == 2
    }


def run(source, dest):
    with source.open(encoding="utf-8-sig", newline="") as f:
        items = list(csv.DictReader(f))
    if not items or len(items) > 1000:
        raise ValueError("Supply a reviewed batch of 1–1000 public provider addresses")
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n", quoting=csv.QUOTE_ALL)
    for r in items:
        writer.writerow([r[k] for k in ("source_record_id", "address", "city", "state", "zip")])
    response = requests.post(GEOCODER, files={"addressFile": ("addresses.csv", buffer.getvalue())},
                             data={"benchmark": BENCHMARK}, timeout=90)
    response.raise_for_status()
    matches = exact_matches(response.text)
    retrieval = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with dest.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[*items[0], "lat", "lng", "geocoder", "geocoded_at"])
        writer.writeheader()
        for row in items:
            lat, lng = matches.get(row["source_record_id"], ("", ""))
            writer.writerow(dict(row, lat=lat, lng=lng,
                                 geocoder="US Census batch, exact address-range match" if lat else "",
                                 geocoded_at=retrieval if lat else ""))
    print(f"{len(matches)} exact address-range matches; {len(items) - len(matches)} retained without coordinates")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    run(args.source, args.destination)

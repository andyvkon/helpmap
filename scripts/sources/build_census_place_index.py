"""Create HelpMap's public, state-partitioned representative Census place points."""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

SOURCE_MEMBER = "2026_Gaz_place_national.txt"
SOURCE_SHA256 = "af678e2d990827c89ee39b98c82de6e90b693c7361ff0e559ae3076670dd2863"
SOURCE_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_place_national.zip"


def build(source, output):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError(f"Input hash does not match the pinned Census file: {SOURCE_URL}")
    states = defaultdict(list)
    with ZipFile(source) as archive, archive.open(SOURCE_MEMBER) as member:
        for row in csv.DictReader(io.TextIOWrapper(member, encoding="utf-8-sig"), delimiter="|"):
            state = row["USPS"]
            name = row["NAME"].strip()
            lat, lng = float(row["INTPTLAT"]), float(row["INTPTLONG"])
            if not (len(state) == 2 and state.isascii() and state.isupper() and name and
                    math.isfinite(lat) and math.isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180):
                raise ValueError(f"Invalid Census place row: {row['GEOID']}")
            states[state].append((name, lat, lng))
    if len(states) != 52 or sum(map(len, states.values())) != 32363:
        raise ValueError("Unexpected 2026 Census state/place counts")
    output.mkdir(parents=True, exist_ok=True)
    for state, rows in sorted(states.items()):
        encoded = (json.dumps(row, separators=(",", ":"), ensure_ascii=False)
                   for row in sorted(rows))
        (output / f"{state}.json").write_text("[\n" + ",\n".join(encoded) + "\n]\n", encoding="utf-8")
    return len(states), sum(map(len, states.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    partitions, places = build(args.source, args.output)
    print(f"Built {partitions} state/territory partitions with {places:,} reference places.")

"""Screen local public service points against Census state polygons; no network or DB."""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path

import shapefile
from shapely.geometry import Point, shape
from shapely.prepared import prep


def load_states(shp):
    with shapefile.Reader(str(shp)) as src:
        return {record.record["STUSPS"]: prep(shape(record.shape.__geo_interface__))
                for record in src.iterShapeRecords()}


def screen(input_path, output_path, states):
    counts = Counter()
    rejected = Counter()
    with input_path.open(newline="", encoding="utf-8-sig") as input_, \
         output_path.open("x", newline="", encoding="utf-8") as out:
        reader = csv.DictReader(input_)
        writer = csv.DictWriter(out, fieldnames=reader.fieldnames)
        writer.writeheader()
        for row in reader:
            state = row["state"]
            try:
                lat, lng = float(row["lat"]), float(row["lng"])
            except (TypeError, ValueError):
                rejected[(state, "missing_or_invalid_coordinate")] += 1
                continue
            if not (math.isfinite(lat) and math.isfinite(lng) and state in states):
                rejected[(state, "invalid_point_or_unknown_state")] += 1
            elif not states[state].covers(Point(lng,lat)):
                rejected[(state, "outside_published_state_polygon")] += 1
            else:
                writer.writerow(row)
                counts[state] += 1
    return {
        "accepted_rows": sum(counts.values()), "accepted_by_state": dict(sorted(counts.items())),
        "held_rows": sum(rejected.values()),
        "held_by_state_and_reason": [{"state": state,"reason": reason,"count": count}
                                      for (state,reason),count in sorted(rejected.items())],
        "scope": "Census cartographic check only, not rooftop validation or provider confirmation.",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("state_shapefile", type=Path)
    a = p.parse_args()
    print(json.dumps(screen(a.input, a.output, load_states(a.state_shapefile)), indent=2))

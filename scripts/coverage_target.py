"""Measure each state/category separately; surplus never replaces another cell."""
import argparse
import csv
import json
from pathlib import Path

STATES_DC = tuple("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split())


def rows(coverage, baseline, goal=100):
    if goal <= 0:
        raise ValueError("coverage goal must be positive")
    for category, values in sorted(coverage["categories"].items()):
        current = values["map_candidate"]["by_jurisdiction"]
        old = baseline["categories"].get(category, {}).get("map_candidate", {}).get("by_jurisdiction", {})
        for state in STATES_DC:
            before, now = old.get(state, 0), current.get(state, 0)
            yield (state, category, before, now, now-before, goal, max(0, goal-now))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for part in ("current","baseline","output"):
        p.add_argument(part,type=Path)
    p.add_argument("--target",type=int,default=100)
    a=p.parse_args()
    result=list(rows(json.loads(a.current.read_text()),json.loads(a.baseline.read_text()),a.target))
    with a.output.open("x",newline="",encoding="utf-8") as f:
        w=csv.writer(f)
        w.writerow(("jurisdiction","category","previous_point_candidates","current_point_candidates","change","target","gap_to_target"))
        w.writerows(result)
    print(json.dumps({
        "cells": len(result), "before_at_goal": sum(r[2]>=r[5] for r in result),
        "current_at_goal": sum(r[6]==0 for r in result),
        "before_zero": sum(r[2]==0 for r in result), "current_zero": sum(r[3]==0 for r in result),
        "total_remaining_gap": sum(r[6] for r in result),
    },indent=2))

"""Prepare or verify a read-only HelpMap handoff. Never connect to either database."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from scripts import release_gate as gate

FORMAT = "helpmap-release-preflight/1"
MAX_ROWS = 250


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def utc_day():
    return datetime.now(timezone.utc).date()


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def build(staging, sources, reviews, day):
    paths = [*staging, sources, reviews]
    if not staging or len({p.resolve() for p in paths}) != len(paths):
        raise ValueError("use distinct input files and at least one staging CSV")
    prior = [sha256(p) for p in paths]
    active_sources = gate.read_decisions(sources, kind="source approvals")
    active_reviews = gate.read_decisions(reviews, kind="record reviews")
    result = gate.audit(staging, active_sources, active_reviews, day)
    if [sha256(p) for p in paths] != prior:
        raise ValueError("input bytes changed during validation; restart from a stable snapshot")
    if not 0 < result["scanned"] <= MAX_ROWS:
        raise ValueError(f"batch must contain 1–{MAX_ROWS} rows")
    if result["blocked"] or result["eligible_for_manual_release"] != result["scanned"]:
        raise ValueError("release gate blocked records: " + canonical_json(result["block_reasons_nonexclusive"]))
    if result["unused_source_approvals"] or result["unused_record_reviews"]:
        raise ValueError("source and record decisions must match this exact batch; unused decisions found")
    return {
        "format": FORMAT,
        "gate_version": gate.VERSION,
        "audited_utc_day": result["as_of_utc"],
        "expires_after_utc_day": result["as_of_utc"],
        "staging_sha256_in_argument_order": prior[:-2],
        "source_decisions_sha256": prior[-2],
        "record_decisions_sha256": prior[-1],
        "eligible_count": result["scanned"],
        "eligible_identifiers_only": result["eligible_identifiers_only"],
        "production_approval": False,
        "wrote_database": False,
        "published": 0,
    }


def verify(manifest_path, staging, sources, reviews, day):
    displayed = json.loads(manifest_path.read_text(encoding="utf-8-sig"), object_pairs_hook=gate.reject_duplicate_fields)
    if not isinstance(displayed, dict) or displayed.get("format") != FORMAT:
        raise ValueError("unrecognized preflight format")
    if displayed.get("audited_utc_day") != day.isoformat():
        raise ValueError("preflight is not from the current UTC day; regenerate it")
    current = build(staging, sources, reviews, day)
    if canonical_json(displayed) != canonical_json(current):
        raise ValueError("preflight no longer matches current inputs; regenerate it")
    return current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "verify"))
    parser.add_argument("--staging", type=Path, nargs="+", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    if (args.command == "verify") != (args.manifest is not None):
        parser.error("--manifest is required only for verify")
    try:
        day = utc_day()
        result = (verify(args.manifest, args.staging, args.sources, args.reviews, day)
                  if args.command == "verify" else build(args.staging, args.sources, args.reviews, day))
        if utc_day() != day:
            raise ValueError("UTC day changed during processing; rerun preflight")
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(3, "Preflight refused: " + (str(exc) if type(exc) is ValueError else type(exc).__name__) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

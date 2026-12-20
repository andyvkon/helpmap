#!/usr/bin/env python3
"""Private, owner-authorized HRSA preflight + serialized Staging import.

No package data is committed. Run from the repo on a trusted machine with the
private QA ZIP and the exact pinned Census boundary ZIP. Default: dry run only.
"""
import argparse
import base64
from collections import Counter
import csv
import getpass
import hashlib
import io
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zipfile import ZipFile

ORIGIN = "https://staging.myhelpmap.com"
PACKAGE_SHA = "e3bee8a24d7bedbafed699d6d2d8e8e3981eded9706348da1822384c154f126a"
PATH = "/api/v2/staging/review-import/"
STATS = "/api/v2/statistics?scope=staging"
SOURCE = "https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.xlsx"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("Unexpected HTTP redirect; refusing to forward credentials")


def read_package(package):
    raw = package.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PACKAGE_SHA:
        raise ValueError("Private candidate archive checksum mismatch")
    with ZipFile(io.BytesIO(raw)) as z:
        manifest = json.loads(z.read("manifest.json"))
        batches = []
        for number, batch in enumerate(manifest["batch_manifest"], 1):
            expected = f"hrsa_pending_preflight_{number:02d}.csv"
            if batch["file"] != expected:
                raise ValueError("Unexpected candidate filename")
            payload = z.read(expected)
            if hashlib.sha256(payload).hexdigest() != batch["sha256"]:
                raise ValueError("Batch checksum mismatch")
            reader = csv.DictReader(io.StringIO(payload.decode("utf-8")))
            rows = list(reader)
            if len(rows) != batch["rows"] or len(rows) > 2000:
                raise ValueError("Batch row count mismatch")
            if any(r["source_url"] != SOURCE or r["category"] != "medical" or
                   r["preview_review"] != "REVIEW_ONLY_RELEASE_PENDING" for r in rows):
                raise ValueError("Unexpected source or review state")
            batches.append((expected, reader.fieldnames, rows))
    if len(batches) != 5 or sum(len(rows) for _, _, rows in batches) != 8201:
        raise ValueError("Candidate manifest total mismatch")
    return batches


def geographically_screen(batches, boundaries):
    # County/state polygon check only: not building precision, service or ZIP verification.
    from county_coverage import load_boundaries, join_point, STRtree
    counties, _ = load_boundaries(boundaries)
    polygons = [item[3] for item in counties]
    tree = STRtree(polygons)
    screened, holds = [], Counter()
    for name, fields, rows in batches:
        out = io.StringIO(newline="")
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        count = 0
        for row in rows:
            geoid, reason = join_point(tree, polygons, counties, row["state"], row["lat"], row["lng"])
            if geoid is None:
                holds[reason] += 1
                continue
            writer.writerow(row)
            count += 1
        if count:
            screened.append((name, out.getvalue(), count))
    return screened, dict(holds)


def request_client():
    username = input("Staging HTTP Basic username (blank if not required): ").strip()
    password = getpass.getpass("Staging Basic password: ") if username else ""
    token = getpass.getpass("Staging X-Admin-Token (not saved): ")
    if not token:
        raise ValueError("An authorized Staging admin token is required")
    headers = {"Accept": "application/json", "X-Admin-Token": token}
    if username:
        headers["Authorization"] = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()
    opener = build_opener(NoRedirect())
    def call(path, body=None):
        if path not in {STATS, PATH + "preview", PATH + "apply"}:
            raise ValueError("Unexpected endpoint")
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = Request(ORIGIN + path, data=data, headers={**headers, "Content-Type": "application/json"})
        try:
            with opener.open(req, timeout=120) as response:
                return json.load(response)
        except HTTPError as exc:
            raise RuntimeError(f"Staging HTTP {exc.code}; stopped, inspect server/credentials privately") from None
    return call


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("package", type=Path, help="Private QA ZIP")
    p.add_argument("--boundaries", required=True, type=Path, help="Pinned cb_2025_us_county_500k.zip")
    p.add_argument("--apply", action="store_true", help="Explicitly enable serial draft writes; interactive confirmation still required")
    args = p.parse_args()
    batches, holds = geographically_screen(read_package(args.package), args.boundaries)
    print(json.dumps({"geo_held": holds, "geo_eligible": sum(n for _, _, n in batches)}, sort_keys=True))
    if not batches:
        raise SystemExit("No candidates passed geographic screening")
    call = request_client()
    before = call(STATS)
    if before.get("scope") != "staging":
        raise RuntimeError("Staging scope was not confirmed")
    print("Baseline", {k: before[k] for k in ("mapped_resources", "published_resources", "pending_resources")})
    if args.apply and input("Type APPLY to authorize all eligible rows as Staging drafts only: ") != "APPLY":
        raise SystemExit("Cancelled without write")
    inserted = 0
    for name, text, count in batches:
        plan = call(PATH + "preview", {"csv_text": text})
        if plan["rows"] != count or sum(plan[k] for k in ("new_draft", "duplicate", "held")) != count:
            raise RuntimeError("Invalid preview reconciliation")
        print(name, {k: plan[k] for k in ("rows","new_draft","duplicate","held")}, flush=True)
        if args.apply:
            result = call(PATH + "apply", {"csv_text": text, "preview_digest": plan["preview_digest"]})
            if result["inserted"] != plan["new_draft"] or result["inserted"] and not result.get("backup"):
                raise RuntimeError("Apply reconciliation failed; inspect before retrying")
            inserted += result["inserted"]
            after = call(STATS)
            if after.get("scope") != "staging" or after["published_resources"] != before["published_resources"] or after["mapped_resources"] < before["mapped_resources"] + inserted:
                raise RuntimeError("Live visibility/status reconciliation failed; no further writes")
            print("Applied", result["inserted"], "backup", result.get("backup"), "mapped", after["mapped_resources"], flush=True)
    print("Total actual inserted:", inserted, "(preview only)" if not args.apply else "")


if __name__ == "__main__":
    main()

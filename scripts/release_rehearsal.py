"""Rehearse a strictly insert-only HelpMap release inside temporary SQLite copies."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from scripts import release_preflight as preflight

FIELDS = (
    "title", "lat", "lng", "category", "url", "address",
    "source_name", "source_url", "source_record_id", "phone",
    "city", "state", "zip",
)
VALUES = ",".join("?" for _ in FIELDS)


def checked(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")


def checksum(db):
    return hashlib.sha256("\n".join(db.iterdump()).encode()).hexdigest()


def count(db):
    return db.execute("SELECT count(*) FROM grants").fetchone()[0]


def apply(db, rows):
    added = 0
    db.execute("BEGIN IMMEDIATE")
    try:
        for row in rows:
            v = [row.get(k, "").strip() for k in FIELDS]
            v[1:3] = map(float, v[1:3])
            identity = (row["source_name"].strip(), row["source_record_id"].strip())
            matches = db.execute(
                f"SELECT status,{','.join(FIELDS)} FROM grants "
                "WHERE trim(source_name)=? AND trim(source_record_id)=?", identity,
            ).fetchall()
            if matches:
                if matches != [("published", *v)]:
                    raise ValueError("conflicting destination source identity")
                continue
            # Different source at same address/category: stop for manual reconciliation.
            if db.execute(
                "SELECT 1 FROM grants WHERE lower(trim(address))=lower(?) "
                "AND upper(trim(state))=upper(?) AND trim(zip)=? AND category=? LIMIT 1",
                (v[5], v[11], v[12], v[3]),
            ).fetchone():
                raise ValueError("possible duplicate destination location")
            db.execute(
                f"INSERT INTO grants(status,{','.join(FIELDS)}) VALUES ('published',{VALUES})",
                v,
            )
            added += 1
    except BaseException:
        db.rollback()
        raise
    db.commit()
    return added


def rehearse(snapshot, manifest, batches, sources, reviews, day):
    before_input = preflight.sha256(manifest)
    m = preflight.verify(manifest, batches, sources, reviews, day)
    rows = [row for batch in batches for _, row in preflight.gate.read_rows(batch)]
    if (len(rows) != m["eligible_count"] or
            [preflight.gate.fingerprint(r) for r in rows] !=
            [x["record_fingerprint"] for x in m["eligible_identifiers_only"]] or
            [preflight.sha256(p) for p in batches] != m["staging_sha256_in_argument_order"] or
            preflight.sha256(sources) != m["source_decisions_sha256"] or
            preflight.sha256(reviews) != m["record_decisions_sha256"] or
            preflight.sha256(manifest) != before_input):
        raise ValueError("reviewed inputs changed")
    if any(
        preflight.gate.value(row, "record_status") != "published" or
        any(
            preflight.gate.value(row, key).lower().replace("_", " ").replace("-", " ")
            in {"draft", "pending", "pending review", "unverified", "hold"}
            for key in ("status", "source_status", "verification_status")
        )
        for row in rows
    ):
        raise ValueError("require explicit published source state; pending rows blocked")
    with TemporaryDirectory(prefix="helpmap-promotion-rehearsal-") as tmp:
        root = Path(tmp)
        with (
            closing(sqlite3.connect(snapshot.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as src,
            closing(sqlite3.connect(root / "candidate.sqlite")) as work,
            closing(sqlite3.connect(root / "backup.sqlite")) as back,
            closing(sqlite3.connect(root / "restore.sqlite")) as restore,
        ):
            src.backup(work)
            checked(work)
            baseline, before = checksum(work), count(work)
            work.backup(back)
            checked(back)
            if checksum(back) != baseline:
                raise ValueError("backup mismatch")
            added = apply(work, rows)
            checked(work)
            after, promoted = count(work), checksum(work)
            replay = apply(work, rows)
            if after != before + added or replay or checksum(work) != promoted:
                raise ValueError("replay/idempotence check failed")
            back.backup(restore)
            checked(restore)
            if checksum(restore) != baseline or count(restore) != before:
                raise ValueError("rollback restore differs from baseline")
    return dict(mode="isolated_rehearsal_only", input_manifest_sha256=before_input,
                before=before, would_insert_in_copy=added, after=after,
                replay_inserts=replay, rollback_count=before, backup_and_restore_verified=True,
                production_approval=False, published=0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("snapshot", "manifest", "sources", "reviews"):
        p.add_argument("--" + flag, required=True, type=Path)
    p.add_argument("--staging", required=True, type=Path, nargs="+")
    p.add_argument("--offline-copy", action="store_true", required=True,
                   help="Confirm input is an isolated owner-authorized offline backup")
    a = p.parse_args()
    day = preflight.utc_day()
    try:
        result = rehearse(a.snapshot, a.manifest, a.staging, a.sources, a.reviews, day)
        if preflight.utc_day() != day:
            raise ValueError("UTC day changed during rehearsal")
    except (OSError, ValueError, sqlite3.Error):
        p.exit(3, "Rehearsal refused: blocked input, schema, identity, or integrity check.\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Stage full resource-feed snapshots and queue their changes for human review."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

LOG = logging.getLogger("helpmap.refresh")
# Ingestion timestamps are evidence, not editorial changes to individual records.
VOLATILE = {"verified_at", "verification_date", "checked_at", "verification_status",
            "imported_at", "retrieved", "retrieved_at", "source_updated", "source_updated_at",
            "source_checked_at", "status", "reviewed_at", "last_checked", "last_verified"}
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS refresh_resources_snapshot (
        adapter TEXT NOT NULL, source_name TEXT NOT NULL, source_record_id TEXT NOT NULL,
        digest TEXT NOT NULL, payload TEXT NOT NULL, present INTEGER NOT NULL CHECK (present IN (0,1)),
        updated_utc TEXT NOT NULL, PRIMARY KEY (adapter, source_name, source_record_id))""",
    """CREATE TABLE IF NOT EXISTS refresh_resources_review (
        run_id TEXT NOT NULL, adapter TEXT NOT NULL, source_name TEXT NOT NULL, source_record_id TEXT NOT NULL,
        event TEXT NOT NULL CHECK (event IN ('new','changed','missing','reappeared')),
        old_digest TEXT, new_digest TEXT, before_payload TEXT, after_payload TEXT, created_utc TEXT NOT NULL,
        review_status TEXT NOT NULL DEFAULT 'pending',
        PRIMARY KEY (run_id, adapter, source_name, source_record_id))""",
)


def timestamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def public_url(value):
    try:
        parsed = urlsplit(value)
        return parsed.scheme in {"http", "https"} and parsed.hostname and not parsed.username and not parsed.password
    except ValueError:
        return False


def normalize(row):
    if not isinstance(row, dict) or None in row or any(v is None for v in row.values()):
        raise ValueError("malformed CSV row: missing or extra field")
    row = {str(k).strip(): " ".join(str(v).split()) for k, v in row.items()}
    # Keep all adapter metadata; retain a canonical shape even when adapters use aliases.
    for to, alias in (("title","name"), ("lng","lon"), ("url","website"), ("summary","description")):
        if not row.get(to) and row.get(alias):
            row[to] = row[alias]
        row.pop(alias, None)
    for key in ("source_name", "source_record_id", "title", "category", "source_url"):
        if not row.get(key):
            raise ValueError(f"missing {key}")
    if not public_url(row["source_url"]):
        raise ValueError("source_url must be an HTTP(S) provider reference without credentials")
    for field, limit in (("lat", 90), ("lng", 180)):
        try:
            value = float(row.get(field, ""))
        except (ValueError, TypeError) as e:
            raise ValueError(f"invalid {field}") from e
        if not math.isfinite(value) or not -limit <= value <= limit:
            raise ValueError(f"invalid {field}")
        if not value:
            value = 0.0
        row[field] = value
    if row["lat"] == row["lng"] == 0:
        raise ValueError("placeholder coordinates")
    # Adapter status is evidence only. It is never a grant publication instruction.
    payload = canonical(row)
    digest = hashlib.sha256(canonical({k: v for k, v in row.items() if k not in VOLATILE}).encode()).hexdigest()
    return (row["source_name"], row["source_record_id"]), digest, payload


def load_records(path):
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("missing or duplicate CSV columns")
        for row in reader:
            try:
                key, digest, payload = normalize(row)
                if key in out:
                    raise ValueError("duplicate source_name + source_record_id in snapshot")
                out[key] = (digest, payload)
            except ValueError as e:
                raise ValueError(f"{path.name} line {reader.line_num}: {e}") from e
    return out


def adapter_config(config_path):
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    adapters = raw["adapters"]
    if not isinstance(adapters, list) or not adapters:
        raise ValueError("configure at least one adapter")
    used = set()
    for item in adapters:
        name = item["id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,59}", name) or name in used:
            raise ValueError("invalid or duplicate adapter id")
        used.add(name)
        if ("command" in item) == ("csv" in item):
            raise ValueError(f"{name}: supply exactly one of command or csv")
        if "command" in item and (not isinstance(item["command"], list) or not item["command"]
                                  or any(not isinstance(s, str) for s in item["command"])):
            raise ValueError(f"{name}: command must be a nonempty argument array")
        if "command" in item:
            output = item["output"]
            if not isinstance(output, str) or Path(output).name != output or output in ("", ".", ".."):
                raise ValueError(f"{name}: output must be a simple file name")
        minimum = item.get("min_records", 1)
        drop = item.get("max_drop_fraction", 0.10)
        retries = item.get("retries", 2)
        timeout = item.get("timeout_seconds", 180)
        if type(minimum) is not int or minimum < 1:
            raise ValueError(f"{name}: min_records must be a positive integer")
        if not isinstance(drop, (int, float)) or isinstance(drop, bool) or not 0 <= drop < 1:
            raise ValueError(f"{name}: max_drop_fraction must be within [0,1)")
        if type(retries) is not int or not 0 <= retries <= 5:
            raise ValueError(f"{name}: retries must be between 0 and 5")
        if type(timeout) is not int or not 1 <= timeout <= 3600:
            raise ValueError(f"{name}: timeout_seconds must be between 1 and 3600")
    return adapters


def run_adapter(item, directory, config_dir):
    directory.mkdir(mode=0o700)
    if "csv" in item:
        # Copy instead of reading input in place so audit identifies the exact bytes.
        stage = directory / "input.csv"
        shutil.copyfile(config_dir / item["csv"], stage)
    else:
        stage = directory / item["output"]
        args = [s.replace("{outdir}", str(directory)).replace("{python}", sys.executable)
                for s in item["command"]]
        failures = []
        for i in range(item.get("retries", 2) + 1):
            stage.unlink(missing_ok=True)
            try:
                with (directory / f"attempt-{i+1}.log").open("wb") as log:
                    subprocess.run(args, cwd=config_dir, stdout=log, stderr=subprocess.STDOUT,
                                   check=True, timeout=item.get("timeout_seconds", 180))
                if not stage.is_file() or stage.is_symlink():
                    raise ValueError(f"adapter exit was zero but expected output {stage.name} missing")
                # Reject invalid or below-threshold snapshots; retry fresh on possible partial downloads.
                if len(load_records(stage)) < item.get("min_records", 1):
                    raise ValueError("adapter output below min_records")
                break
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                failures.append(f"attempt {i+1}: {e}")
                LOG.warning("%s failed (%s); see %s", item["id"], failures[-1], directory)
                if i == item.get("retries", 2):
                    raise ValueError(f"{item['id']}: adapter failed; " + "; ".join(failures)) from e
                time.sleep(min(2**i, 8))
    records = load_records(stage)
    if len(records) < item.get("min_records", 1):
        raise ValueError(f"{item['id']}: {len(records)} rows below min_records")
    return records, hashlib.sha256(stage.read_bytes()).hexdigest()


def db_connect(path, mode):
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True, timeout=5,
                           isolation_level=None)
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def previous(conn, adapter):
    if conn is None or not conn.execute("""SELECT 1 FROM sqlite_master
              WHERE type='table' AND name='refresh_resources_snapshot'""").fetchone():
        return {}
    return {
        (name, sid): (digest, payload, present)
        for name, sid, digest, payload, present in conn.execute("""
          SELECT source_name, source_record_id, digest, payload, present
          FROM refresh_resources_snapshot WHERE adapter=?""", (adapter,))
    }


def plan(adapter, old, records, max_drop):
    # A partial fetch and an actual large change are indistinguishable. Both stop for review.
    previous_counts = {}
    current_counts = {}
    missing_counts = {}
    for (source, _), (_, _, present) in old.items():
        if present:
            previous_counts[source] = previous_counts.get(source, 0) + 1
    for (source, sid), (_, _, present) in old.items():
        if present and (source, sid) not in records:
            missing_counts[source] = missing_counts.get(source, 0) + 1
    for source, _ in records:
        current_counts[source] = current_counts.get(source, 0) + 1
    for source, count in previous_counts.items():
        now = current_counts.get(source, 0)
        if now == 0 or (count - now) / count > max_drop:
            raise ValueError(f"{adapter}: unsafe row-count drop for {source}: {count} -> {now}; no writes")
        vanished = missing_counts.get(source, 0)
        if vanished / count > max_drop:
            raise ValueError(f"{adapter}: unsafe ID churn for {source}: {vanished}/{count} disappeared; no writes")
    out = []
    for key in sorted(old.keys() | records.keys()):
        before, after = old.get(key), records.get(key)
        if not before:
            kind = "new"
        elif not after:
            if not before[2]:
                continue
            kind = "missing"
        elif not before[2]:
            kind = "reappeared"
        elif before[0] != after[0]:
            kind = "changed"
        else:
            continue
        out.append((key, kind, before, after))
    return out


def backup_existing(path, backup_dir, run_id):
    backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if backup_dir.is_symlink() or backup_dir.stat().st_mode & 0o077:
        raise ValueError("backup directory must be private (0700) and not a symlink")
    dest = backup_dir / f"helpmap-before-refresh-{run_id}.db"
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    try:
        reader = db_connect(path, "ro")
        target = sqlite3.connect(dest)
        try:
            reader.backup(target)
            if target.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("SQLite backup quick_check failed")
        finally:
            target.close()
            reader.close()
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return dest


def write_changes(conn, adapter, changes, records, run_id):
    for (name, sid), kind, before, after in changes:
        conn.execute("""INSERT INTO refresh_resources_review
          (run_id,adapter,source_name,source_record_id,event,old_digest,new_digest,
           before_payload,after_payload,created_utc) VALUES (?,?,?,?,?,?,?,?,?,?)""",
          (run_id,adapter,name,sid,kind,before[0] if before else None,after[0] if after else None,
           before[1] if before else None,after[1] if after else None,run_id))
        if kind == "missing":
            # Keep the last known source record and mark feed presence only, not a real-world closure.
            conn.execute("""UPDATE refresh_resources_snapshot SET present=0, updated_utc=?
                WHERE adapter=? AND source_name=? AND source_record_id=?""",(run_id,adapter,name,sid))
    for (name, sid), (digest, payload) in records.items():
        conn.execute("""INSERT INTO refresh_resources_snapshot
            (adapter,source_name,source_record_id,digest,payload,present,updated_utc)
            VALUES (?,?,?,?,?,1,?)
            ON CONFLICT (adapter,source_name,source_record_id) DO UPDATE SET
            digest=excluded.digest,payload=excluded.payload,present=1,updated_utc=excluded.updated_utc""",
            (adapter,name,sid,digest,payload,run_id))


def refresh(config, database, stage_root, backup_root, apply=False):
    cfg = adapter_config(config)
    run_id = timestamp()
    stage_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    stage = (stage_root / run_id).resolve()
    stage.mkdir(mode=0o700)
    LOG.info("run=%s mode=%s stage=%s", run_id, "queue only" if apply else "dry-run", stage)
    report = {"run_id": run_id, "mode": "queue_only" if apply else "dry_run", "adapters": {}}
    conn = None
    try:
        prepared = {}
        for item in cfg:
            name = item["id"]
            prepared[name] = run_adapter(item, stage / name, config.resolve().parent)
        if apply and not database.is_file():
            raise ValueError("apply needs an existing SQLite database; run the app's database setup first")
        if database.is_file():
            conn = db_connect(database, "rw" if apply else "ro")
            conn.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
        results = {}
        for item in cfg:
            name = item["id"]
            records, checksum = prepared[name]
            changes = plan(name, previous(conn, name), records, item.get("max_drop_fraction", 0.10))
            totals = dict.fromkeys(("new", "changed", "missing", "reappeared"), 0)
            with (stage / name / "changes.jsonl").open("w", encoding="utf-8") as diff:
                for (source, sid), kind, before, after in changes:
                    totals[kind] += 1
                    diff.write(canonical({"source_name": source, "source_record_id": sid, "event": kind,
                                          "before": json.loads(before[1]) if before else None,
                                          "after": json.loads(after[1]) if after else None}) + "\n")
            report["adapters"][name] = {"rows": len(records), "sha256": checksum, **totals}
            results[name] = changes
        if apply:
            # Writer reservation established above; online backup observes the pre-write snapshot.
            report["backup"] = str(backup_existing(database, backup_root, run_id))
            for stmt in SCHEMA:
                conn.execute(stmt)
            for name, (records, _) in prepared.items():
                write_changes(conn, name, results[name], records, run_id)
            conn.commit()
        report["state"] = "queued" if apply else "preview"
    except BaseException as e:
        if conn is not None and conn.in_transaction:
            conn.rollback()
        report.update(state="failed", error=str(e))
        raise
    finally:
        if conn is not None:
            conn.close()
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    LOG.info("run=%s results=%s", run_id, canonical(report["adapters"]))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path, help="trusted local adapter config")
    parser.add_argument("--db", type=Path, default=Path("data/data.db"))
    parser.add_argument("--stage-root", type=Path, default=Path("data/refresh-stage"))
    parser.add_argument("--backup-root", type=Path, default=Path("data/backups"))
    parser.add_argument("--apply", action="store_true", help="write only refresh snapshot and pending review tables")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        report = refresh(args.config, args.db, args.stage_root, args.backup_root, args.apply)
    except (OSError, ValueError, KeyError, sqlite3.Error, csv.Error) as e:
        LOG.error("%s", e)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

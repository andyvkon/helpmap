"""Owner-authorized review-only CSV intake. No production path and no publish operation."""
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import db
from app.resource_categories import LABELS, canonicalize
from app.security import require_admin

router = APIRouter()
STAGING_DB = Path("/srv/helpmap-staging/data/data.db")
STATES = set("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split())
PENDING = "REVIEW_ONLY_RELEASE_PENDING"
REQUIRED = {"source_record_id", "category", "title", "state", "city", "address", "zip", "lat", "lng", "source_name", "source_url", "location_kind", "preview_review"}
FIELDS = ("source_record_id", "category", "title", "state", "city", "address", "zip", "lat", "lng", "phone", "source_name", "source_url", "location_kind", "preview_review", "last_checked")
class Intake(BaseModel):
    csv_text: str = Field(min_length=1, max_length=2_000_000)
    preview_digest: str = Field(default="", max_length=64)

def staging_only():
    # The database is an external symlink on Staging. Never accept a caller path.
    if db.DB_PATH.resolve() != STAGING_DB or not STAGING_DB.is_file():
        raise HTTPException(404, "Staging review intake is unavailable")

def key(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").casefold())

def source_key(row):
    return (key(row["source_name"]), str(row["source_record_id"] or "").strip().casefold())

def location_key(row):
    return (canonicalize(str(row["category"] or "")), key(row["address"]), key(row["city"]))

def title_key(row):
    return (canonicalize(str(row["category"] or "")), key(row["title"]), key(row["address"]))

def valid_url(value):
    try:
        u = urlsplit(value)
        return u.scheme in {"http", "https"} and bool(u.hostname) and u.username is None and u.password is None
    except ValueError:
        return False

def parse_csv(text):
    try:
        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
        headers = reader.fieldnames or []
        if not REQUIRED.issubset(headers) or len(headers) != len(set(headers)):
            raise HTTPException(422, "Unexpected review CSV header")
        rows = []
        for i, raw in enumerate(reader, 2):
            if i > 2001:
                raise HTTPException(422, "Maximum 2,000 rows per batch")
            if None in raw or any(value is None for value in raw.values()):
                raise HTTPException(422, f"Malformed CSV row {i}")
            r = {f: str(raw.get(f, "") or "").strip() for f in FIELDS}
            rows.append((i, r))
        if not rows:
            raise HTTPException(422, "CSV is empty")
        return rows
    except csv.Error:
        raise HTTPException(422, "Invalid CSV")

def validate(r):
    if r["preview_review"] != PENDING:
        return "hold or unapproved review status"
    if r["category"] not in LABELS or r["category"] in {"domestic-violence", "shelter"}:
        return "unsupported or protected category"
    if r["category"] == "emergency-shelter" and r["location_kind"] != "public_shelter_intake":
        return "public intake not established"
    if r["state"] not in STATES or not re.fullmatch(r"\d{5}(?:-\d{4})?", r["zip"]):
        return "invalid state or ZIP"
    if not all(r[f] for f in ("title", "address", "city", "source_name", "source_record_id")) or not valid_url(r["source_url"]):
        return "missing source or address"
    if any(len(r[f]) > 1000 for f in FIELDS):
        return "field too long"
    try:
        r["lat"], r["lng"] = float(r["lat"]), float(r["lng"])
        if not (18 <= r["lat"] <= 72 and -180 <= r["lng"] <= -60):
            return "coordinates outside accepted US envelope"
    except (ValueError, OverflowError):
        return "invalid coordinates"
    return None

def plan(conn, text):
    seen_source, seen_location, seen_title = set(), set(), set()
    for row in conn.execute("SELECT source_name,source_record_id,category,title,address,city FROM grants"):
        if row["source_name"] and row["source_record_id"]:
            seen_source.add(source_key(row))
        if row["address"] and row["city"]:
            seen_location.add(location_key(row))
        if row["address"] and row["title"]:
            seen_title.add(title_key(row))
    # Also honor the separate provenance ledger, if previously imported there.
    for row in conn.execute("SELECT source_name,source_record_id FROM resource_source_records"):
        seen_source.add(source_key(row))
    candidates, outcome = [], []
    for line, row in parse_csv(text):
        reason = validate(row)
        if reason:
            outcome.append([line, "held", reason])
            continue
        sk, lk, tk = source_key(row), location_key(row), title_key(row)
        if sk in seen_source or lk in seen_location or tk in seen_title:
            outcome.append([line, "duplicate", "existing or repeated source/address"])
            continue
        seen_source.add(sk)
        seen_location.add(lk)
        seen_title.add(tk)
        candidates.append(row)
        outcome.append([line, "new_draft", ""])
    counts = {k: sum(o[1] == k for o in outcome) for k in ("new_draft", "duplicate", "held")}
    digest = hashlib.sha256(json.dumps([hashlib.sha256(text.encode()).hexdigest(), outcome], separators=(",", ":")).encode()).hexdigest()
    return candidates, {"rows": len(outcome), **counts, "preview_digest": digest, "outcomes": outcome}

def backup_database():
    folder = STAGING_DB.parent / "review-backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink() or folder.resolve() != folder:
        raise RuntimeError("Backup directory must not be a symlink")
    folder.chmod(0o700)
    fd, name = tempfile.mkstemp(prefix="before-review-", suffix=".sqlite", dir=folder)
    os.close(fd)
    with closing(sqlite3.connect(STAGING_DB.as_uri() + "?mode=ro", uri=True)) as src, closing(sqlite3.connect(name)) as dest:
        src.backup(dest)
        if dest.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError("Backup failed integrity check")
    return Path(name).name

@router.post("/v2/staging/review-import/preview", dependencies=[Depends(require_admin)])
def preview(payload: Intake):
    staging_only()
    with closing(db.get_conn()) as conn:
        conn.execute("BEGIN")
        _, stats = plan(conn, payload.csv_text)
        return stats

@router.post("/v2/staging/review-import/apply", dependencies=[Depends(require_admin)])
def apply(payload: Intake):
    staging_only()
    if not re.fullmatch(r"[0-9a-f]{64}", payload.preview_digest):
        raise HTTPException(422, "Preview this exact batch first")
    with closing(db.get_conn()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            candidates, stats = plan(conn, payload.csv_text)
            if payload.preview_digest != stats["preview_digest"]:
                raise HTTPException(409, "Batch changed; preview again")
            if not candidates:
                conn.rollback()
                return {**stats, "inserted": 0}
            backup = backup_database()
            before = conn.execute("SELECT count(*) FROM grants WHERE status='published'").fetchone()[0]
            now = datetime.now(timezone.utc).isoformat()
            for r in candidates:
                fields = ("source_record_id", "category", "title", "state", "city", "address", "zip", "lat", "lng", "phone", "source_name", "source_url")
                cur = conn.execute("INSERT INTO grants (" + ",".join(fields) + ",status,summary,url,imported_at) VALUES (" + ",".join("?" for _ in range(len(fields)+4)) + ")", [r[f] for f in fields]+["draft", "Preliminary review only. Confirm details and release rights before publishing.", r["source_url"], now])
                conn.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)", (cur.lastrowid, r["source_name"], r["source_record_id"], json.dumps(r, ensure_ascii=False)))
            if conn.execute("SELECT count(*) FROM grants WHERE status='published'").fetchone()[0] != before or conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Import integrity check failed")
            conn.commit()
            return {**stats, "inserted": len(candidates), "backup": backup}
        except Exception:
            conn.rollback()
            raise

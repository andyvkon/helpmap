"""Disabled-by-default, private signed-review quarantine. Never serves file bytes."""
import base64
import binascii
import hashlib
import json
import os
import sqlite3
import stat
import time
from contextlib import closing
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError
from starlette.concurrency import run_in_threadpool

from app import db
from app.community_reviews import check_origin
from app.security import require_admin

router = APIRouter()
MAX_FILE = 1024 * 1024
MAX_ENCODED = 4 * ((MAX_FILE + 2) // 3)
MAX_BODY = MAX_ENCODED + 1024
MAX_FILES = 100
MAX_PER_REVIEW = 2
WINDOW = 600
WINDOW_CAP = 10


class Upload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    submission_id: UUID
    upload_id: UUID
    media_type: Literal["application/pdf", "image/png", "image/jpeg"]
    content: str = Field(min_length=4, max_length=MAX_ENCODED)
    consent: StrictBool


def quarantine_conn():
    # Only an explicit operator config activates ingestion. The directory must be
    # private, owned by the serving user and outside the source/static directory.
    configured = os.environ.get("HELPMAP_REVIEW_QUARANTINE_DIR")
    if not configured:
        raise HTTPException(503, "Attachment quarantine unavailable")
    root = Path(configured)
    project = Path(__file__).resolve().parents[1]
    try:
        resolved = root.resolve(strict=True)
        if not root.is_absolute() or root != resolved or resolved.is_relative_to(project):
            raise OSError
        s = root.stat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.geteuid() or (s.st_mode & 0o077):
            raise OSError
        # Create a private DB file with no link traversal. SQLite may create
        # journal files within the mode-0700 directory; never mount this path.
        path = root / "quarantine.sqlite3"
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid() or st.st_mode & 0o077 or st.st_nlink != 1:
                raise OSError
        finally:
            os.close(fd)
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        conn.execute("""CREATE TABLE IF NOT EXISTS review_quarantine (
            id TEXT PRIMARY KEY, upload_id TEXT NOT NULL UNIQUE, review_id INTEGER NOT NULL,
            media_type TEXT NOT NULL, sha256 TEXT NOT NULL, size_bytes INTEGER NOT NULL,
            received_at INTEGER NOT NULL, consent_version TEXT NOT NULL,
            scan_state TEXT NOT NULL DEFAULT 'not_scanned' CHECK(scan_state='not_scanned'),
            content BLOB NOT NULL
        )""")
        conn.commit()
        return conn
    except (OSError, sqlite3.Error):
        raise HTTPException(503, "Attachment quarantine unavailable")


def decode_file(item):
    if item.submission_id.version != 4 or item.upload_id.version != 4 or item.consent is not True:
        raise HTTPException(422, "Invalid attachment submission")
    try:
        content = base64.b64decode(item.content, validate=True)
    except (ValueError, binascii.Error):
        raise HTTPException(422, "Invalid attachment encoding")
    if not content or len(content) > MAX_FILE:
        raise HTTPException(413, "Attachment too large")
    matches = {
        "application/pdf": content.startswith(b"%PDF-") and content.rstrip().endswith(b"%%EOF"),
        "image/png": content.startswith(b"\x89PNG\r\n\x1a\n") and content.endswith(b"IEND\xaeB\x60\x82"),
        "image/jpeg": content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9"),
    }
    if not matches[item.media_type]:
        raise HTTPException(415, "Attachment signature mismatch")
    # Header checks are NOT malware detection or a valid file-format proof.
    return content


def ingest(item):
    content = decode_file(item)
    digest = hashlib.sha256(content).hexdigest()
    now = int(time.time())
    with closing(db.get_conn()) as reviews:
        row = reviews.execute("SELECT id,kind,payload,state FROM community_reviews WHERE submission_id=?",
                              (str(item.submission_id),)).fetchone()
        if not row or row["kind"] != "expert" or row["state"] != "pending":
            raise HTTPException(404, "Eligible pending expert review not found")
        p = json.loads(row["payload"])
        if not (p.get("evidence_use_consent") is True and p.get("attachment_consent") is True
                and p.get("evidence_consent_version") == "private-owner-counsel-uscis-v1"):
            raise HTTPException(403, "Separate evidence and attachment consent required")
        with closing(quarantine_conn()) as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")
                old = conn.execute("SELECT review_id,sha256,media_type FROM review_quarantine WHERE upload_id=?",
                                   (str(item.upload_id),)).fetchone()
                if old:
                    if (old["review_id"],old["sha256"],old["media_type"]) != (row["id"],digest,item.media_type):
                        raise HTTPException(409, "Upload ID already used")
                    return {"ok": True, "state": "quarantined_not_scanned"}
                if conn.execute("SELECT 1 FROM review_quarantine WHERE review_id=? AND sha256=?", (row["id"],digest)).fetchone():
                    raise HTTPException(409, "Duplicate attachment")
                if (conn.execute("SELECT COUNT(*) FROM review_quarantine").fetchone()[0] >= MAX_FILES or
                    conn.execute("SELECT COUNT(*) FROM review_quarantine WHERE review_id=?", (row["id"],)).fetchone()[0] >= MAX_PER_REVIEW or
                    conn.execute("SELECT COUNT(*) FROM review_quarantine WHERE received_at>=?", (now-WINDOW,)).fetchone()[0] >= WINDOW_CAP):
                    raise HTTPException(429, "Attachment quarantine limit reached")
                conn.execute("""INSERT INTO review_quarantine(id,upload_id,review_id,media_type,sha256,size_bytes,
                             received_at,consent_version,content) VALUES(?,?,?,?,?,?,?,?,?)""",
                             (str(uuid4()),str(item.upload_id),row["id"],item.media_type,digest,len(content),
                              now,p["evidence_consent_version"],content))
                conn.commit()
                return {"ok": True, "state": "quarantined_not_scanned"}
            except sqlite3.Error:
                raise HTTPException(503, "Attachment quarantine unavailable")
            finally:
                if conn.in_transaction:
                    conn.rollback()


@router.post("/v2/reviews/quarantine", status_code=201, include_in_schema=False)
async def receive(request: Request):
    # No public upload UI until operator-approved scanner, retention and redaction.
    if not os.environ.get("HELPMAP_REVIEW_QUARANTINE_DIR"):
        raise HTTPException(503, "Attachment quarantine unavailable")
    check_origin(request)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            raise HTTPException(413, "Attachment too large")
        body.extend(chunk)
    try:
        item = Upload.model_validate_json(bytes(body))
    except ValidationError:
        raise HTTPException(422, "Invalid attachment submission")
    return await run_in_threadpool(ingest, item)


@router.get("/v2/admin/reviews/quarantine", dependencies=[Depends(require_admin)], include_in_schema=False)
def quarantine_metadata(response: Response, limit: int = Query(30, ge=1, le=50)):
    response.headers["Cache-Control"] = "no-store"
    with closing(quarantine_conn()) as conn:
        rows = conn.execute("""SELECT id,review_id,media_type,sha256,size_bytes,received_at,scan_state
                             FROM review_quarantine ORDER BY received_at DESC, id DESC LIMIT ?""", (limit,)).fetchall()
    return {"items": [dict(row) for row in rows]}

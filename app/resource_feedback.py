"""Anonymous accuracy feedback; deliberately separate from publication and verification."""
import json
import re
import sqlite3
import time
from contextlib import closing
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app import db
from app.security import require_admin
from app.staging_review_import import STAGING_DB
from app.staging_preview import scope as staging_scope

router = APIRouter()
# JSON only, small capped request body, never persist IP addresses or browser identifiers.
MAX_BYTES = 4096
WINDOW_SECONDS = 600
RESOURCE_LIMIT = 30
GLOBAL_LIMIT = 300
Reason = Literal["contact", "services", "cost_eligibility", "closed", "hours", "other"]
ALLOWED_ORIGINS = {"https://staging.myhelpmap.com", "https://myhelpmap.com", "https://www.myhelpmap.com"}


class Feedback(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    resource_id: int = Field(strict=True, gt=0, le=2**63-1)
    submission_id: UUID
    accurate: bool = Field(strict=True)
    reasons: list[Reason] = Field(default_factory=list, max_length=6)
    note: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def validate_answer(self):
        if self.submission_id.version != 4:
            raise ValueError("Invalid submission ID")
        if self.accurate and (self.reasons or self.note):
            raise ValueError("Yes cannot contain a correction")
        if not self.accurate and not self.reasons:
            raise ValueError("Choose a correction reason")
        if len(set(self.reasons)) != len(self.reasons):
            raise ValueError("Duplicate reasons")
        # Obvious contact details are unnecessary for this queue. This is not a PII detector.
        if re.search(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|(?:\d[\s().-]*){7,}", self.note):
            raise ValueError("Please do not include personal contact information")
        return self


def resource_is_visible(conn, resource_id):
    base = "SELECT 1 FROM grants WHERE id=? AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180 AND (lat<>0 OR lng<>0) AND "
    if conn.execute(base + "status='published'", (resource_id,)).fetchone():
        return True
    if db.DB_PATH.resolve() == STAGING_DB:
        return conn.execute(base + staging_scope(conn), (resource_id,)).fetchone() is not None
    return False


@router.post("/v2/resources/feedback", status_code=201)
async def add_feedback(request: Request):
    # No cross-site submission, query-string token, form POST, or reflected payload.
    if request.headers.get("origin") not in ALLOWED_ORIGINS or request.headers.get("sec-fetch-site") not in (None, "same-origin"):
        raise HTTPException(403, "Same-origin feedback required")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "JSON required")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Feedback too large")
        body.extend(chunk)
    try:
        payload = Feedback.model_validate_json(bytes(body))
    except ValidationError:
        raise HTTPException(422, "Invalid feedback; choose a reason and omit personal information")
    return await run_in_threadpool(store_feedback, payload)


def store_feedback(payload):
    # The transaction serializes rate limits and idempotency even across workers.
    with closing(db.get_conn()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            if not resource_is_visible(conn, payload.resource_id):
                raise HTTPException(404, "Resource not found")
            sub = str(payload.submission_id)
            existing = conn.execute("SELECT resource_id,accurate,reasons,note FROM resource_feedback WHERE submission_id=?", (sub,)).fetchone()
            reasons = json.dumps(sorted(payload.reasons), separators=(",", ":"))
            values = (payload.resource_id, int(payload.accurate), reasons, payload.note)
            if existing:
                if tuple(existing) != values:
                    raise HTTPException(409, "Submission already used")
                return {"ok": True}
            now = int(time.time())
            recent = now - WINDOW_SECONDS
            if (conn.execute("SELECT COUNT(*) FROM resource_feedback WHERE created_at>=?", (recent,)).fetchone()[0] >= GLOBAL_LIMIT or
                conn.execute("SELECT COUNT(*) FROM resource_feedback WHERE resource_id=? AND created_at>=?", (payload.resource_id,recent)).fetchone()[0] >= RESOURCE_LIMIT):
                raise HTTPException(429, "Too many feedback submissions; try again later")
            conn.execute("""INSERT INTO resource_feedback(submission_id,resource_id,accurate,reasons,note,created_at)
                            VALUES (?,?,?,?,?,?)""", (sub, *values, now))
            conn.commit()
            return {"ok": True}
        except sqlite3.OperationalError:
            raise HTTPException(503, "Feedback temporarily unavailable")
        finally:
            if conn.in_transaction:
                conn.rollback()


@router.get("/v2/admin/feedback", dependencies=[Depends(require_admin)])
def list_feedback(limit: int = Query(50, ge=1, le=100), before: int | None = Query(None, gt=0, le=2**63-1), reviewed: bool = False):
    where = "f.reviewed_at IS NOT NULL" if reviewed else "f.reviewed_at IS NULL"
    params = []
    if before is not None:
        where += " AND f.id<?"
        params.append(before)
    with closing(db.get_conn()) as conn:
        count = conn.execute("SELECT COUNT(*) FROM resource_feedback f WHERE " + where, params).fetchone()[0]
        rows = conn.execute("""SELECT f.id,f.resource_id,f.accurate,f.reasons,f.note,f.created_at,f.reviewed_at,
                              g.title,g.category,g.status,g.state,g.city FROM resource_feedback f
                              LEFT JOIN grants g ON g.id=f.resource_id WHERE """ + where +
                            " ORDER BY f.id DESC LIMIT ?", [*params,limit]).fetchall()
    return {"remaining": count, "items": [dict(r, reasons=json.loads(r["reasons"])) for r in rows]}


@router.patch("/v2/admin/feedback/{feedback_id}/reviewed", dependencies=[Depends(require_admin)])
def mark_reviewed(feedback_id: int = Path(gt=0, le=2**63-1)):
    with closing(db.get_conn()) as conn:
        changed = conn.execute("UPDATE resource_feedback SET reviewed_at=COALESCE(reviewed_at,?) WHERE id=?",
                               (int(time.time()),feedback_id)).rowcount
        if not changed:
            raise HTTPException(404, "Feedback not found")
        conn.commit()
    return {"ok": True}

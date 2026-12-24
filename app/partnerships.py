"""Private, opt-in partnership inbox. No resource DB changes or outbound messages."""
import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from starlette.concurrency import run_in_threadpool

from app.resource_feedback import ALLOWED_ORIGINS
from app.security import require_evidence_export_owner
from app.partnership_store import connect, init_private_db, purge_expired, RETENTION

router = APIRouter()
MAX_BYTES = 4096
WINDOW = 600
GLOBAL_LIMIT = 20
CONTACT_LIMIT = 3
CONTACT_WINDOW = 3600
CONSENT_VERSION = "2026-12-private-partnership-v1"


def require_clean_text(value):
    # Conservative filters, not a guarantee of personal-data detection.
    if re.search(r"[<>\x00-\x08\x0b\x0c\x0e-\x1f]|https?://|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|(?:\d[\s().-]*){7,}",value,re.I):
        raise ValueError("Use only concise professional text; no links or contact details here")
    return value


class Proposal(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    submission_id: UUID
    name: str=Field(min_length=2,max_length=100)
    organization: str=Field(min_length=2,max_length=120)
    email: str=Field(min_length=5,max_length=180)
    proposal: str=Field(min_length=20,max_length=1000)
    consent: bool=Field(strict=True)
    website: str=Field(default="",max_length=0)  # inert honeypot; not retained

    @model_validator(mode="after")
    def check(self):
        if self.submission_id.version != 4 or self.consent is not True:
            raise ValueError("Explicit consent required")
        if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,63}",self.email):
            raise ValueError("Use a valid contact email")
        for value in (self.name,self.organization,self.proposal):
            require_clean_text(value)
        return self


@router.get("/v2/partnerships/status")
def availability():
    """No counts, paths or private data; the actual service checks inbox accessibility."""
    try:
        with closing(connect()) as conn:
            conn.execute("SELECT 1 FROM partnership_inbox LIMIT 1").fetchone()
        return {"available": True}
    except (OSError,RuntimeError,sqlite3.Error):
        raise HTTPException(503,"Partnership inbox temporarily unavailable")


@router.post("/v2/partnerships",status_code=201)
async def submit(request: Request):
    if request.headers.get("origin") not in ALLOWED_ORIGINS or request.headers.get("sec-fetch-site") not in (None,"same-origin"):
        raise HTTPException(403,"Same-origin request required")
    if request.headers.get("content-type","").split(";")[0].strip().lower()!="application/json":
        raise HTTPException(415,"JSON required")
    body=bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>MAX_BYTES:
            raise HTTPException(413,"Request too large")
        body.extend(chunk)
    try:
        payload=Proposal.model_validate_json(bytes(body))
    except ValidationError:
        raise HTTPException(422,"Invalid proposal; omit sensitive or unnecessary personal details")
    return await run_in_threadpool(store,payload)


def store(payload):
    values=(payload.name,payload.organization,payload.email.lower(),payload.proposal)
    fingerprint=hashlib.sha256(json.dumps([v.casefold() for v in values],ensure_ascii=False).encode()).hexdigest()
    now=int(time.time())
    try:
        with closing(connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            purge_expired(conn,now)
            previous=conn.execute("SELECT fingerprint FROM partnership_inbox WHERE submission_id=?",(str(payload.submission_id),)).fetchone()
            if previous:
                if previous[0]!=fingerprint:raise HTTPException(409,"Submission ID already used")
                return {"ok":True}
            if conn.execute("SELECT 1 FROM partnership_inbox WHERE fingerprint=?",(fingerprint,)).fetchone():
                raise HTTPException(409,"Similar proposal already received")
            if (conn.execute("SELECT COUNT(*) FROM partnership_inbox WHERE created_at>?",(now-WINDOW,)).fetchone()[0]>=GLOBAL_LIMIT or
                conn.execute("SELECT COUNT(*) FROM partnership_inbox WHERE email=? AND created_at>?",(values[2],now-CONTACT_WINDOW)).fetchone()[0]>=CONTACT_LIMIT):
                raise HTTPException(429,"Too many submissions; try later",headers={"Retry-After":"600"})
            conn.execute("""INSERT INTO partnership_inbox(submission_id,name,organization,email,proposal,consent_version,fingerprint,created_at)
                          VALUES (?,?,?,?,?,?,?,?)""",(str(payload.submission_id),*values,CONSENT_VERSION,fingerprint,now))
        return {"ok":True}
    except (OSError,RuntimeError,sqlite3.Error):
        raise HTTPException(503,"Partnership inbox temporarily unavailable")


@router.get("/v2/admin/partnerships",dependencies=[Depends(require_evidence_export_owner)])
def inbox(limit: int=Query(30,ge=1,le=50),before: int|None=Query(None,gt=0,le=2**63-1)):
    try:
        with closing(connect()) as conn,conn:
            conn.execute("BEGIN IMMEDIATE")
            purge_expired(conn,int(time.time()))
            rows=conn.execute("""SELECT id,name,organization,email,proposal,consent_version,created_at,reviewed_at
                FROM partnership_inbox WHERE (? IS NULL OR id<?) ORDER BY id DESC LIMIT ?""",(before,before,limit+1)).fetchall()
        return {"items":[dict(row) for row in rows[:limit]],"next_before":rows[limit-1]["id"] if len(rows)>limit else None}
    except (OSError,RuntimeError,sqlite3.Error):
        raise HTTPException(503,"Partnership inbox temporarily unavailable")


@router.patch("/v2/admin/partnerships/{entry_id}/reviewed",dependencies=[Depends(require_evidence_export_owner)])
def mark_reviewed(entry_id:int=Path(gt=0,le=2**63-1)):
    try:
        with closing(connect()) as conn,conn:
            conn.execute("BEGIN IMMEDIATE")
            purge_expired(conn,int(time.time()))
            changed=conn.execute("UPDATE partnership_inbox SET reviewed_at=COALESCE(reviewed_at,?) WHERE id=?",(int(time.time()),entry_id)).rowcount
        if not changed:raise HTTPException(404,"Proposal not found")
        return {"ok":True}
    except (OSError,RuntimeError,sqlite3.Error):
        raise HTTPException(503,"Partnership inbox temporarily unavailable")

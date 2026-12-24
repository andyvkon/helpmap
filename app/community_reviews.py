"""Consent-based community/expert reviews; distinct from resource accuracy feedback."""
import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError, model_validator
from starlette.concurrency import run_in_threadpool

from app import db
from app.resource_feedback import ALLOWED_ORIGINS, resource_is_visible
from app.nearby_resources import SHAREABLE_CATEGORIES
from app.security import require_review_moderator, require_evidence_export_owner

router = APIRouter()
MAX_BYTES = 16_384
WINDOW = 600
GLOBAL_LIMIT = 50
KIND_LIMIT = 35
REPEAT_WINDOW = 30 * 86400
DIMENSIONS = {"architecture", "data_quality", "performance", "scalability", "security", "privacy",
              "accessibility", "user_experience", "practical_value", "public_benefit"}
# Keep public-link-safe map categories in sync, retaining legacy broad categories
# for anonymous platform experience. Do not automatically expose protected
# resource types (e.g. domestic violence, mental health or childcare).
CATEGORIES = SHAREABLE_CATEGORIES | frozenset({"housing", "emergency-shelter", "refugee", "other"})
FLAGS = {"identity", "credentials", "independence", "interaction", "outcome"}


def ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS community_reviews(
        id INTEGER PRIMARY KEY, submission_id TEXT NOT NULL UNIQUE,
        kind TEXT NOT NULL CHECK(kind IN ('community','expert')),
        resource_id INTEGER REFERENCES grants(id),
        payload TEXT NOT NULL, fingerprint TEXT NOT NULL,
        created_at INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'pending'
            CHECK(state IN ('pending','approved','rejected','withdrawn')),
        moderated_at INTEGER, moderation_note TEXT NOT NULL DEFAULT '',
        verification TEXT NOT NULL DEFAULT '{}', verification_evidence TEXT NOT NULL DEFAULT ''
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reviews_time ON community_reviews(created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reviews_state ON community_reviews(state,id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reviews_fingerprint ON community_reviews(fingerprint,created_at)")
    conn.commit()


def init_reviews():
    with closing(db.get_conn()) as conn:
        ensure_schema(conn)


def safe_text(value):
    # No guarantee of PII detection; explicit warning and moderation supplement this.
    if re.search(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|(?:\d[\s().-]*){7,}|https?://|<[^>]+>", value):
        raise ValueError("Do not include contacts, documents, links or markup")
    return value


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    submission_id: UUID
    kind: Literal["community", "expert"]
    resource_id: int | None = Field(default=None, strict=True, gt=0, le=2**63-1)
    text: str = Field(min_length=15, max_length=2000)
    rating: int | None = Field(default=None, strict=True, ge=1, le=5)
    category: str | None = None
    found: bool | None = Field(default=None, strict=True)
    received_help: bool | None = Field(default=None, strict=True)
    public_consent: bool = Field(strict=True)
    identity_consent: bool = Field(default=False, strict=True)
    evidence_use_consent: bool = Field(default=False, strict=True)
    attachment_consent: bool = Field(default=False, strict=True)
    name: str = Field(default="", max_length=100)
    role: str = Field(default="", max_length=100)
    organization: str = Field(default="", max_length=100)
    profile: str = Field(default="", max_length=180)
    qualifications: str = Field(default="", max_length=300)
    review_date: date | None = None
    project_version: str = Field(default="", max_length=100)
    method: str = Field(default="", max_length=800)
    independence: Literal["independent", "not_independent", "unspecified"] = "unspecified"
    conflicts: str = Field(default="", max_length=250)
    shortcomings: str = Field(default="", max_length=600)
    recommendations: str = Field(default="", max_length=600)
    dimensions: dict[str, StrictInt] = Field(default_factory=dict, max_length=10)

    @model_validator(mode="after")
    def validate_review(self):
        if self.submission_id.version != 4:
            raise ValueError("Invalid submission ID")
        if self.category is not None and self.category not in CATEGORIES:
            raise ValueError("Invalid category")
        identity = (self.name, self.role, self.organization, self.profile, self.qualifications)
        for s in (self.text, self.name, self.role, self.organization, self.qualifications, self.method,
                  self.conflicts, self.shortcomings, self.recommendations, self.project_version):
            safe_text(s)
        if self.profile and not re.fullmatch(r"https://(?:www\.)?(?:linkedin\.com/in|github\.com)/[a-zA-Z0-9_.-]+/?", self.profile):
            raise ValueError("Profile must be a public LinkedIn or GitHub profile URL")
        if not self.identity_consent and any(identity):
            raise ValueError("Identity data requires specific opt-in")
        if self.identity_consent and (not self.public_consent or not self.name):
            raise ValueError("Public identity consent requires named, publicly consented review")
        if self.attachment_consent and not self.evidence_use_consent:
            raise ValueError("Attachments require separate evidence-use consent")
        if self.kind == "community":
            if self.evidence_use_consent or self.attachment_consent:
                raise ValueError("Expert-only evidence consent")
            if any((self.role, self.organization, self.profile, self.qualifications, self.review_date, self.project_version,
                    self.method, self.conflicts, self.shortcomings, self.recommendations, self.dimensions)) or self.independence != "unspecified":
                raise ValueError("Expert-only information")
        else:
            if self.resource_id is not None or self.category is not None or self.found is not None or self.received_help is not None or self.rating is not None:
                raise ValueError("Community-only information")
            if not self.review_date or self.review_date > date.today() or not self.project_version or not self.method:
                raise ValueError("Expert review date, version and method are required")
            if set(self.dimensions) - DIMENSIONS or any(type(v) is not int or not 1 <= v <= 5 for v in self.dimensions.values()):
                raise ValueError("Invalid expert ratings")
        return self


class Moderation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    state: Literal["approved", "rejected", "withdrawn"]
    note: str = Field(default="", max_length=300)
    verification: dict[str, StrictBool] = Field(default_factory=dict, max_length=5)
    evidence: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def validate_decision(self):
        safe_text(self.note)
        safe_text(self.evidence)
        if set(self.verification) - FLAGS:
            raise ValueError("Unknown verification indicator")
        if any(self.verification.values()) and (self.state != "approved" or len(self.evidence) < 15):
            raise ValueError("Verification requires an approved review and private evidence record")
        return self


def check_origin(request):
    if request.headers.get("origin") not in ALLOWED_ORIGINS or request.headers.get("sec-fetch-site") not in (None,"same-origin"):
        raise HTTPException(403, "Same-origin review required")
    if request.headers.get("content-type","").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "JSON required")


async def body_model(request, model):
    check_origin(request)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Review too large")
        body.extend(chunk)
    try:
        return model.model_validate_json(bytes(body))
    except ValidationError:
        raise HTTPException(422, "Invalid submission; check required fields and omit sensitive information")


def serialized(payload):
    fields = payload.model_dump(mode="json", exclude={"submission_id"})
    # Keep historical idempotency; old submissions implicitly declined evidence use.
    for key in ("evidence_use_consent", "attachment_consent"):
        if not fields[key]:
            fields.pop(key)
    if payload.evidence_use_consent:
        fields["evidence_consent_version"] = "private-owner-counsel-uscis-v1"
    return json.dumps(fields, sort_keys=True, separators=(",",":"))


def store(payload):
    encoded = serialized(payload)
    # Content-only fingerprint; never store IP, cookie, device or user agent.
    normalized = re.sub(r"\W+", "", payload.text.casefold())
    fingerprint = hashlib.sha256(f"{payload.kind}|{payload.resource_id}|{normalized}".encode()).hexdigest()
    now = int(time.time())
    with closing(db.get_conn()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("SELECT payload FROM community_reviews WHERE submission_id=?", (str(payload.submission_id),)).fetchone()
            if existing:
                if existing[0] != encoded:
                    raise HTTPException(409, "Submission already used")
                return {"ok": True, "state": "received"}
            if payload.resource_id and not resource_is_visible(conn,payload.resource_id):
                raise HTTPException(404,"Resource not found")
            if conn.execute("SELECT 1 FROM community_reviews WHERE fingerprint=? AND created_at>=?",
                            (fingerprint,now-REPEAT_WINDOW)).fetchone():
                raise HTTPException(409,"Similar review already received")
            if (conn.execute("SELECT COUNT(*) FROM community_reviews WHERE created_at>=?",(now-WINDOW,)).fetchone()[0]>=GLOBAL_LIMIT or
                conn.execute("SELECT COUNT(*) FROM community_reviews WHERE created_at>=? AND kind=?",(now-WINDOW,payload.kind)).fetchone()[0]>=KIND_LIMIT):
                raise HTTPException(429,"Too many submissions; try again later")
            conn.execute("""INSERT INTO community_reviews(submission_id,kind,resource_id,payload,fingerprint,created_at)
                         VALUES(?,?,?,?,?,?)""",(str(payload.submission_id),payload.kind,payload.resource_id,encoded,fingerprint,now))
            conn.commit()
            return {"ok": True,"state":"received"}
        except sqlite3.OperationalError:
            raise HTTPException(503,"Reviews temporarily unavailable")
        finally:
            if conn.in_transaction:
                conn.rollback()


@router.post("/v2/reviews",status_code=201)
async def submit_review(request: Request):
    return await run_in_threadpool(store,await body_model(request,Review))


def public_item(row):
    p=json.loads(row["payload"])
    # Identity fields must all disappear for anonymous entries.
    info={k:p.get(k) for k in ("kind","resource_id","text","rating","category","found","received_help",
                               "review_date","project_version","method","independence","conflicts","shortcomings","recommendations","dimensions")}
    if p["identity_consent"]:
        info.update({k:p[k] for k in ("name","role","organization","profile","qualifications")})
    info.update({"id":row["id"],"created_at":row["created_at"],"verification":json.loads(row["verification"])})
    return info


@router.get("/v2/reviews")
def public_reviews(request: Request,kind: Literal["community","expert"] | None = None,
                   limit:int=Query(30,ge=1,le=50),before:int|None=Query(None,gt=0,le=2**63-1),
                   resource_id: str|None=Query(None)):
    # A consented review must not make a guarded resource association public.
    # Preserve platform/expert reviews and ordinary published resource reviews,
    # but suppress the entire linked review (including text/identity), rather
    # than exposing protected resource IDs via the unscoped feed.
    categories=tuple(sorted(SHAREABLE_CATEGORIES))
    placeholders=",".join("?" for _ in categories)
    conditions=["r.state='approved'","json_extract(r.payload,'$.public_consent')=1",
                """(r.resource_id IS NULL OR EXISTS(SELECT 1 FROM grants g WHERE g.id=r.resource_id
                    AND g.status='published' AND g.lat BETWEEN -90 AND 90
                    AND g.lng BETWEEN -180 AND 180 AND (g.lat<>0 OR g.lng<>0)
                    AND trim(coalesce(g.title,''))<>''
                    AND trim(coalesce(g.address,''))<>''
                    AND lower(trim(g.category)) IN ("""+placeholders+")))"]
    args=list(categories)
    requested_ids=request.query_params.getlist("resource_id")
    if requested_ids:
        # Malformed, repeated, contradictory, private and unknown IDs all
        # return the same empty response; never echo raw query text or disclose existence.
        if (len(requested_ids)!=1 or kind=="expert" or
            not re.fullmatch(r"[1-9][0-9]{0,15}", resource_id or "") or int(resource_id)>2**53-1):
            return {"items":[]}
        conditions.append("r.kind='community' AND r.resource_id=?")
        args.append(int(resource_id))
    if kind:
        conditions.append("r.kind=?");args.append(kind)
    if before:
        conditions.append("r.id<?");args.append(before)
    with closing(db.get_conn()) as conn:
        rows=conn.execute("SELECT r.id,r.payload,r.created_at,r.verification FROM community_reviews r WHERE "+
                          " AND ".join(conditions)+" ORDER BY r.id DESC LIMIT ?",[*args,limit]).fetchall()
    return {"items":[public_item(r) for r in rows]}


@router.get("/v2/admin/reviews",dependencies=[Depends(require_review_moderator)])
def moderation_queue(state:Literal["pending","approved","rejected","withdrawn"]="pending",
                     limit:int=Query(30,ge=1,le=50),before:int|None=Query(None,gt=0,le=2**63-1)):
    with closing(db.get_conn()) as conn:
        where="state=?";args=[state]
        if before:
            where+=" AND id<?";args.append(before)
        rows=conn.execute("SELECT id,payload,created_at,state,moderated_at,moderation_note,verification,verification_evidence FROM community_reviews WHERE "+
                          where+" ORDER BY id DESC LIMIT ?",[*args,limit]).fetchall()
    return {"items":[dict(r,payload=json.loads(r["payload"]),verification=json.loads(r["verification"])) for r in rows]}


# A consent to publish a review is NOT consent to export it as evidence.
# This fail-closed pilot intentionally excludes private-only reviews: their
# independent evidence moderation needs a distinct workflow before release.
@router.get("/v2/admin/reviews/evidence-export", dependencies=[Depends(require_evidence_export_owner)], include_in_schema=False)
def expert_evidence_export(limit:int=Query(25,ge=1,le=50), before:int|None=Query(None,gt=0,le=2**63-1)):
    conditions=["kind='expert'", "state='approved'",
                "json_type(payload,'$.public_consent')='true'",
                "json_type(payload,'$.identity_consent')='true'",
                "length(trim(json_extract(payload,'$.name'))) > 0",
                "json_extract(payload,'$.evidence_use_consent')=1",
                "json_extract(payload,'$.evidence_consent_version')='private-owner-counsel-uscis-v1'",
                "json_extract(payload,'$.independence')='independent'",
                "(json_type(payload,'$.evidence_use_consent')='true')",
                "json_type(verification,'$.identity')='true'",
                "json_type(verification,'$.credentials')='true'",
                "json_type(verification,'$.independence')='true'",
                "length(trim(verification_evidence))>=15"]
    args=[]
    if before is not None:
        conditions.append("id<?"); args.append(before)
    with closing(db.get_conn()) as conn:
        rows=conn.execute("SELECT id,payload,created_at,moderated_at,verification FROM community_reviews WHERE "+
                          " AND ".join(conditions)+" ORDER BY id DESC LIMIT ?",[*args,limit+1]).fetchall()
    items=[]
    for row in rows[:limit]:
        p=json.loads(row["payload"])
        # Explicit allowlist: no submission UUID, fingerprints, raw private
        # references, identity without consent, internal notes or file bytes.
        record=public_item(row)
        record.update({"moderated_at":row["moderated_at"],
                       "evidence_consent_version":p["evidence_consent_version"],
                       "review_state":"approved",
                       "verification_basis":"Moderator-recorded independent review checks; not independently validated by HelpMap software."})
        items.append(record)
    return JSONResponse(
        {"schema":"helpmap-expert-evidence-v1",
         "exported_at_utc_epoch":int(time.time()),
         "scope":"Private owner-only export of approved, independently reviewed, expressly consented expert reviews. Not a legal conclusion or evidence of government endorsement.",
         "attachment_policy":"No attachment bytes or unscanned quarantine data included.",
         "items":items,
         "next_before":items[-1]["id"] if len(rows)>limit else None},
        headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer",
                 "Content-Disposition":'attachment; filename="helpmap-expert-evidence.json"'}
    )


@router.patch("/v2/admin/reviews/{review_id}",dependencies=[Depends(require_review_moderator)])
async def moderate(request:Request,review_id:int=Path(gt=0,le=2**63-1)):
    decision=await body_model(request,Moderation)
    return await run_in_threadpool(apply_decision,review_id,decision)


def apply_decision(review_id,decision):
    with closing(db.get_conn()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            row=conn.execute("SELECT payload,state FROM community_reviews WHERE id=?",(review_id,)).fetchone()
            if not row:
                raise HTTPException(404,"Review not found")
            p=json.loads(row["payload"])
            if row["state"]=="withdrawn":
                raise HTTPException(409,"Withdrawn reviews cannot be restored")
            if decision.state=="approved":
                if not p["public_consent"] or (p["resource_id"] and not resource_is_visible(conn,p["resource_id"])):
                    raise HTTPException(409,"Review lacks publication consent or resource is unavailable")
                if p["kind"]=="community" and any(decision.verification.get(k) for k in ("credentials","independence")):
                    raise HTTPException(422,"Expert verification only")
                if p["kind"]=="expert" and any(decision.verification.get(k) for k in ("interaction","outcome")):
                    raise HTTPException(422,"Community verification only")
            conn.execute("""UPDATE community_reviews SET state=?,moderation_note=?,moderated_at=?,verification=?,verification_evidence=?
                            WHERE id=?""",(decision.state,decision.note,int(time.time()),json.dumps(decision.verification),
                            decision.evidence,review_id))
            conn.commit()
            return {"ok":True,"state":decision.state}
        finally:
            if conn.in_transaction: conn.rollback()

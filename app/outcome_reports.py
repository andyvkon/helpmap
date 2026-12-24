"""Voluntary anonymous outcome reports, neither user analytics nor verified outcomes."""
from contextlib import closing
import time
import sqlite3
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.concurrency import run_in_threadpool

from app import db
from app.community_reviews import body_model
from app.security import require_review_moderator

router = APIRouter()
WINDOW = 600
GLOBAL_LIMIT = 30
MIN_PUBLIC_COUNT = 5
CONSENT_VERSION = "anonymous-aggregate-v1"
FIELDS = ("received_help", "found_training", "reported_employment")


def init_outcome_reports():
    with closing(db.get_conn()) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS outcome_reports(
            id INTEGER PRIMARY KEY,
            submission_id TEXT NOT NULL UNIQUE,
            received_help INTEGER CHECK(received_help IN (0,1)),
            found_training INTEGER CHECK(found_training IN (0,1)),
            reported_employment INTEGER CHECK(reported_employment IN (0,1)),
            consent_version TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            state TEXT NOT NULL DEFAULT 'pending'
                CHECK(state IN ('pending','approved','rejected','withdrawn')),
            moderated_at INTEGER,
            CHECK(received_help IS NOT NULL OR found_training IS NOT NULL OR reported_employment IS NOT NULL)
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_outcomes_time ON outcome_reports(created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_outcomes_state ON outcome_reports(state,id)")
        conn.commit()


class OutcomeReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    submission_id: UUID
    consent: bool = Field(strict=True)
    received_help: bool | None = Field(default=None, strict=True)
    found_training: bool | None = Field(default=None, strict=True)
    reported_employment: bool | None = Field(default=None, strict=True)

    @model_validator(mode="after")
    def validate_report(self):
        if self.submission_id.version != 4 or self.consent is not True:
            raise ValueError("Voluntary aggregate consent required")
        if all(getattr(self,field) is None for field in FIELDS):
            raise ValueError("Choose at least one answer")
        return self


class OutcomeDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: Literal["approved","rejected","withdrawn"]


def store(report):
    values = tuple(getattr(report, field) for field in FIELDS)
    now = int(time.time())
    with closing(db.get_conn()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("SELECT received_help,found_training,reported_employment FROM outcome_reports WHERE submission_id=?",
                                    (str(report.submission_id),)).fetchone()
            if existing:
                if tuple(existing) != values:
                    raise HTTPException(409,"Submission already used")
                return {"ok":True,"state":"received"}
            # A global window and random submission replay protection do not
            # identify a person. Identical yes/no answers may be genuine.
            if conn.execute("SELECT COUNT(*) FROM outcome_reports WHERE created_at>=?",(now-WINDOW,)).fetchone()[0] >= GLOBAL_LIMIT:
                raise HTTPException(429,"Too many submissions; try again later")
            conn.execute("""INSERT INTO outcome_reports(submission_id,received_help,found_training,
                         reported_employment,consent_version,created_at) VALUES(?,?,?,?,?,?)""",
                         (str(report.submission_id),*values,CONSENT_VERSION,now))
            conn.commit()
            return {"ok":True,"state":"received"}
        except sqlite3.OperationalError:
            raise HTTPException(503,"Outcome reporting temporarily unavailable")
        finally:
            if conn.in_transaction:
                conn.rollback()


@router.post("/v2/outcomes",status_code=201)
async def submit(request: Request):
    return await run_in_threadpool(store,await body_model(request,OutcomeReport))


@router.get("/v2/outcomes/summary")
def public_summary():
    with closing(db.get_conn()) as conn:
        row = conn.execute("""SELECT COUNT(*) AS reports,
                           COALESCE(SUM(received_help=1),0) AS received_help,
                           COALESCE(SUM(found_training=1),0) AS found_training,
                           COALESCE(SUM(reported_employment=1),0) AS reported_employment
                           FROM outcome_reports WHERE state='approved' AND consent_version=?""",
                           (CONSENT_VERSION,)).fetchone()
    # Round down to a five-report reporting band to avoid one-report changes.
    # Suppress all amounts below threshold; no denominators, IDs, dates or segments.
    counts = {field:(row[field]//MIN_PUBLIC_COUNT)*MIN_PUBLIC_COUNT
              if row[field] >= MIN_PUBLIC_COUNT else None for field in FIELDS}
    return {"state":"no_approved_reports" if not row["reports"] else "self_reported",
            "counts":counts,"minimum_reporting_band":MIN_PUBLIC_COUNT,
            "definition":"Lower bounds for approved affirmative anonymous self-reports only; not unique users, verified outcomes, referrals or measured causal effects."}


@router.get("/v2/admin/outcomes",dependencies=[Depends(require_review_moderator)])
def queue(state:Literal["pending","approved","rejected","withdrawn"]="pending",
          limit:int=Query(30,ge=1,le=50),before:int|None=Query(None,gt=0,le=2**63-1)):
    where="state=?";args=[state]
    if before:
        where+=" AND id<?";args.append(before)
    with closing(db.get_conn()) as conn:
        rows=conn.execute("SELECT id,received_help,found_training,reported_employment,state,created_at,moderated_at FROM outcome_reports WHERE "+where+
                          " ORDER BY id DESC LIMIT ?",[*args,limit]).fetchall()
    return {"items":[dict(row) for row in rows]}


def decide(report_id,decision):
    with closing(db.get_conn()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            row=conn.execute("SELECT state FROM outcome_reports WHERE id=?",(report_id,)).fetchone()
            if not row:
                raise HTTPException(404,"Report not found")
            if row["state"]=="withdrawn":
                raise HTTPException(409,"Withdrawn reports cannot be restored")
            conn.execute("UPDATE outcome_reports SET state=?,moderated_at=? WHERE id=?",
                         (decision.state,int(time.time()),report_id))
            conn.commit()
            return {"ok":True,"state":decision.state}
        except sqlite3.OperationalError:
            raise HTTPException(503,"Outcome reporting temporarily unavailable")
        finally:
            if conn.in_transaction:
                conn.rollback()


@router.patch("/v2/admin/outcomes/{report_id}",dependencies=[Depends(require_review_moderator)])
async def moderate(request:Request,report_id:int=Path(gt=0,le=2**63-1)):
    return await run_in_threadpool(decide,report_id,await body_model(request,OutcomeDecision))

"""Optional first-party aggregate event counting (no visitor records or identifiers).

All persisted data are validated event/category count totals in UTC hour buckets.
Operator activation requires a separate private SQLite path. No external service.
"""
import asyncio
from datetime import datetime, timezone
from contextlib import asynccontextmanager, closing, suppress
import os
from pathlib import Path
import sqlite3
import stat
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from starlette.concurrency import run_in_threadpool

from app import db
from app.resource_feedback import ALLOWED_ORIGINS

RETENTION_HOURS = 90 * 24
DEFAULT_WINDOW_HOURS = 30 * 24
LEGACY_RETENTION_HOURS = 30 * 24
MAX_BODY = 2048
MAX_BATCH = 50
MAX_HOURLY_EVENTS = 20000
APPLICATION_ID = 0x484D4147  # "HMAG"
CATEGORY_BUCKETS = frozenset(("all", "food", "jobs", "education", "tax-preparation", "utility", "clothing", "other"))
LANGUAGE_BUCKETS = frozenset(("en","es","uk","ru"))
CONTEXT_BUCKETS = {
    "viewport_view": frozenset(("compact","medium","large")),
    "arrival_view": frozenset(("direct_unknown","internal","search","social","external_other")),
    "state_select": frozenset("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split()),
}
EVENTS = frozenset(("map_view", "search_click", "category_select", "resource_detail_open",
                    "resource_website_click", "resource_phone_click","filter_use","search_no_results","language_select",*CONTEXT_BUCKETS))
ROOT = Path(__file__).resolve().parents[1]


class Count(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: str = Field(min_length=1, max_length=24)
    category: str = Field(min_length=1, max_length=20)
    count: int = Field(strict=True, ge=1, le=MAX_BATCH)

    @model_validator(mode="after")
    def allowlist(self):
        if self.event not in EVENTS:
            raise ValueError("Unsupported event")
        if self.event == "category_select":
            if self.category not in CATEGORY_BUCKETS:
                raise ValueError("Unsupported category")
        elif self.event == "language_select":
            if self.category not in LANGUAGE_BUCKETS: raise ValueError("Unsupported language")
        elif self.event in CONTEXT_BUCKETS:
            if self.category not in CONTEXT_BUCKETS[self.event]:
                raise ValueError("Unsupported context bucket")
        elif self.category != "all":
            raise ValueError("Unsupported dimension")
        return self


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    counts: list[Count] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def limits(self):
        if sum(v.count for v in self.counts) > MAX_BATCH:
            raise ValueError("Batch limit")
        if len({(v.event, v.category) for v in self.counts}) != len(self.counts):
            raise ValueError("Repeated event pair")
        return self


def configured_path():
    raw = os.environ.get("HELPMAP_ANALYTICS_DB", "")
    if not raw:
        return None
    p = Path(raw)
    try:
        # Parent must be canonical, precreated and service-private; files cannot be
        # symlinked or located in the repo, web tree, resource DB or linked alias.
        if (not p.is_absolute() or p.name != "aggregate-events.sqlite3" or p.resolve() != p
                or p.is_relative_to(ROOT) or p == db.DB_PATH.resolve()):
            return None
        info = p.parent.stat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            return None
        if p.exists():
            info = p.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1:
                return None
        return p
    except (OSError, RuntimeError):
        return None


def connect_existing(path, *, read_only=False, initialize=False):
    if path is None or not path.exists() or configured_path() != path:
        raise OSError("Analytics unavailable")
    uri = path.as_uri() + ("?mode=ro" if read_only else "?mode=rw")
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        application_id = conn.execute("PRAGMA application_id").fetchone()[0]
        if application_id != APPLICATION_ID:
            if (not initialize or application_id != 0 or
                    conn.execute("SELECT count(*) FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone()[0]):
                raise OSError("Analytics unavailable")
        return conn
    except (OSError, sqlite3.Error):
        conn.close()
        raise


def hour():
    return int(time.time() // 3600)


def cutoff(current):
    return current - RETENTION_HOURS + 1


def purge_legacy(conn, current):
    # Earlier consent disclosed 30 days. Do not migrate or extend those buckets.
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='aggregate_events'").fetchone():
        conn.execute("DELETE FROM aggregate_events WHERE utc_hour < ?",(current-LEGACY_RETENTION_HOURS+1,))

def initialize_and_purge():
    path = configured_path()
    if path is None:
        return False
    try:
        if not path.exists():
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
                os.close(fd)
            except FileExistsError:
                pass
        with closing(connect_existing(path, initialize=True)) as conn, conn:
            conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
            conn.execute("""CREATE TABLE IF NOT EXISTS aggregate_events_v2(
                 utc_hour INTEGER NOT NULL,
                 event TEXT NOT NULL,
                 category TEXT NOT NULL,
                 count INTEGER NOT NULL CHECK(count>0),
                 PRIMARY KEY(utc_hour,event,category)
            ) WITHOUT ROWID""")
            conn.execute("DELETE FROM aggregate_events_v2 WHERE utc_hour < ?", (cutoff(hour()),))
            purge_legacy(conn,hour())
        return True
    except (OSError, sqlite3.Error):
        return False


def ingest(batch):
    path = configured_path()
    current = hour()
    if path is None:
        raise HTTPException(503, "Analytics unavailable")
    try:
        with closing(connect_existing(path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute("DELETE FROM aggregate_events_v2 WHERE utc_hour < ?",(cutoff(current),))
                purge_legacy(conn,current)
                received = sum(v.count for v in batch.counts)
                existing = conn.execute(
                    "SELECT coalesce(sum(count),0) FROM aggregate_events_v2 WHERE utc_hour=?", (current,)
                ).fetchone()[0]
                if existing + received > MAX_HOURLY_EVENTS:
                    # Retention still applies; none of this batch is accepted.
                    conn.commit()
                    raise HTTPException(429, "Analytics capacity reached")
                conn.executemany("""INSERT INTO aggregate_events_v2(utc_hour,event,category,count)
                   VALUES(?,?,?,?) ON CONFLICT(utc_hour,event,category)
                   DO UPDATE SET count=count+excluded.count""",
                   ((current,v.event,v.category,v.count) for v in batch.counts))
                conn.commit()
            finally:
                if conn.in_transaction:
                    conn.rollback()
    except (OSError, sqlite3.Error):
        raise HTTPException(503, "Analytics unavailable")
    return {"ok": True}


def summary(window_hours=DEFAULT_WINDOW_HOURS):
    if type(window_hours) is not int or not 1 <= window_hours <= RETENTION_HOURS:
        raise ValueError("Invalid aggregate reporting window")
    path = configured_path()
    base = {
        "enabled": False,
        "status": "disabled",
        "retention_hours": RETENTION_HOURS,
        "window_hours": window_hours,
        "consent_version": "aggregate-v3-context-90day",
        "definitions": {
            "events": "Opt-in, client-reported event counts, not unique people, confirmed referrals, or job/assistance outcomes.",
            "categories": "Only broad non-sensitive categories; all other selections grouped as other. Small dimension cells (<5) suppressed.",
            "context": "V3 explicit opt-in adds coarse viewport class (not device model), arrival channel (not referrer URL/domain), and manually selected search states (not residence or user location). Known automated browser sessions are skipped in the client, not guaranteed bot exclusion. Existing v2 basic counts retain their original consent and retention; no migration or extended retention.",
            "daily_context": "Daily activity totals exclude the new context-only counters to preserve historical event comparability; viewport and arrival counts are not unique people or sessions.",
            "window": "Selected rolling UTC reporting window, at most 90 days of hourly aggregate counts; no raw events or individual sessions.",
            "limitations": "Untrusted client-reported counts may include retries, repeated actions, automation or spam; batched events may be lost. No individual identity, precise location, sensitive search terms, URL, or user-agent stored.",
            "retention": "V2 aggregate buckets purged after 90 days; v1 buckets retain their original 30-day rule and are not migrated. External infrastructure logs are separate.",
        },
    }
    if path is None:
        return base
    current = hour()
    try:
        start = current - window_hours + 1
        comparison_available = 2 * window_hours <= RETENTION_HOURS
        with closing(connect_existing(path, read_only=True)) as conn:
            rows = conn.execute("""SELECT utc_hour,event,category,count FROM aggregate_events_v2
                WHERE utc_hour BETWEEN ? AND ? ORDER BY utc_hour""",(start-window_hours if comparison_available else start,current)).fetchall()
    except (OSError, sqlite3.Error):
        return {**base,"status":"unavailable"}
    totals = {event:0 for event in sorted(EVENTS)}
    categories = {}
    languages = {}
    context_counts = {event:{} for event in CONTEXT_BUCKETS}
    daily = {}
    preceding = {event:0 for event in sorted(EVENTS)}
    observed_hour = None
    observed_count = 0
    for utc_hour,event,category,count in rows:
        # Defensive allowlist on read too (the file could be corrupted externally).
        if type(utc_hour) is not int or event not in EVENTS or type(count) is not int or count<=0:
            continue
        if event == "category_select":
            if category not in CATEGORY_BUCKETS: continue
        elif event == "language_select":
            if category not in LANGUAGE_BUCKETS: continue
        elif event in CONTEXT_BUCKETS:
            if category not in CONTEXT_BUCKETS[event]: continue
        elif category != "all": continue
        # The ingestion cap applies to the entire hour. Corrupt or externally
        # modified totals beyond it must not appear as measured activity.
        if utc_hour != observed_hour:
            observed_hour, observed_count = utc_hour, 0
        observed_count += count
        if observed_count > MAX_HOURLY_EVENTS:
            return {**base, "status":"unavailable"}
        if utc_hour < start:
            preceding[event] += count
            continue
        if event == "category_select": categories[category] = categories.get(category,0)+count
        if event == "language_select": languages[category] = languages.get(category,0)+count
        totals[event] += count
        if event in CONTEXT_BUCKETS:
            bucket=context_counts[event]
            bucket[category]=bucket.get(category,0)+count
            continue
        day = datetime.fromtimestamp(utc_hour * 3600,tz=timezone.utc).date().isoformat()
        daily[day] = daily.get(day,0)+count
    return {
        **base, "enabled": True, "status":"enabled",
        "event_counts": totals,
        "category_counts": {k:v for k,v in sorted(categories.items()) if v>=5},
        "small_category_buckets_suppressed": sum(v<5 for v in categories.values()),
        "language_counts": {k:v for k,v in sorted(languages.items()) if v>=5},
        "viewport_counts": {k:v for k,v in sorted(context_counts["viewport_view"].items()) if v>=5},
        "arrival_counts": {k:v for k,v in sorted(context_counts["arrival_view"].items()) if v>=5},
        "selected_state_counts": {k:v for k,v in sorted(context_counts["state_select"].items()) if v>=5},
        "small_context_buckets_suppressed": sum(v<5 for counts in context_counts.values() for v in counts.values()),
        "daily_activity_counts": [{"utc_date":k,"events":v if v>=5 else None} for k,v in sorted(daily.items())],
        "comparison_available": comparison_available,
        "previous_event_counts": preceding if comparison_available else None,
    }


@asynccontextmanager
async def lifespan(app):
    task = None
    if configured_path() is not None:
        await run_in_threadpool(initialize_and_purge)
        async def cleanup():
            while True:
                await asyncio.sleep(3600)
                await run_in_threadpool(initialize_and_purge)
        task = asyncio.create_task(cleanup())
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


router = APIRouter(lifespan=lifespan)


@router.get("/v2/analytics/config")
def config():
    # No secret, path, counts, or server information revealed.
    path = configured_path()
    try:
        with closing(connect_existing(path, read_only=True)) as conn:
            conn.execute("SELECT 1 FROM aggregate_events_v2 LIMIT 1").fetchone()
        return {"enabled": True}
    except (OSError, sqlite3.Error):
        return {"enabled": False}


@router.post("/v2/analytics/batch")
async def accept_batch(request: Request):
    if configured_path() is None:
        raise HTTPException(503,"Analytics unavailable")
    if request.headers.get("origin") not in ALLOWED_ORIGINS or request.headers.get("sec-fetch-site") not in (None,"same-origin"):
        raise HTTPException(403,"Same-origin analytics required")
    if request.headers.get("content-type","").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415,"JSON required")
    body=bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>MAX_BODY:
            raise HTTPException(413,"Analytics batch too large")
        body.extend(chunk)
    try:
        batch=Batch.model_validate_json(bytes(body))
    except ValidationError:
        # Do not echo untrusted content or parser details.
        raise HTTPException(422,"Invalid analytics batch")
    return await run_in_threadpool(ingest,batch)


if __name__ == "__main__":
    # Optional operator manual retention job, not a network call.
    raise SystemExit(0 if initialize_and_purge() else 1)

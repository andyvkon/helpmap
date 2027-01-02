"""Stage-only, opt-in, first-party session and coarse usage aggregates.
Session token hashes are never joined with activity, categories, IP or headers.
No visitor-location inference. SQLite is separate from resource and security DBs.
"""
from contextlib import closing
from pathlib import Path
from threading import Lock
import os, sqlite3, stat, time, hashlib, re
from fastapi import APIRouter, HTTPException, Request, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from starlette.concurrency import run_in_threadpool
from app import db
from app.security import require_control_center, require_evidence_export_owner

router = APIRouter()
_gate_lock=Lock()
_gate_tokens=12.0
_gate_last=time.monotonic()
def admit():
    global _gate_tokens,_gate_last
    with _gate_lock:
        now=time.monotonic()
        _gate_tokens=min(12.0,_gate_tokens+(now-_gate_last)*6)
        _gate_last=now
        if _gate_tokens<1:raise HTTPException(429,"Temporary analytics capacity")
        _gate_tokens-=1

STAGING_ROOT=Path("/srv/helpmap-staging")
STAGE_ORIGIN="https://staging.myhelpmap.com"
ROOT=Path(__file__).resolve().parents[1]
SECONDS=1800
MAX_BODY=2048
MAX_SESSIONS=4000
MAX_EVENTS_PER_HOUR=20000
RETENTION_HOURS=2160
APP_ID=0x484D5056
PAGES=frozenset(("map","resource","favorites","roadmap","impact","reviews","services","statistics","partnership"))
DIMENSIONS={"page_view":PAGES,"cost_filter":frozenset(("free","all")),
    "form_interaction":frozenset(("search","review","partnership","feedback")),
    "device_class":frozenset(("compact","medium","large"))}
class Count(BaseModel):
    model_config=ConfigDict(extra="forbid")
    event:str=Field(min_length=1,max_length=24)
    bucket:str=Field(min_length=1,max_length=24)
    count:int=Field(strict=True,ge=1,le=20)
    @model_validator(mode="after")
    def validate_bucket(self):
        if self.bucket not in DIMENSIONS.get(self.event,()): raise ValueError("invalid allowed bucket")
        return self
class Batch(BaseModel):
    model_config=ConfigDict(extra="forbid")
    counts:list[Count]=Field(min_length=1,max_length=12)
    @model_validator(mode="after")
    def limits(self):
        if sum(x.count for x in self.counts)>40 or len({(x.event,x.bucket) for x in self.counts})!=len(self.counts):
            raise ValueError("invalid batch")
        return self
class Heartbeat(BaseModel):
    model_config=ConfigDict(extra="forbid")
    token:str=Field(pattern=r"^[0-9a-f]{32}$")
    active:bool=Field(strict=True)
class Block(BaseModel):
    model_config=ConfigDict(extra="forbid")
    ip:str=Field(min_length=3,max_length=45)
    minutes:int=Field(strict=True,ge=1,le=1440)
    reason:str=Field(pattern=r"^(abuse|credential_attack|rate_limit_abuse|operator_review)$")
class Unblock(BaseModel):
    model_config=ConfigDict(extra="forbid")
    ip:str=Field(min_length=3,max_length=45)

def stage_guard():
    try:
        return os.getenv("HELPMAP_PRIVACY_STAGE_ONLY")=="staging" and db.DB_PATH.resolve().is_relative_to(STAGING_ROOT)
    except (OSError,RuntimeError): return False

def safe_private_file(path, *, optional=False):
    # lstat also rejects broken symlinks. WAL/SHM files must not redirect data.
    try: info=path.lstat()
    except FileNotFoundError:return optional
    return (stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid()
            and stat.S_IMODE(info.st_mode)==0o600 and info.st_nlink==1)

def safe_sidecars(path):
    return all(safe_private_file(Path(str(path)+suffix),optional=True)
               for suffix in ("-wal","-shm","-journal"))

def private_path(env,name):
    if not stage_guard(): return None
    raw=os.getenv(env,"")
    if not raw: return None
    p=Path(raw)
    try:
        if (not p.is_absolute() or p.name!=name or p.resolve()!=p or
            p.is_relative_to(ROOT) or p==db.DB_PATH.resolve()): return None
        s=p.parent.stat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o700: return None
        if not safe_private_file(p,optional=True) or not safe_sidecars(p): return None
        return p
    except (OSError,RuntimeError): return None

def analytics_path(): return private_path("HELPMAP_VISIT_METRICS_DB","privacy-metrics.sqlite3")
def connect(path,app_id,*,initialize=False):
    if path is None: raise OSError("unavailable")
    if initialize and not path.exists():
        try: os.close(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600))
        except FileExistsError: pass
    if not safe_private_file(path) or not safe_sidecars(path):
        raise OSError("Unsafe analytics/security database files")
    c=sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=.05)
    try:
        c.execute("PRAGMA busy_timeout=50")
        aid=c.execute("PRAGMA application_id").fetchone()[0]
        if aid!=app_id:
            if (not initialize or aid!=0 or c.execute("SELECT count(*) FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone()[0]): raise OSError("unavailable")
            c.execute(f"PRAGMA application_id={app_id}")
        if initialize: c.execute("PRAGMA journal_mode=WAL")
        # Reduce residual deleted records in SQLite pages; WAL is truncated
        # on bounded maintenance after a successful commit when readers permit.
        c.execute("PRAGMA secure_delete=ON")
        c.execute("PRAGMA journal_size_limit=0")
        return c
    except Exception: c.close();raise

def cleanup(c,now):
    c.execute("DELETE FROM active_session WHERE seen<?",(now-SECONDS,))
    c.execute("DELETE FROM session_totals WHERE hour<?",(now//3600-RETENTION_HOURS+1,))
    c.execute("DELETE FROM activity WHERE hour<?",(now//3600-RETENTION_HOURS+1,))

def checkpoint(c):
    # Busy readers can defer truncation; the 50ms timeout prevents delaying map work.
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")

def initialize():
    try:
        with closing(connect(analytics_path(),APP_ID,initialize=True)) as c,c:
            c.execute("CREATE TABLE IF NOT EXISTS active_session(token_hash BLOB PRIMARY KEY, seen INTEGER NOT NULL, active INTEGER NOT NULL CHECK(active IN(0,1))) WITHOUT ROWID")
            c.execute("CREATE INDEX IF NOT EXISTS session_seen ON active_session(seen)")
            c.execute("CREATE TABLE IF NOT EXISTS session_totals(hour INTEGER PRIMARY KEY, sessions INTEGER NOT NULL, active_seconds INTEGER NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS activity(hour INTEGER NOT NULL,event TEXT NOT NULL,bucket TEXT NOT NULL,n INTEGER NOT NULL,PRIMARY KEY(hour,event,bucket)) WITHOUT ROWID")
            cleanup(c,int(time.time()))
            c.commit()
            checkpoint(c)
        return True
    except (OSError,sqlite3.Error): return False

def pulse(msg, now=None):
    now=int(time.time()) if now is None else now
    key=hashlib.sha256(bytes.fromhex(msg.token)).digest()
    try:
        with closing(connect(analytics_path(),APP_ID)) as c,c:
            c.execute("BEGIN IMMEDIATE")
            cleanup(c,now)
            row=c.execute("SELECT seen,active FROM active_session WHERE token_hash=?",(key,)).fetchone()
            if row and now-row[0]<45: return
            new=0; duration=0
            if not row:
                if c.execute("SELECT count(*) FROM active_session").fetchone()[0]>=MAX_SESSIONS: return
                if not msg.active: return
                new=1
            elif msg.active and row[1] and 45<=now-row[0]<=90:
                duration=min(60,now-row[0])
            c.execute("INSERT INTO active_session VALUES(?,?,?) ON CONFLICT(token_hash) DO UPDATE SET seen=excluded.seen,active=excluded.active",(key,now,int(msg.active)))
            c.execute("INSERT INTO session_totals VALUES(?,?,?) ON CONFLICT(hour) DO UPDATE SET sessions=sessions+excluded.sessions,active_seconds=active_seconds+excluded.active_seconds",(now//3600,new,duration))
    except (OSError,sqlite3.Error): return  # best effort, never impede assistance

def ingest(batch,now=None):
    now=int(time.time()) if now is None else now
    try:
        with closing(connect(analytics_path(),APP_ID)) as c,c:
            c.execute("BEGIN IMMEDIATE")
            cleanup(c,now)
            h=now//3600
            n=c.execute("SELECT coalesce(sum(n),0) FROM activity WHERE hour=?",(h,)).fetchone()[0]
            if n+sum(x.count for x in batch.counts)>MAX_EVENTS_PER_HOUR:return
            c.executemany("INSERT INTO activity VALUES(?,?,?,?) ON CONFLICT(hour,event,bucket) DO UPDATE SET n=n+excluded.n",[(h,x.event,x.bucket,x.count) for x in batch.counts])
    except (OSError,sqlite3.Error): return

def summary(hours):
    base={"status":"disabled","definition":"Opt-in per-tab sessions, not unique people. Active minutes estimated from visible, recent interaction intervals. Visitor location unknown. Page/action/device counts are independent aggregates; cells below five suppressed."}
    if analytics_path() is None: return base
    try:
        with closing(connect(analytics_path(),APP_ID)) as c:
            now=int(time.time())
            h=now//3600-hours+1
            # Snapshot of recent opt-in active tabs, never raw records or hashes.
            recent=c.execute("SELECT count(*) FROM active_session WHERE seen BETWEEN ? AND ? AND active=1",(now-90,now)).fetchone()[0]
            n,s=c.execute("SELECT coalesce(sum(sessions),0),coalesce(sum(active_seconds),0) FROM session_totals WHERE hour>=?",(h,)).fetchone()
            by=c.execute("SELECT event,bucket,sum(n) FROM activity WHERE hour>=? GROUP BY event,bucket HAVING sum(n)>=5",(h,)).fetchall()
        return {**base,"status":"enabled","sessions":n if n>=5 else None,"active_minutes":round(s/60,1) if n>=5 else None,
            "recently_active_sessions":recent if recent>=5 else None,
            "page_action_device":[{"event":e,"bucket":b,"count":v} for e,b,v in by if b in DIMENSIONS.get(e,())],"visitor_region":"unknown"}
    except (OSError,sqlite3.Error): return {**base,"status":"unavailable"}

async def bounded_json(request,model,*,analytics_admission=False):
    if request.headers.getlist("origin")!=[STAGE_ORIGIN] or request.headers.get("sec-fetch-site") not in (None,"same-origin"):
        raise HTTPException(403,"Same-origin request required")
    if request.headers.get("content-type","").split(";")[0].lower().strip()!="application/json": raise HTTPException(415,"JSON required")
    if analytics_admission:admit()
    b=bytearray()
    async for chunk in request.stream():
        if len(b)+len(chunk)>MAX_BODY: raise HTTPException(413,"Payload too large")
        b.extend(chunk)
    try: return model.model_validate_json(bytes(b))
    except ValidationError: raise HTTPException(422,"Invalid payload")

@router.get("/api/v2/visit-metrics/config")
def config():
    p=analytics_path()
    try:
        with closing(connect(p,APP_ID)) as c: c.execute("SELECT 1 FROM session_totals LIMIT 1")
        return {"enabled":True}
    except (OSError,sqlite3.Error):return {"enabled":False}

@router.post("/api/v2/visit-metrics/pulse",status_code=204)
async def heartbeat(request:Request):
    if analytics_path() is None: raise HTTPException(503,"Unavailable")
    msg=await bounded_json(request,Heartbeat,analytics_admission=True)
    await run_in_threadpool(pulse,msg)

@router.post("/api/v2/visit-metrics/batch",status_code=204)
async def batch(request:Request):
    if analytics_path() is None: raise HTTPException(503,"Unavailable")
    msg=await bounded_json(request,Batch,analytics_admission=True)
    await run_in_threadpool(ingest,msg)

@router.get("/api/v2/control-center/visit-metrics",dependencies=[Depends(require_control_center)])
def read_summary(hours:int=Query(720,ge=1,le=RETENTION_HOURS)):
    return summary(hours)

import asyncio
from contextlib import asynccontextmanager,suppress
@asynccontextmanager
async def lifespan(app):
    from app import security_enforcement
    enabled=stage_guard()
    async def maintain():
        while True:
            await asyncio.sleep(300)
            await run_in_threadpool(initialize)
            await run_in_threadpool(security_enforcement.initialize)
    if enabled:
        await run_in_threadpool(initialize)
        await run_in_threadpool(security_enforcement.initialize)
    task=asyncio.create_task(maintain()) if enabled else None
    try:yield
    finally:
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):await task
router.lifespan_context=lifespan

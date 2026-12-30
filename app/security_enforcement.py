"""Optional Stage-only exact-IP control, separate from all analytics databases.
Do not enable until operator verifies trusted Uvicorn scope.client and proxy policy.
No forwarded header parsing, no automated blocking. Admin/health/static exempt.
"""
from contextlib import closing
import ipaddress, os, sqlite3, time
from threading import Lock
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from app.security import require_evidence_export_owner
from app.privacy_metrics import private_path,connect, bounded_json,Block,Unblock,stage_guard,checkpoint
router=APIRouter()
APP_ID=0x484D5343
TTL=86400
MAX_BLOCKS=256
MAX_LOGS=5000
# Block only exact anonymous read/visitor-metrics routes, never admin or health.
PUBLIC_PATHS=frozenset("/api/v2/"+x for x in ("resources/nearby","resources/viewport","resources/viewport-counts","resources/state-coverage","statistics","grants","visit-metrics/pulse","visit-metrics/batch"))
def canonical_ip(value):
    try:
        if "%" in value: return None
        ip=ipaddress.ip_address(value)
        if isinstance(ip,ipaddress.IPv6Address) and ip.ipv4_mapped: ip=ip.ipv4_mapped
        return str(ip) if ip.is_global and not ip.is_multicast else None
    except (TypeError,ValueError):return None
def client_ip(scope):
    # The ASGI trusted-peer scope is the ONLY input. Never trust XFF from browser.
    c=scope.get("client")
    return canonical_ip(c[0]) if c and len(c)>=1 else None
def owner_ips():
    raw=os.getenv("HELPMAP_SECURITY_OWNER_IPS","")
    items=[canonical_ip(v.strip()) for v in raw.split(",") if v.strip()]
    return frozenset(items) if items and all(items) else frozenset()
def security_path():
    if os.getenv("HELPMAP_SECURITY_TRUSTED_SCOPE")!="owner-verified" or not owner_ips(): return None
    return private_path("HELPMAP_SECURITY_DB","security-events.sqlite3")
def purge(c,now):
    c.execute("DELETE FROM incidents WHERE recorded<?",(now-TTL,))
    c.execute("DELETE FROM blocks WHERE expires<=?",(now,))
def initialize():
    try:
        with closing(connect(security_path(),APP_ID,initialize=True)) as c,c:
            c.execute("CREATE TABLE IF NOT EXISTS blocks(ip TEXT PRIMARY KEY,expires INTEGER NOT NULL,reason TEXT NOT NULL) WITHOUT ROWID")
            c.execute("CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY,recorded INTEGER NOT NULL,ip TEXT NOT NULL,kind TEXT NOT NULL)")
            c.execute("CREATE INDEX IF NOT EXISTS incident_time ON incidents(recorded)")
            purge(c,int(time.time()))
            c.commit()
            checkpoint(c)
        return True
    except (OSError,sqlite3.Error):return False
def log(c,ip,kind,now):
    # bounded security log; no paths, headers, request body or query.
    if c.execute("SELECT count(*) FROM incidents").fetchone()[0]>=MAX_LOGS:
        removed=c.execute("DELETE FROM incidents WHERE id=(SELECT min(id) FROM incidents WHERE kind NOT LIKE 'owner_%')").rowcount
        if not removed:
            if kind.startswith("owner_"):raise HTTPException(429,"Security audit capacity")
            return
    c.execute("INSERT INTO incidents(recorded,ip,kind) VALUES(?,?,?)",(now,ip,kind))
def note_incident(ip,kind):
    if not ip or kind not in ("blocked_request","public_rate_limit","protected_denial"):return
    try:
        now=int(time.time())
        with closing(connect(security_path(),APP_ID)) as c,c:
            c.execute("BEGIN IMMEDIATE")
            purge(c,now);log(c,ip,kind,now)
    except (OSError,sqlite3.Error):pass
def read_blocks():
    with closing(connect(security_path(),APP_ID)) as c:
        return dict(c.execute("SELECT ip,expires FROM blocks WHERE expires>?",(int(time.time()),)).fetchall())
def change(ip,minutes,reason,requester):
    ip=canonical_ip(ip)
    if not ip or not requester:raise HTTPException(400,"Invalid IP or requester")
    # Never add a block against owner/current IP. Removing one is safe and
    # must remain possible if the protected list or owner network changed.
    if minutes and (ip in owner_ips() or ip==requester):
        raise HTTPException(400,"Protected IP")
    try:
        now=int(time.time())
        with closing(connect(security_path(),APP_ID)) as c,c:
            c.execute("BEGIN IMMEDIATE");purge(c,now)
            if minutes:
                if c.execute("SELECT count(*) FROM blocks").fetchone()[0]>=MAX_BLOCKS and not c.execute("SELECT 1 FROM blocks WHERE ip=?",(ip,)).fetchone():raise HTTPException(429,"Block capacity")
                c.execute("INSERT INTO blocks VALUES(?,?,?) ON CONFLICT(ip) DO UPDATE SET expires=excluded.expires,reason=excluded.reason",(ip,now+minutes*60,reason))
                log(c,ip,"owner_block_"+reason,now)
            else:
                c.execute("DELETE FROM blocks WHERE ip=?",(ip,));log(c,ip,"owner_unblock",now)
    except (OSError,sqlite3.Error):raise HTTPException(503,"Security store unavailable")
    return {"ok":True}
class SecurityControlMiddleware:
    def __init__(self,app):
        self.app=app;self.staging=stage_guard();self.cache={};self.refresh_after=0;self.lock=Lock();self.last_log=0.0
    def block_snapshot(self,now):
        # A failed refresh never erases known active blocks. Expiry always respected.
        with self.lock:
            if now>=self.refresh_after:
                try:self.cache=read_blocks()
                except (OSError,sqlite3.Error):pass
                self.refresh_after=now+5
            return dict(self.cache)
    def sampled_log(self,ip,kind):
        # Global bounded optional security write rate, not an analytics identifier.
        with self.lock:
            now=time.monotonic()
            if now-self.last_log<.25:return
            self.last_log=now
        note_incident(ip,kind)
    async def __call__(self,scope,receive,send):
        if not self.staging or scope["type"]!="http" or os.getenv("HELPMAP_SECURITY_TRUSTED_SCOPE")!="owner-verified" or not owner_ips():
            return await self.app(scope,receive,send)
        # No DB/stat calls on unrelated static/admin requests except sampled denials.
        ip=client_ip(scope);path=scope.get("path","").rstrip("/")
        if not ip or ip in owner_ips():return await self.app(scope,receive,send)
        if path in PUBLIC_PATHS:
            now=time.time()
            blocks=await run_in_threadpool(self.block_snapshot,now) if now>=self.refresh_after else self.cache
            if blocks.get(ip,0)>time.time():
                await run_in_threadpool(self.sampled_log,ip,"blocked_request")
                return await JSONResponse({"detail":"Temporarily unavailable"},status_code=429,headers={"Cache-Control":"no-store","Retry-After":"60"})(scope,receive,send)
        status=None
        async def capture(message):
            nonlocal status
            if message["type"]=="http.response.start":status=message["status"]
            await send(message)
        try:await self.app(scope,receive,capture)
        finally:
            if path in PUBLIC_PATHS and status==429:await run_in_threadpool(self.sampled_log,ip,"public_rate_limit")
            elif path.startswith("/api/v2/admin/") and status in (401,403):await run_in_threadpool(self.sampled_log,ip,"protected_denial")

@router.get("/api/v2/admin/security-events",dependencies=[Depends(require_evidence_export_owner)])
def report():
    try:
        now=int(time.time())
        with closing(connect(security_path(),APP_ID)) as c:
            events=c.execute("SELECT recorded,ip,kind FROM incidents WHERE recorded>=? ORDER BY id DESC LIMIT 100",(now-TTL,)).fetchall()
            blocks=c.execute("SELECT ip,expires,reason FROM blocks WHERE expires>? ORDER BY expires LIMIT ?",(now,MAX_BLOCKS)).fetchall()
        return {"status":"enabled","retention_hours":24,"sampled":True,"events":[{"utc":t,"ip":i,"kind":k} for t,i,k in events],"blocks":[{"ip":i,"expires_utc":t,"reason":r} for i,t,r in blocks]}
    except (OSError,sqlite3.Error):return {"status":"disabled_or_unavailable"}
@router.post("/api/v2/admin/security-events/block",dependencies=[Depends(require_evidence_export_owner)])
async def block(request:Request):
    msg=await bounded_json(request,Block)
    return await run_in_threadpool(change,msg.ip,msg.minutes,msg.reason,client_ip(request.scope))
@router.post("/api/v2/admin/security-events/unblock",dependencies=[Depends(require_evidence_export_owner)])
async def unblock(request:Request):
    msg=await bounded_json(request,Unblock)
    return await run_in_threadpool(change,msg.ip,0,"operator_review",client_ip(request.scope))

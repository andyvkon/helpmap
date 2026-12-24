"""Read only the opt-in Staging host snapshot; never inspect host files from HTTP."""
import asyncio
from contextlib import asynccontextmanager,suppress
import json
import math
import os
try:
    import pwd
except ImportError:
    pwd=None
from pathlib import Path
import stat
import time

STAGING_SNAPSHOT = Path("/srv/helpmap-staging/monitor/host-health.json")
MAX_BYTES = 4096
MAX_AGE_SECONDS = 900
GAUGES = {
    "health_latency_ms": (0,600000),
    "load_1m_per_logical_cpu": (0,10000),
    "available_ram_percent": (0,100),
    "free_staging_filesystem_percent": (0,100),
}
BREACHES = frozenset({"api_unavailable"} | {f"{key}_{suffix}" for key in GAUGES for suffix in ("unavailable","threshold")})

def validated_snapshot(obj, now):
    if not isinstance(obj,dict) or set(obj)!={"scope","observed_at","metrics","breaches"} or obj["scope"]!="staging":
        raise ValueError("Invalid host snapshot")
    timestamp=obj["observed_at"]
    if type(timestamp) is not int or timestamp>now+30 or timestamp<now-MAX_AGE_SECONDS:
        raise ValueError("Host snapshot stale")
    m=obj["metrics"];breaches=obj["breaches"]
    if not isinstance(m,dict) or set(m)!=set(GAUGES)|{"http_success"} or type(m["http_success"]) is not bool:
        raise ValueError("Invalid host metrics")
    for key,(minimum,maximum) in GAUGES.items():
        v=m[key]
        if v is not None and (type(v) not in (int,float) or not minimum<=v<=maximum or not math.isfinite(v)):
            raise ValueError("Invalid metric")
    if not isinstance(breaches,list) or len(breaches)>len(BREACHES) or any(type(b) is not str or b not in BREACHES for b in breaches):
        raise ValueError("Invalid host indicators")
    return {"status":"fresh","observed_at":timestamp,"metrics":m,"breaches":breaches}

def read_snapshot(path=STAGING_SNAPSHOT, *, now=None):
    now=int(time.time()) if now is None else now
    if os.environ.get("HELPMAP_STAGING_HOST_MONITOR_ENABLED")!="1":
        return {"status":"not_enabled"}
    try:
        if path.resolve()!=path or path.name!="host-health.json":
            raise ValueError("Unexpected snapshot path")
        parent=path.parent.stat()
        if not stat.S_ISDIR(parent.st_mode) or parent.st_uid!=os.getuid() or stat.S_IMODE(parent.st_mode)!=0o700:
            raise ValueError("Unexpected snapshot directory")
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            info=os.fstat(f.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600
                or info.st_nlink!=1 or info.st_size>MAX_BYTES):
                raise ValueError("Unexpected snapshot file")
            raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("Oversized snapshot")
        return validated_snapshot(json.loads(raw),now)
    except (OSError,ValueError,RuntimeError):
        return {"status":"unavailable_or_stale"}


def is_dedicated_staging_process():
    """Fail closed outside the owner's explicit Staging checkout and worker account."""
    try:
        return (pwd is not None and Path(__file__).resolve().parents[1]==Path("/srv/helpmap-staging/app")
                and pwd.getpwuid(os.getuid()).pw_name=="helpmap-staging")
    except (OSError,KeyError,RuntimeError):
        return False

@asynccontextmanager
async def staging_host_lifespan(app):
    """Async, read-only Staging metrics; no file writes or outbound notifications."""
    app.state.staging_host_snapshot={"status":"not_enabled"}
    task=None
    if is_dedicated_staging_process():
        app.state.staging_host_snapshot={"status":"awaiting_first_sample"}
        async def collect():
            await asyncio.sleep(5)
            while True:
                try:
                    from scripts.staging_host_monitor import sample
                    metrics,breaches=await asyncio.to_thread(sample)
                    now=int(time.time())
                    app.state.staging_host_snapshot=validated_snapshot(
                        {"scope":"staging","observed_at":now,"metrics":metrics,"breaches":breaches},now)
                except (OSError,ValueError,RuntimeError,ImportError,ArithmeticError):
                    app.state.staging_host_snapshot={"status":"sample_unavailable"}
                await asyncio.sleep(300)
        task=asyncio.create_task(collect())
    try:
        yield
    finally:
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

def current_host_snapshot(app, *, now=None):
    now=int(time.time()) if now is None else now
    file_snapshot=read_snapshot(now=now)
    if file_snapshot.get("status")=="fresh":
        return file_snapshot
    snapshot=getattr(app.state,"staging_host_snapshot",{"status":"not_enabled"})
    if snapshot.get("status")=="fresh":
        if now-snapshot["observed_at"]<=MAX_AGE_SECONDS:
            return {**snapshot,"source":"dedicated_staging_worker"}
        return {"status":"unavailable_or_stale"}
    return snapshot if snapshot.get("status")!="not_enabled" else file_snapshot

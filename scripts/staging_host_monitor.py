"""Opt-in host and HTTP health checks for HelpMap Staging only (Linux)."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import sys
import stat
import tempfile
import time
from urllib.parse import urlencode

from scripts import staging_monitor as base

STAGING_ROOT = Path("/srv/helpmap-staging")
SNAPSHOT_PATH = STAGING_ROOT / "monitor" / "host-health.json"
RAM_LIMIT = 10.0
DISK_LIMIT = 10.0
LOAD_LIMIT = 1.5
LATENCY_LIMIT_MS = 1500.0


def memory_percent(path=Path("/proc/meminfo")):
    found = {}
    with path.open(encoding="ascii") as stream:
        for line in stream:
            field, _, raw = line.partition(":")
            if field in ("MemTotal", "MemAvailable"):
                units = raw.split()
                if len(units) != 2 or units[1] != "kB":
                    raise ValueError("invalid memory unit")
                found[field] = int(units[0])
    total, available = found.get("MemTotal", 0), found.get("MemAvailable", -1)
    if not 0 <= available <= total or total == 0:
        raise ValueError("invalid memory totals")
    return 100 * available / total


def filesystem_percent(path=STAGING_ROOT, usage=shutil.disk_usage):
    # The CLI cannot choose another path and must never fall back to '/'.
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Staging directory unavailable")
    disk = usage(path)
    return 100 * disk.free / disk.total


def sample(*, probe=base.probe, clock=time.monotonic, load=os.getloadavg,
           cpu_count=os.cpu_count, memory=memory_percent, disk=filesystem_percent):
    started = clock()
    healthy = probe()
    elapsed_ms = 1000 * (clock() - started)
    metrics = {"http_success": healthy}
    breaches = []
    if not healthy:
        breaches.append("api_unavailable")
    gauges = (
        ("health_latency_ms", lambda: elapsed_ms, LATENCY_LIMIT_MS, True),
        ("load_1m_per_logical_cpu", lambda: load()[0] / (cpu_count() or 0), LOAD_LIMIT, True),
        ("available_ram_percent", memory, RAM_LIMIT, False),
        ("free_staging_filesystem_percent", disk, DISK_LIMIT, False),
    )
    for name, read, limit, is_high in gauges:
        try:
            value = read()
            if not math.isfinite(value) or value < 0 or ("percent" in name and value > 100):
                raise ValueError("invalid metric")
        except (OSError, ValueError, ArithmeticError, IndexError):
            metrics[name] = None
            breaches.append(name + "_unavailable")
            continue
        metrics[name] = round(value, 2)
        breached = value >= limit if is_high else value <= limit
        if breached:
            breaches.append(name + "_threshold")
    return metrics, breaches


def sender(token, chat, opener=base.request):
    # Shared validation and no-proxy/no-redirect transport; no network is invoked here.
    base.telegram_sender(token, chat, opener)
    def send(healthy):
        text = ("HelpMap Staging host/API checks recovered." if healthy else
                "HelpMap Staging host/API checks need attention. Check the private monitor log.")
        body = urlencode({"chat_id": chat, "text": text}).encode()
        try:
            with opener(f"https://api.telegram.org/bot{token}/sendMessage", body) as response:
                return 200 <= response.status < 300 and json.loads(response.read(4096)).get("ok") is True
        except (OSError, ValueError, AttributeError, TimeoutError):
            return False
    return send


def write_snapshot(path, metrics, breaches, *, now=None):
    """Write only the service-private snapshot, atomic replacement; no raw details."""
    from app.host_metrics_snapshot import validated_snapshot
    now=int(time.time()) if now is None else now
    if path.resolve()!=path or path.name!="host-health.json":
        raise ValueError("Unexpected snapshot path")
    parent=path.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid!=os.getuid() or stat.S_IMODE(parent.st_mode)!=0o700:
        raise ValueError("Snapshot parent must be private")
    if path.exists():
        old=path.stat()
        if not stat.S_ISREG(old.st_mode) or old.st_uid!=os.getuid() or stat.S_IMODE(old.st_mode)!=0o600 or old.st_nlink!=1:
            raise ValueError("Unexpected existing snapshot")
    obj={"scope":"staging","observed_at":now,"metrics":metrics,"breaches":breaches}
    validated_snapshot(obj,now)
    with tempfile.NamedTemporaryFile("w",dir=path.parent,delete=False) as f:
        json.dump(obj,f,sort_keys=True);f.flush();os.fsync(f.fileno());name=f.name
    try:os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", required=True, type=Path)
    p.add_argument("--snapshot",action="store_true",help="Write private staging host-health snapshot")
    a = p.parse_args()
    if os.getenv("HELPMAP_STAGING_HOST_MONITOR_ENABLED") != "1":
        print('{"scope":"staging","host_monitor":"disabled"}')
        return 0
    try:
        if not STAGING_ROOT.is_dir() or STAGING_ROOT.is_symlink():
            raise ValueError("Staging directory unavailable")
        send = None
        if os.getenv("HELPMAP_TELEGRAM_ENABLED") == "1":
            send = sender(os.getenv("HELPMAP_TELEGRAM_TOKEN", ""), os.getenv("HELPMAP_TELEGRAM_CHAT_ID", ""))
        observed = {}
        def check():
            observed["metrics"], observed["breaches"] = sample()
            return not observed["breaches"]
        result = base.monitor(a.state, check=check, send=send)
        if a.snapshot:write_snapshot(SNAPSHOT_PATH,observed["metrics"],observed["breaches"])
        print(json.dumps({**result, **observed}, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError):
        print('{"scope":"staging","host_monitor":"configuration_or_state_error"}', file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

"""Bounded, process-local operational telemetry; never retain personal/request data.

This is an observability foundation, not a WAF, visitor analytics, or audit log.
Each API completion increments fixed status/latency buckets. The private endpoint
does not interrogate the resource database or expose host details.
"""
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, Request, Query

from app import db, aggregate_analytics, process_health, privacy_metrics
from app.security import require_control_center
from app.host_metrics_snapshot import current_host_snapshot, staging_host_lifespan
from app.security_signals import KEYS, query_indicators, outcome_indicators

router = APIRouter(lifespan=staging_host_lifespan)
SUMMARY_PATH = "/api/v2/control-center/summary"
# Fixed-size histogram; values at or below the given boundary count in one bin.
LATENCY_BOUNDARIES_MS = (1, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 30000, 60000)
# Only these fixed operational families are retained. Never include arbitrary
# paths, query values, geographic selections, tokens, IPs or visitor IDs.
MAP_READ_GROUPS = {
    "/api/v2/resources/nearby": "nearby",
    "/api/v2/resources/viewport": "viewport",
    "/api/v2/resources/viewport-counts": "viewport_counts",
    "/api/v2/resources/state-coverage": "state_coverage",
    "/api/v2/statistics": "national_statistics",
    "/api/v2/grants": "legacy_list",
}

def _histogram_percentile(histogram, count, q):
    if not count:
        return None
    threshold = ceil(count*q)
    running = 0
    for i, amount in enumerate(histogram):
        running += amount
        if running >= threshold:
            return LATENCY_BOUNDARIES_MS[i] if i < len(LATENCY_BOUNDARIES_MS) else None
    return None

def _latency_index(elapsed_ms):
    return next((i for i, bound in enumerate(LATENCY_BOUNDARIES_MS)
                 if elapsed_ms <= bound), len(LATENCY_BOUNDARIES_MS))


class ApiMetrics:
    """Thread-safe counters with constant memory, per app/worker lifetime."""

    def __init__(self):
        self._started_at = monotonic()
        self._lock = Lock()
        self._status_classes = {key: 0 for key in ("1xx", "2xx", "3xx", "4xx", "5xx", "other")}
        self._indicators = {code: 0 for code in (401, 403, 404, 405, 422, 429)}
        self._histogram = [0] * (len(LATENCY_BOUNDARIES_MS) + 1)
        self._completed = 0
        self._exceptions = 0
        self._summary_denials = 0
        self._security_signals={key:0 for key in KEYS}
        self._map_reads = {name: {"responses":0, "successful_responses":0,
            "responses_429":0, "exceptions":0,
            "success_histogram":[0]*(len(LATENCY_BOUNDARIES_MS)+1)}
            for name in MAP_READ_GROUPS.values()}

    def record(self, status: int | None, elapsed_ms: float, failed: bool, map_group=None):
        with self._lock:
            group = self._map_reads.get(map_group)
            if group is not None:
                if failed:
                    group["exceptions"] += 1
                if status is not None:
                    group["responses"] += 1
                    if 200 <= status < 300 and not failed:
                        group["successful_responses"] += 1
                        group["success_histogram"][_latency_index(elapsed_ms)] += 1
                    if status == 429:
                        group["responses_429"] += 1
            if failed:
                self._exceptions += 1
            if status is None:
                return
            self._completed += 1
            key = f"{status // 100}xx"
            self._status_classes[key if key in self._status_classes else "other"] += 1
            if status in self._indicators:
                self._indicators[status] += 1
            index = _latency_index(elapsed_ms)
            self._histogram[index] += 1

    def summary_denied(self):
        with self._lock:
            self._summary_denials += 1

    def note_security(self, signals):
        with self._lock:
            for key in set(signals):
                if key in self._security_signals:
                    self._security_signals[key]+=1

    def snapshot(self):
        with self._lock:
            completed = self._completed
            status_classes = dict(self._status_classes)
            indicators = {str(code): count for code, count in self._indicators.items()}
            histogram = tuple(self._histogram)
            exceptions = self._exceptions
            summary_denials = self._summary_denials
            security_signals=dict(self._security_signals)
            map_reads = {name:{**row, "success_histogram":tuple(row["success_histogram"])}
                         for name,row in self._map_reads.items()}
        def percentile(q):
            return _histogram_percentile(histogram,completed,q)
        map_read_metrics = {}
        for name,row in map_reads.items():
            hist=row.pop("success_histogram")
            row["success_latency_p95_upper_ms"]=_histogram_percentile(hist,row["successful_responses"],.95)
            row["success_latency_overflow_count"]=hist[-1]
            map_read_metrics[name]=row
        return {
            "passive_security_signals":security_signals,
            "map_read_group_metrics":map_read_metrics,
            "measurement_window": "since this application process initialized",
            "aggregation_scope": "one application worker; not traffic across workers or hosts",
            "uptime_seconds": int(max(0, monotonic() - self._started_at)),
            "api_responses_observed": completed,
            "http_status_classes": status_classes,
            "response_indicators": indicators,
            "application_exceptions_observed": exceptions,
            "control_center_authorization_denials": summary_denials,
            "response_latency_bucket_upper_ms": {label: percentile(q) for label, q in (
                ("p50", .50), ("p95", .95), ("p99", .99),
            )},
            "latency_overflow_count": histogram[-1],
            "definitions": {
                "response_indicators": "HTTP outcomes, not proof of malicious activity or unique visitors.",
                "latency": "Approximate upper histogram bounds for application response duration; null means no responses or percentile above the maximum observed bucket of 60 seconds.",
                "exceptions": "Application exceptions may overlap response counts; outer proxy/server failures are not necessarily observed.",
                "retention": "Fixed aggregate counters only; reset with worker process. No IP, user ID, raw URL/path, request body, query, cookies or headers retained.",
                "map_read_groups": "Six fixed GET operation families, not arbitrary URLs. Counts are application responses, not visitors. Successful-response p95 includes admission wait and excludes 429 and exceptions; null means no successes or above 60 seconds. 429 is an HTTP outcome, not necessarily an attack.",
                "coverage": "API responses that reach the process, excluding this summary route (its 401/403 authorization denials are counted separately); not reverse-proxy traffic, browser behavior, user sessions, or attack attribution.",
            },
        }


class ApiMetricsMiddleware:
    def __init__(self, app, metrics: ApiMetrics):
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or not scope["path"].startswith("/api/")
        ):
            return await self.app(scope, receive, send)
        is_summary = scope["path"].rstrip("/") in {SUMMARY_PATH, "/api/v2/owner-dashboard/summary"}
        hints=query_indicators(scope.get("query_string",b""))
        started = monotonic()
        status = None
        failed = False

        async def capture_status(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture_status)
        except Exception:
            failed = True
            raise
        finally:
            self.metrics.note_security((*hints,*outcome_indicators(scope["path"],status)))
            # Do not record when no response or exception occurred (e.g. a cancelled request).
            if is_summary:
                if status in (401, 403):
                    self.metrics.summary_denied()
            elif status is not None or failed:
                group = MAP_READ_GROUPS.get(scope["path"].rstrip("/")) if scope.get("method") == "GET" else None
                self.metrics.record(status, max(0, (monotonic() - started) * 1000), failed, group)


@router.get("/v2/control-center/summary", dependencies=[Depends(require_control_center)])
def control_center_summary(request: Request, window_hours: int = Query(aggregate_analytics.DEFAULT_WINDOW_HOURS,ge=1,le=aggregate_analytics.RETENTION_HOURS)):
    result = request.app.state.api_metrics.snapshot()
    try:
        # The file size alone contains no configuration, path or record data.
        db_size = db.DB_PATH.stat().st_size
    except OSError:
        db_size = None
    event_summary = aggregate_analytics.summary(window_hours)
    host_snapshot=current_host_snapshot(request.app)
    process_snapshot=process_health.snapshot(db.DB_PATH.parent)
    return {
        **result,
        "resource_database_main_file_bytes": db_size,
        "resource_database_size_note": "Main SQLite file only; excludes WAL, backups and other files.",
        "visitor_analytics": "optional_distinct_tab_sessions_not_people",
        "visit_metrics": privacy_metrics.summary(window_hours),
        "anonymous_event_analytics": event_summary,
        "threat_detection": "passive_indicators_only",
        "host_monitoring": host_snapshot["status"],
        "host_snapshot": host_snapshot,
        "worker_process_health": process_snapshot,
        "worker_process_health_note": "Read-only point-in-time worker and data-volume observations; CPU seconds are cumulative since process start, RSS is process memory, descriptor count approximate. Not CloudWatch, host-wide monitoring, or actual user data. Shared data-volume capacity is not exclusive to HelpMap. Missing values are unavailable.",
        "mfa": "not_verified",
    }

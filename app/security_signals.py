"""Bounded passive security indicators. Not a WAF or an attack attribution system."""
import re
from urllib.parse import unquote_plus

# Examine only a bounded API query transiently, never persist/return the input.
MAX_QUERY_BYTES=4096
SQL_HINT=re.compile(r"\bunion\s+(?:all\s+)?select\b|\b(?:select|delete|update)\s+[^;]{0,80}\s+from\b|\bor\s+[01]\s*=\s*[01]\b",re.I)
XSS_HINT=re.compile(r"<\s*(?:script|iframe|svg)\b|javascript\s*:|\bon(?:error|load)\s*=",re.I)
KEYS=("possible_sql_pattern","possible_script_pattern","protected_route_denial","validation_rejection","rate_limit_response")

def query_indicators(query):
    if not isinstance(query,bytes) or len(query)>MAX_QUERY_BYTES:
        return ()
    value=unquote_plus(query.decode("ascii",errors="replace"))
    signals=[]
    if SQL_HINT.search(value):signals.append("possible_sql_pattern")
    if XSS_HINT.search(value):signals.append("possible_script_pattern")
    return tuple(signals)

def outcome_indicators(path,status):
    if not isinstance(path,str):return ()
    protected=path.startswith(("/api/v2/admin/","/api/v2/staging/review-import/")) or path.rstrip("/")=="/api/v2/control-center/summary"
    signals=[]
    if protected and status in (401,403):signals.append("protected_route_denial")
    if status==422:signals.append("validation_rejection")
    if status==429:signals.append("rate_limit_response")
    return tuple(signals)

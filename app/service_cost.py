"""Read-only classification of the exact service being offered, not eligibility/benefits.

There is no structured price in the current grants schema. Unknown stays unknown;
paid and possible co-pay are valid filter choices but have no evidence-backed
cohort yet. New pricing must come from an explicitly reviewed source policy.
"""
import re
from typing import Literal

ServiceCost = Literal["free", "paid", "copay"]
RETAIL = re.compile(r"\b(?:retailer|retail|grocery|supermarket|store|vendor|market|restaurant)\b", re.I | re.ASCII)
SNAP_OFFICE = re.compile(r"^Illinois DHS SNAP application office\b", re.I | re.ASCII)
HEAP = re.compile(r"\b(?:LIHEAP|HEAP|home energy assistance)\b", re.I | re.ASCII)
INTAKE = re.compile(r"\b(?:application|intake|eligibility|enrollment) (?:office|center|centre|site|clinic|agency)\b", re.I | re.ASCII)
IL_SNAP_URL = "https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5"
MA_HEAP_URL = "https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap"


def service_cost(category, title, state, source, url, source_id):
    """Match the map's exact provenance checks; no price/category inference."""
    cat = str(category or "").strip().lower()
    name = str(title or "").strip()
    source = str(source or "").strip()
    url = str(url or "").strip()
    state = str(state or "").upper()
    if not isinstance(source_id, (str, int, float)) or not str(source_id).strip() or len(str(source_id)) > 128:
        return "unknown"
    if not source or RETAIL.search(name):
        return "unknown"
    if cat == "snap" and state == "IL" and source == "Illinois Department of Human Services" and url == IL_SNAP_URL and SNAP_OFFICE.search(name):
        return "free"
    if cat == "utility" and state == "MA" and url == MA_HEAP_URL and HEAP.search(name) and INTAKE.search(name):
        return "free"
    return "unknown"


def add_service_filter(conn, where, selected):
    """No filter is a true no-op. Otherwise use one shared predicate before all counts/limits."""
    if not isinstance(selected, (list, tuple)) or not selected:
        return where
    # Do not claim any current record's paid/co-pay status without structured evidence.
    # This short-circuit also avoids scanning the catalog for currently empty cohorts.
    if "free" not in selected:
        return where + " AND 0"
    conn.create_function("hm_service_cost", 6, service_cost, deterministic=True)
    return where + " AND hm_service_cost(category,title,state,source_name,source_url,source_record_id)='free'"

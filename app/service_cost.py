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
SSA_URL = "https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html"
JOBCORPS_URL = "https://www.jobcorps.gov/api/location-search?query_type=get_all"
NY_WIC_URL = "https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx"
AUSTIN_WIC_URL = "https://www.austintexas.gov/health/wic-locations"
HEADSTART_URL = "https://www.arcgis.com/home/item.html?id=ce6b4b99b7644c54b52b70f15c8f9d11"
SSA_TITLE = re.compile(r"^Social Security field office[ \t]*[–-][ \t]*.+$", re.I | re.ASCII)
JOBCORPS_TITLE = re.compile(r"\bJob Corps\b", re.I | re.ASCII)
AUSTIN_WIC_TITLE = re.compile(r"\bWIC (?:Clinic|Center)\b", re.I | re.ASCII)
HEADSTART_TITLE = re.compile(r"\b(?:Early )?Head Start\b", re.I | re.ASCII)


def service_cost(category, title, state, source, url, source_id):
    """Match the map's exact provenance checks; no price/category inference."""
    # Evidence normalization is deliberately limited to ASCII edge whitespace.
    # Both clients and SQL read raw provenance fields before display formatting.
    clean = lambda value: str(value if value is not None else "").strip(" \t\r\n\f\v")
    cat = clean(category).lower()
    name = clean(title)
    source = clean(source)
    url = clean(url)
    state = str(state or "").upper()
    if type(source_id) not in (str, int, float):
        return "unknown"
    if type(source_id) in (int,float):
        if not (-2**53+1 <= source_id <= 2**53-1) or source_id != int(source_id):
            return "unknown"
        source_id=int(source_id)
    sid = str(source_id)
    if not re.fullmatch(r"[!-~]{1,128}", sid):
        return "unknown"
    if not source or not name or RETAIL.search(name):
        return "unknown"
    if cat == "snap" and state == "IL" and source == "Illinois Department of Human Services" and url == IL_SNAP_URL and SNAP_OFFICE.search(name):
        return "free"
    if cat == "utility" and state == "MA" and url == MA_HEAP_URL and HEAP.search(name) and INTAKE.search(name):
        return "free"
    if cat == "benefits" and source == "Social Security Administration" and url == SSA_URL and SSA_TITLE.fullmatch(name) and not any(c in name for c in "\r\n\u2028\u2029") and re.fullmatch(r"[A-Z0-9]{3}", sid):
        return "free"
    if cat == "jobs" and source == "U.S. Department of Labor / Job Corps" and url == JOBCORPS_URL and JOBCORPS_TITLE.search(name) and re.fullmatch(r"[0-9]+", sid):
        return "free"
    if cat == "wic" and state == "NY" and source == "New York State Department of Health" and url == NY_WIC_URL and re.fullmatch(r"[0-9]{3}-[0-9]{2}", sid):
        return "free"
    if cat == "wic" and state == "TX" and source == "Austin Public Health" and url == AUSTIN_WIC_URL and AUSTIN_WIC_TITLE.search(name) and re.fullmatch(r"[a-z]+(?:-[a-z]+)*", sid):
        return "free"
    if cat == "childcare" and source == "HHS Administration for Children and Families / Office of Head Start" and url == HEADSTART_URL and HEADSTART_TITLE.search(name) and re.fullmatch(r"[0-9]+", sid):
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

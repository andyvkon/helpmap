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

# Exact eight independently operator-checked evidence-backed CA candidates; Simi Valley donation ambiguous.
CA_FREE_CLINIC_URL = 'https://publish.data.ca.gov/dataset/licensed-healthcare-facility-listing'
CA_FREE_CLINIC_SOURCE = 'California HCAI Licensed Healthcare Facility Listing'
CA_FREE_CLINIC_NAMES = {
    '306014245': 'Order of Malta Clinic of Northern California',
    '306190383': 'Hollywood Sunset Free Clinic',
    '306300230': 'Lestonnac Free Clinic – Orange Main Clinic',
    '306384025': 'San Francisco Free Clinic',
    '306384231': 'Clinic by the Bay',
    '306404079': 'SLO Noor Clinic',
    '306414089': 'Samaritan House Free Clinic – San Mateo',
    '306414104': 'Samaritan House Free Clinic – Redwood City',
}

# Operator-confirmed CMS certified assister office identities (2026-12-23).
CMS_ENROLLMENT_SOURCE = 'CMS HealthCare.gov Find Local Help'
CMS_ENROLLMENT_URL = 'https://data.healthcare.gov/dataset/3ddf85bc-f71b-4417-b271-410cbf9e0905'
CMS_ENROLLMENT_OFFICES = {
    'cms-flh-nav:983461': ('TX', 'Health insurance enrollment help – Civic Heart Community Services (Houston)'),
    'cms-flh-nav:1067556': ('TX', 'Health insurance enrollment help – Light & Salt Association (Houston)'),
    'cms-flh-nav:1904174': ('MI', 'Health insurance enrollment help – Arab Community Center for Economic and Social Services (ACCESS) (Dearborn)'),
    'cms-flh-cac:990274': ('MI', 'Health insurance enrollment help – District Health Department #10 (Manistee)'),
    'cms-flh-cac:990275': ('MI', 'Health insurance enrollment help – District Health Department #10 (Ludington)'),
    'cms-flh-cac:990276': ('MI', 'Health insurance enrollment help – District Health Department #10 (Hart)'),
    'cms-flh-cac:990278': ('MI', 'Health insurance enrollment help – District Health Department #10 (Big Rapids)'),
    'cms-flh-cac:990282': ('MI', 'Health insurance enrollment help – District Health Department #10 (Grayling)'),
    'cms-flh-cac:57551': ('MI', 'Health insurance enrollment help – Health Department of Northwest Michigan (Bellaire)'),
}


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
    if cat == "free-clinics" and state == "CA" and source == CA_FREE_CLINIC_SOURCE and url == CA_FREE_CLINIC_URL and CA_FREE_CLINIC_NAMES.get(sid) == name:
        return "free"
    if cat == "health-insurance-enrollment" and source == CMS_ENROLLMENT_SOURCE and url == CMS_ENROLLMENT_URL and CMS_ENROLLMENT_OFFICES.get(sid) == (state, name):
        return "free"
    return "unknown"


SERVICE_COST_SQL = "hm_service_cost(category,title,state,source_name,source_url,source_record_id)"
COST_BUCKETS = ("free", "paid", "copay", "unknown")


def register_service_cost(conn):
    conn.create_function("hm_service_cost", 6, service_cost, deterministic=True)


def selected_service_costs(selected):
    if not isinstance(selected, (list, tuple)):
        return ()
    return tuple(x for x in COST_BUCKETS[:3] if x in selected)


def add_service_filter(conn, where, selected):
    """Filter the classified service price, not financial benefit or subsidy amount."""
    if not isinstance(selected, (list, tuple)) or not selected:
        return where
    accepted = selected_service_costs(selected)
    if not accepted:
        return where + " AND 0"
    # Only static whitelisted SQL literals. Future evidence-backed paid/co-pay
    # classifier cohorts automatically use the same predicate and count contract.
    register_service_cost(conn)
    return where + " AND " + SERVICE_COST_SQL + " IN (" + ",".join("'" + x + "'" for x in accepted) + ")"

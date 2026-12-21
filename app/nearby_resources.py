"""Read-only, bounded search of published map resources."""
import re
from math import asin, cos, degrees, isfinite, radians, sin, sqrt

from fastapi import APIRouter, HTTPException, Query

from app.db import get_conn
from app.staging_preview import scope as staging_scope
from app.resource_categories import LABELS, LEGACY_ALIASES, HOUSING_CATEGORIES

router = APIRouter()
EARTH_MILES = 3958.76
CATEGORY_PATTERN = "^(all|" + "|".join(map(re.escape, LABELS)) + ")$"


def distance_miles(lat, lng, other_lat, other_lng):
    dlat = radians(other_lat - lat)
    dlng = radians(other_lng - lng)
    a = sin(dlat / 2) ** 2 + cos(radians(lat)) * cos(radians(other_lat)) * sin(dlng / 2) ** 2
    return 2 * EARTH_MILES * asin(sqrt(min(1.0, max(0.0, a))))


def filter_categories(sql, params, selected):
    if selected:
        if "shelter" in selected:
            selected = tuple(dict.fromkeys((*selected, *HOUSING_CATEGORIES)))
        fragments = tuple(dict.fromkeys(alias for item in selected for alias in LEGACY_ALIASES.get(item, ())))
        selected_args = ",".join("?" for _ in selected)
        sql += f" AND (lower(trim(category)) IN ({selected_args})"
        params.extend(selected)
        if fragments:
            canonical_args = ",".join("?" for _ in LABELS)
            legacy_comparison = " OR ".join("lower(category) LIKE ?" for _ in fragments)
            sql += f" OR (lower(trim(category)) NOT IN ({canonical_args}) AND ({legacy_comparison}))"
            params.extend(LABELS)
            params.extend("%" + alias + "%" for alias in fragments)
        sql += ")"
    return sql, params


@router.get("/v2/resources/nearby")
def nearby_resources(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    radius: float = Query(default=10, gt=0, le=100),
    category: str = Query(default="all", pattern=CATEGORY_PATTERN),
    limit: int = Query(default=400, ge=1, le=500),
    categories: list[str] | None = Query(default=None, max_length=len(LABELS)),
    include_pending: bool = Query(default=False),
):
    if categories and (category != "all" or any(item not in LABELS for item in categories)):
        raise HTTPException(422, "Use either category or repeated canonical categories, without 'all' in categories.")
    selected = tuple(dict.fromkeys(categories or (() if category == "all" else (category,))))
    delta = radius / EARTH_MILES
    span = degrees(delta)
    params = [max(-90, lat - span), min(90, lat + span)]
    sql = """SELECT id, title, summary, lat, lng, category, working_hours,
               weekly_service_hours, url, address, source_name, source_url,
               source_record_id, phone, city, state, zip, verification_date, status
             FROM grants WHERE status = 'published'
             AND lat BETWEEN ? AND ? AND lng BETWEEN -180 AND 180"""
    # Longitude filter is omitted near poles; wrap bounds across the antimeridian.
    if abs(lat) + span < 90:
        span_lng = degrees(asin(min(1, sin(delta) / cos(radians(lat)))))
        left, right = lng - span_lng, lng + span_lng
        if left < -180:
            sql += " AND (lng >= ? OR lng <= ?)"
            params.extend((left + 360, right))
        elif right > 180:
            sql += " AND (lng >= ? OR lng <= ?)"
            params.extend((left, right - 360))
        else:
            sql += " AND lng BETWEEN ? AND ?"
            params.extend((left, right))
    sql, params = filter_categories(sql, params, selected)
    conn = get_conn()
    try:
        if include_pending:
            sql = sql.replace("status = 'published'", staging_scope(conn), 1)
        matches = []
        for row in conn.execute(sql, params):
            if not all(isinstance(row[k], (int, float)) and isfinite(row[k]) for k in ("lat", "lng")):
                continue
            miles = distance_miles(lat, lng, row["lat"], row["lng"])
            if miles <= radius:
                matches.append((miles, row["id"], row))
    finally:
        conn.close()
    matches.sort(key=lambda match: (match[0], match[1]))
    return {
        "total": len(matches),
        "truncated": len(matches) > limit,
        "resources": [dict(row, distance_miles=round(miles, 3)) for miles, _, row in matches[:limit]],
    }


@router.get("/v2/resources/viewport")
def viewport_resources(
    south: float = Query(ge=-90, le=90),
    north: float = Query(ge=-90, le=90),
    west: float = Query(ge=-180, le=180),
    east: float = Query(ge=-180, le=180),
    limit: int = Query(default=400, ge=1, le=500),
    categories: list[str] | None = Query(default=None, max_length=len(LABELS)),
    include_pending: bool = Query(default=False),
):
    """Return bounded public markers only; never send the complete national dataset."""
    width = (east - west) % 360
    if not (0 < north - south <= 12 and 0 < width <= 18):
        raise HTTPException(422, "Zoom in to request a smaller viewport.")
    if categories and any(item not in LABELS for item in categories):
        raise HTTPException(422, "Use canonical categories.")
    where = """ FROM grants WHERE status='published'
        AND lat BETWEEN ? AND ? AND lng BETWEEN -180 AND 180 AND (lat<>0 OR lng<>0)"""
    params = [south, north, west, east]
    where += " AND lng BETWEEN ? AND ?" if west < east else " AND (lng >= ? OR lng <= ?)"
    where, params = filter_categories(where, params, tuple(dict.fromkeys(categories or ())))
    fields = """id, title, summary, lat, lng, category, working_hours, weekly_service_hours,
        url, address, source_name, source_url, source_record_id, phone, city, state, zip, verification_date, status"""
    conn = get_conn()
    try:
        if include_pending:
            where = where.replace("status='published'", staging_scope(conn), 1)
        total = conn.execute("SELECT COUNT(*)" + where, params).fetchone()[0]
        rows = conn.execute("SELECT " + fields + where + " ORDER BY id LIMIT ?", [*params, limit]).fetchall()
        return {"total": total, "truncated": total > limit, "resources": [dict(row) for row in rows]}
    finally:
        conn.close()



@router.get("/v2/resources/state-coverage")
def state_coverage(
    categories: list[str] | None = Query(default=None, max_length=len(LABELS)),
    include_pending: bool = Query(default=False),
    state: str | None = Query(default=None, pattern=r"^[A-Z]{2}$"),
    limit: int = Query(default=400, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """Category-aware state counts or a page of exact-state results, not a radius."""
    from app.statistics import STATES_DC
    if categories and any(item not in LABELS for item in categories):
        raise HTTPException(422, "Use canonical categories.")
    if state is not None and state not in STATES_DC:
        raise HTTPException(422, "Use a US state or DC code.")
    where = """ FROM grants WHERE status='published'
        AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180 AND (lat<>0 OR lng<>0)"""
    where, params = filter_categories(where, [], tuple(dict.fromkeys(categories or ())))
    conn = get_conn()
    try:
        conn.execute("BEGIN")
        if include_pending:
            where = where.replace("status='published'", staging_scope(conn), 1)
        if state is None:
            rows = conn.execute("SELECT upper(trim(state)), COUNT(*)" + where + " GROUP BY 1", params)
            return {"states": [{"state": code, "count": count} for code, count in rows if code in STATES_DC]}
        where += " AND upper(trim(state))=?"
        params.append(state)
        total = conn.execute("SELECT COUNT(*)" + where, params).fetchone()[0]
        fields = """id, title, summary, lat, lng, category, working_hours, weekly_service_hours,
            url, address, source_name, source_url, source_record_id, phone, city, state, zip, verification_date, status"""
        rows = conn.execute("SELECT " + fields + where + " ORDER BY id LIMIT ? OFFSET ?", [*params, limit, offset])
        return {"state": state, "total": total, "offset": offset, "resources": [dict(row) for row in rows]}
    finally:
        conn.close()

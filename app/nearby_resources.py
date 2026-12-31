"""Read-only, bounded search of published map resources."""
import re
import json
from heapq import heappush, heapreplace
from collections import Counter
from math import asin, cos, degrees, isfinite, radians, sin, sqrt

from fastapi import APIRouter, HTTPException, Query, Path, Response
from pydantic import BaseModel, Field, StrictInt, field_validator

from app.db import get_conn
from app import staging_preview
from app.staging_preview import scope as staging_scope, identity as staging_identity
from app.staging_review_import import STATES as DIRECTION_STATES
from app.service_cost import (ServiceCost, add_service_filter, register_service_cost,
                              SERVICE_COST_SQL, COST_BUCKETS, selected_service_costs)
from app.resource_categories import LABELS, LEGACY_ALIASES, HOUSING_CATEGORIES

router = APIRouter()
EARTH_MILES = 3958.76
CATEGORY_PATTERN = "^(all|" + "|".join(map(re.escape, LABELS)) + ")$"
_SQLITE_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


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


def category_matches(raw, selected):
    """Match the same canonical/legacy semantics as filter_categories."""
    if not selected:
        return True
    # Match SQLite's built-in lower(trim(category)): ASCII case folding and
    # space-only trimming. Python strip()/Unicode lower() can otherwise make
    # legacy inputs select different records in radius versus state/viewport.
    if not isinstance(raw, str):
        return False
    value = raw.strip(" ")
    value = value.lower() if value.isascii() else value.translate(_SQLITE_ASCII_LOWER)
    expanded = set(selected)
    if "shelter" in expanded:
        expanded.update(HOUSING_CATEGORIES)
    if value in expanded:
        return True
    if value in LABELS:
        return False
    # SQLite LIKE stops at the first NUL in legacy text; equality above does
    # not. Legacy aliases contain only literal ASCII letters.
    legacy = value.split("\0", 1)[0]
    return any(alias in legacy for item in expanded for alias in LEGACY_ALIASES.get(item, ()))


def summarize_categories(grouped, selected=()):
    """Counts are over *all* mapped records in a geography, before list limits."""
    grouped = list(grouped)
    return {
        "total": sum(count for _, count in grouped),
        "matched": sum(count for raw, count in grouped if category_matches(raw, selected)),
        "categories": {key: sum(count for raw, count in grouped if category_matches(raw, (key,)))
                       for key in LABELS},
    }


def grouped_area(conn, where, params, selected=()):
    rows = conn.execute("SELECT lower(trim(category)), COUNT(*)" + where + " GROUP BY 1", params)
    return summarize_categories(rows, selected)


def cost_partition():
    """Mutually exclusive counts for the service itself; unknown is never free."""
    return {"all": 0, **{bucket: 0 for bucket in COST_BUCKETS}}


def add_price_count(counts, price, count=1):
    bucket = price if price in COST_BUCKETS else "unknown"
    counts[bucket] += count
    counts["all"] += count


def matches_price(price, selected):
    return not isinstance(selected, (list, tuple)) or not selected or price in selected_service_costs(selected)


def scoped_cost_groups(conn, where, params, selected=(), *, state_column=False):
    """One aggregate on already-authorized geographical scope, pre-price/limit.

    SQL category predicate counts exact selected matches independently of
    category badges. No resource-level provenance is returned here.
    """
    register_service_cost(conn)
    matched_sql = "COUNT(*)"
    matched_params = []
    if selected:
        condition, matched_params = filter_categories("", [], selected)
        matched_sql = "COUNT(CASE WHEN " + condition[5:] + " THEN 1 END)"
    fields = ("upper(trim(state)), " if state_column else "") + "lower(trim(category)), " + SERVICE_COST_SQL
    group_by = "1,2,3" if state_column else "1,2"
    return conn.execute("SELECT " + fields + ", COUNT(*), " + matched_sql + where +
                        " GROUP BY " + group_by, [*matched_params, *params]).fetchall()


def cost_group_results(groups, selected_costs=(), *, state_column=False):
    counts, grouped, state_counts = cost_partition(), Counter(), Counter()
    matched_total = 0
    for item in groups:
        if state_column:
            state, category, price, count, matched = item
        else:
            category, price, count, matched = item
        add_price_count(counts, price, matched)
        if matches_price(price, selected_costs):
            grouped[category] += count
            matched_total += matched
            if state_column and matched:
                state_counts[state] += matched
    return counts, grouped, matched_total, state_counts


@router.get("/v2/resources/nearby")
def nearby_resources(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    radius: float = Query(default=10, gt=0, le=100),
    category: str = Query(default="all", pattern=CATEGORY_PATTERN),
    limit: int = Query(default=400, ge=1, le=500),
    categories: list[str] | None = Query(default=None, max_length=len(LABELS)),
    include_pending: bool = Query(default=False),
    service_cost: list[ServiceCost] | None = Query(default=None, max_length=3),
    include_cost_counts: bool = Query(default=False, description="Exact all/free/paid/copay/unknown partition for selected categories and authorized geography, before price selection and row limit."),
):
    if categories and (category != "all" or any(item not in LABELS for item in categories)):
        raise HTTPException(422, "Use either category or repeated canonical categories, without 'all' in categories.")
    selected = tuple(dict.fromkeys(categories or (() if category == "all" else (category,))))
    delta = radius / EARTH_MILES
    span = degrees(delta)
    params = [max(-90, lat - span), min(90, lat + span)]
    sql = """SELECT id, lat, lng, category
             FROM grants WHERE status = 'published'
             AND lat BETWEEN ? AND ? AND lng BETWEEN -180 AND 180
             AND (lat<>0 OR lng<>0)"""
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
    # Scan the bounded geography once. Count each matching record independently
    # of the current category selection and the response's marker/list limit.
    grouped = Counter()
    counts = cost_partition() if include_cost_counts is True else None
    conn = get_conn()
    try:
        # Pin the narrow scan and details lookup to the same database snapshot.
        conn.execute("BEGIN")
        if include_pending:
            sql = sql.replace("status = 'published'", staging_scope(conn,bounds=tuple(params)), 1)
        if counts is not None:
            register_service_cost(conn)
            sql = sql.replace("SELECT id, lat, lng, category", "SELECT id, lat, lng, category, " + SERVICE_COST_SQL + " AS price", 1)
        else:
            sql = add_service_filter(conn, sql, service_cost)
        # Keep the nearest limit points only. Negative keys make heap[0] the
        # furthest candidate (ties: largest ID), preserving (miles,id) order.
        nearest = []
        matched_total = 0
        for row in conn.execute(sql, params):
            if not all(isinstance(row[k], (int, float)) and isfinite(row[k]) for k in ("lat", "lng")):
                continue
            miles = distance_miles(lat, lng, row["lat"], row["lng"])
            if miles <= radius:
                category_match = category_matches(row["category"], selected)
                if counts is not None:
                    if category_match:
                        add_price_count(counts, row["price"])
                    if not matches_price(row["price"], service_cost):
                        continue
                grouped[row["category"]] += 1
                if category_match:
                    matched_total += 1
                    pair = (-miles, -row["id"])
                    if len(nearest) < limit:
                        heappush(nearest, pair)
                    elif pair > nearest[0]:
                        heapreplace(nearest, pair)
        ordered = sorted((-neg_miles, -neg_id) for neg_miles, neg_id in nearest)
        resources = []
        if ordered:
            ids = [resource_id for _, resource_id in ordered]
            markers = ",".join("?" for _ in ids)
            details = {row["id"]: row for row in conn.execute(
                """SELECT id, title, summary, lat, lng, category, working_hours,
               weekly_service_hours, url, address, source_name, source_url,
               source_record_id, phone, city, state, zip, verification_date, status
                   FROM grants WHERE id IN (""" + markers + ")", ids)}
            resources = [dict(details[resource_id], distance_miles=round(miles, 3))
                         for miles, resource_id in ordered]
    finally:
        conn.close()
    return {
        "total": matched_total,
        "truncated": matched_total > limit,
        "area_counts": summarize_categories(grouped.items(), selected),
        "resources": resources,
        **({"cost_counts": counts} if counts is not None else {}),
        **({"service_cost": sorted(set(service_cost))} if isinstance(service_cost,list) and service_cost else {}),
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
    service_cost: list[ServiceCost] | None = Query(default=None, max_length=3),
    include_cost_counts: bool = Query(default=False, description="Exact all/free/paid/copay/unknown partition for selected categories and authorized geography, before price selection and row limit."),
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
        conn.execute("BEGIN")
        if include_pending:
            where = where.replace("status='published'", staging_scope(conn,bounds=(south,north,west,east)), 1)
        if include_cost_counts is True:
            counts, _, total, _ = cost_group_results(scoped_cost_groups(conn, where, params), service_cost)
        else:
            counts = None
        where = add_service_filter(conn, where, service_cost)
        if counts is None:
            total = conn.execute("SELECT COUNT(*)" + where, params).fetchone()[0]
        rows = conn.execute("SELECT " + fields + where + " ORDER BY id LIMIT ?", [*params, limit]).fetchall()
        return {"total": total, "truncated": total > limit, "resources": [dict(row) for row in rows],
                **({"cost_counts": counts} if counts is not None else {}),
                **({"service_cost": sorted(set(service_cost))} if isinstance(service_cost,list) and service_cost else {})}
    finally:
        conn.close()



@router.get("/v2/resources/viewport-counts")
def viewport_counts(
    south: float = Query(ge=-90, le=90),
    north: float = Query(ge=-90, le=90),
    west: float = Query(ge=-180, le=180),
    east: float = Query(ge=-180, le=180),
    categories: list[str] | None = Query(default=None, max_length=len(LABELS)),
    include_pending: bool = Query(default=False),
    service_cost: list[ServiceCost] | None = Query(default=None, max_length=3),
    include_cost_counts: bool = Query(default=False, description="Exact all/free/paid/copay/unknown partition for selected categories and authorized geography, before price selection and row limit."),
):
    """Exact visible-region counts without downloading markers or double-counting tiles."""
    width = (east - west) % 360
    if not (0 < north - south <= 24.000001 and 0 < width <= 36.000001):
        raise HTTPException(422, "Zoom in to request a smaller viewport.")
    if categories and any(item not in LABELS for item in categories):
        raise HTTPException(422, "Use canonical categories.")
    where = """ FROM grants WHERE status='published'
        AND lat BETWEEN ? AND ? AND lng BETWEEN -180 AND 180 AND (lat<>0 OR lng<>0)"""
    where += " AND lng BETWEEN ? AND ?" if west < east else " AND (lng >= ? OR lng <= ?)"
    conn = get_conn()
    try:
        conn.execute("BEGIN")
        if include_pending:
            where = where.replace("status='published'", staging_scope(conn,bounds=(south,north,west,east)), 1)
        selected = tuple(dict.fromkeys(categories or ()))
        if include_cost_counts is True:
            groups = scoped_cost_groups(conn, where, [south, north, west, east])
            # Match existing grouped_area semantics for category badge/matched totals.
            counts = cost_partition()
            grouped = Counter()
            for category, price, count, _ in groups:
                if category_matches(category, selected):
                    add_price_count(counts, price, count)
                if matches_price(price, service_cost):
                    grouped[category] += count
            result = summarize_categories(grouped.items(), selected)
            result["cost_counts"] = counts
        else:
            where = add_service_filter(conn, where, service_cost)
            result = grouped_area(conn, where, [south, north, west, east], selected)
        if isinstance(service_cost,list) and service_cost: result["service_cost"] = sorted(set(service_cost))
        return result
    finally:
        conn.close()


@router.get("/v2/resources/state-coverage")
def state_coverage(
    categories: list[str] | None = Query(default=None, max_length=len(LABELS)),
    include_pending: bool = Query(default=False),
    service_cost: list[ServiceCost] | None = Query(default=None, max_length=3),
    include_cost_counts: bool = Query(default=False, description="Exact all/free/paid/copay/unknown partition for selected categories and authorized geography, before price selection and row limit."),
    state: str | None = Query(default=None, pattern=r"^[A-Z]{2}$"),
    limit: int = Query(default=400, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=2**63-1),
):
    """Category-aware state counts or a page of exact-state results, not a radius."""
    from app.statistics import STATES_DC
    if categories and any(item not in LABELS for item in categories):
        raise HTTPException(422, "Use canonical categories.")
    if state is not None and state not in STATES_DC:
        raise HTTPException(422, "Use a US state or DC code.")
    where = """ FROM grants WHERE status='published'
        AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180 AND (lat<>0 OR lng<>0)"""
    selected = tuple(dict.fromkeys(categories or ()))
    conn = get_conn()
    try:
        conn.execute("BEGIN")
        if include_pending:
            where = where.replace("status='published'", staging_scope(conn,state=state), 1)
        if include_cost_counts is True:
            if state is None:
                # State summary has always exposed only recognized US states/DC;
                # make the new partition reconcile to exactly these rows.
                codes = sorted(STATES_DC)
                area_where = where + " AND upper(trim(state)) IN (" + ",".join("?" for _ in codes) + ")"
                counts, grouped, total, state_counts = cost_group_results(
                    scoped_cost_groups(conn, area_where, codes, selected, state_column=True),
                    service_cost, state_column=True)
                result = {"states": [{"state":code,"count":count} for code,count in sorted(state_counts.items())],
                          "cost_counts":counts}
                if isinstance(service_cost,list) and service_cost:
                    result["area_counts"] = summarize_categories(grouped.items(), selected)
                    result["area_counts"]["matched"] = total
                    result["service_cost"] = sorted(set(service_cost))
                return result
            area_where = where + " AND upper(trim(state))=?"
            counts, grouped, total, _ = cost_group_results(
                scoped_cost_groups(conn, area_where, [state], selected), service_cost)
            area_counts = summarize_categories(grouped.items(), selected)
            area_counts["matched"] = total
            filtered, params = filter_categories(add_service_filter(conn, area_where, service_cost), [state], selected)
            fields = """id, title, summary, lat, lng, category, working_hours, weekly_service_hours,
                url, address, source_name, source_url, source_record_id, phone, city, state, zip, verification_date, status"""
            rows = conn.execute("SELECT " + fields + filtered + " ORDER BY id LIMIT ? OFFSET ?", [*params, limit, offset])
            return {"state":state,"total":total,"offset":offset,"area_counts":area_counts,
                    "cost_counts":counts,"resources":[dict(row) for row in rows],
                    **({"service_cost": sorted(set(service_cost))} if isinstance(service_cost,list) and service_cost else {})}
        where = add_service_filter(conn, where, service_cost)
        if state is None:
            # All nationwide state-list and badge paths use the same 50 states
            # plus DC universe. Legacy territory/unknown state rows must not
            # inflate the filtered badges relative to the returned state list.
            codes = sorted(STATES_DC)
            area_where = where + " AND upper(trim(state)) IN (" + ",".join("?" for _ in codes) + ")"
            filtered, params = filter_categories(area_where, list(codes), selected)
            rows = conn.execute("SELECT upper(trim(state)), COUNT(*)" + filtered + " GROUP BY 1", params)
            result = {"states": [{"state": code, "count": count} for code, count in rows if code in STATES_DC]}
            # With a price filter active, nationwide category badges need exact
            # counts before selected categories, not the unfiltered statistics.
            # Keep baseline response unchanged when price filter is omitted.
            if isinstance(service_cost,list) and service_cost:
                result["area_counts"] = grouped_area(conn, area_where, codes, selected)
                result["service_cost"] = sorted(set(service_cost))
            return result
        where += " AND upper(trim(state))=?"
        if selected and not include_pending:
            # Reuse the exact SQLite category predicate for the page total.
            # Keep the exact SQL predicate authoritative for the page total;
            # category_matches mirrors its built-in text semantics.
            # Bind CASE parameters first (they precede the WHERE parameters).
            condition, category_params = filter_categories("", [], selected)
            assert condition.startswith(" AND ")
            grouped = conn.execute(
                "SELECT lower(trim(category)), COUNT(*), "
                "COUNT(CASE WHEN " + condition[5:] + " THEN 1 END)"
                + where + " GROUP BY 1", [*category_params, state]
            ).fetchall()
            area_counts = summarize_categories(((raw, count) for raw, count, _ in grouped), selected)
            total = sum(count for _, _, count in grouped)
        else:
            area_counts = grouped_area(conn, where, [state], selected)
        where, params = filter_categories(where, [state], selected)
        if include_pending and selected:
            total = conn.execute("SELECT COUNT(*)" + where, params).fetchone()[0]
        elif not selected:
            total = area_counts["total"]
        fields = """id, title, summary, lat, lng, category, working_hours, weekly_service_hours,
            url, address, source_name, source_url, source_record_id, phone, city, state, zip, verification_date, status"""
        rows = conn.execute("SELECT " + fields + where + " ORDER BY id LIMIT ? OFFSET ?", [*params, limit, offset])
        return {"state": state, "total": total, "offset": offset, "area_counts": area_counts,
                "resources": [dict(row) for row in rows],
                **({"service_cost": sorted(set(service_cost))} if isinstance(service_cost,list) and service_cost else {})}
    finally:
        conn.close()

# Stable public deep links are a deliberately narrower scope than the map.
# No include_pending, legacy aliases, guarded shelters, domestic violence,
# residential refugee/substance-use or childcare records without explicit
# public-location metadata. Only published, mappable known service categories.
SHAREABLE_CATEGORIES = frozenset((
    "food","medical","free-clinics","medical-financial-assistance","health-insurance-enrollment",
    "legal","jobs","clothing","wic","affordable-housing",
    "rental-assistance","dental","snap","utility",
    "transportation","education","financial","tax-preparation","veterans",
    "disability","benefits"
))


@router.get("/v2/resources/public-detail/{resource_id}")
def public_resource_detail(resource_id: int = Path(ge=1, le=2**53-1)):
    categories = tuple(sorted(SHAREABLE_CATEGORIES))
    placeholders = ",".join("?" for _ in categories)
    # Omit raw source payload, private notes, exact coordinates and any
    # administration fields. A published status is not a verification claim.
    sql = """SELECT id,title,lower(trim(category)) AS category,status,address,city,state,zip,
                 phone,url,working_hours,source_name,source_url,source_record_id,verification_date
             FROM grants WHERE id=? AND status='published'
             AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180
             AND (lat<>0 OR lng<>0) AND trim(coalesce(title,''))<>'' 
             AND trim(coalesce(address,''))<>'' AND lower(trim(category)) IN (""" + placeholders + ")"
    conn = get_conn()
    try:
        row = conn.execute(sql, (resource_id,*categories)).fetchone()
        if row is None:
            raise HTTPException(404, "Public resource unavailable")
        return dict(row)
    finally:
        conn.close()



# Staging directions are deliberately separate from public deep links. The
# client requests one already visible draft only when its detail card opens.
# The original guarded import must identify a public service location, and
# the current record must still exactly match the import identity.
DIRECTION_LOCATION_KINDS = {
    "jobs": {"public_office", "public_intake_office", "public_workforce_center",
             "public_small_business_advising_office", "public_youth_workforce_referral"},
    "legal": {"public_office", "public_intake_office", "public_nonprofit_immigration_legal_office",
              "public_nonprofit_immigration_legal_office_pending_renewal", "public_pro_bono_referral",
              "public_older_adult_legal_referral"},
    "education": {"public_adult_education_site", "public_education_site", "public_intake_office", "public_office"},
    "childcare": {"public_school_head_start_service_location"},
    "emergency-shelter": {"public_shelter_intake"},
    "transportation": {"public_intake_office"},
    "food": {"public_food_distribution", "public_food_pantry", "public_meal_site", "public_community_meal", "public_intake_office"},
    "clothing": {"public_clothing_distribution", "public_intake_office"},
    "snap": {"public_office", "public_intake_office", "public_snap_application_office"},
    "wic": {"public_wic_clinic", "public_permanent_wic_clinic", "public_intake_office"},
    "utility": {"public_intake_office", "public_energy_assistance_intake", "public_office"},
    "rental-assistance": {"public_rental_intake", "public_intake_office", "public_office"},
    "affordable-housing": {"public_intake_office", "public_office"},
    "financial": {"public_intake_office", "public_office"},
    "tax-preparation": {"public_year_round_vita_appointment_site", "public_appointment_intake", "public_intake_office"},
    "benefits": {"public_social_security_field_office", "public_office", "public_intake_office"},
    "disability": {"public_vocational_rehabilitation_office", "public_intake_office", "public_office"},
    "medical": {"public_registry_clinic", "public_clinic", "public_intake_office"},
    "free-clinics": {"public_free_clinic"},
    "medical-financial-assistance": {"public_medical_financial_assistance_office"},
    "health-insurance-enrollment": {"public_health_insurance_enrollment_office"},
    "dental": {"public_clinic", "public_dental_clinic", "public_intake_office"},
    "veterans": {"public_clinic", "public_intake_office", "public_office"},
}
# Exact 8 signed-applied, free public legal intake records audited 2026-12-29.
# This is a favorite-action proof only; directions and publication scope stay
# unchanged. Reapply current scope/withdrawal and guarded identity on lookup.
PUBLIC_LEGAL_FAVORITE_FINGERPRINTS = frozenset((
    "e4e5638a7352943632d35ceab3506d7c75a3ece9388888c0b59f69b90e0a03b8",  # imls-pls-fy24-library-legal:MT0006-002
    "cad4ee5978fc42603611e3ce1210e00a3b1665a40e80e3ccb092d6a74f726627",  # imls-pls-fy24-library-legal:IN0128-002
    "4e7eae874dc8752f58bd484929ad47fb1335ce0fc98a4894237624eb3262bc62",  # imls-pls-fy24-library-legal:IN0210-034
    "3ef56851874392da1b57d7b98c1d9aeffcc6d576139313d9fc3ef272e1e3914a",  # imls-pls-fy24-library-legal:IN0138-010
    "a575e0263ecb6bac255a2e439965179cedba8c8b1fe7ac3c5ea604cde8ea6c5e",  # imls-pls-fy24-library-legal:ID0033-002
    "ad461ce12bac331a0ee703b2ae2f846df83ec84e8dcc709019bbb677c75f2ab7",  # imls-pls-fy24-library-legal:ID0069-002
    "0b29a3d9ac3da292475b8e0ab278c903f5e7baae00f0dfb801a4577c112354cc",  # imls-pls-fy24-library-legal:ID0078-002
    "f4df08266b8ab5f1382b25aad9332c932f51ec42e50650955f0d25d9f92a1fd4",  # va-mlp:ms-mclaw-151
))


def public_legal_favorite_identity(row):
    return row["category"]=="legal" and staging_identity(row) in PUBLIC_LEGAL_FAVORITE_FINGERPRINTS


DIRECTION_FIELDS = ("id","status","category","title","address","city","state","zip",
                    "source_name","source_url","source_record_id")
_DIRECTION_PROTECTED = re.compile(
    r"\b(?:confidential|undisclosed|withheld|safe house|domestic[- ]violence|shelter|"
    r"battered|survivors?|private residence|home[- ]based|residential)\b", re.I)


class StagingDirectionLookup(BaseModel):
    resource_id: StrictInt = Field(ge=1, le=2**53-1)


def confirmed_public_pads_elgin(row):
    # Current provider service/contact pages explicitly disclose public intake.
    # No other shelter or source-record identity is authorized by this exception.
    expected = {
        "category": "emergency-shelter", "title": "PADS of Elgin Overnight Shelter",
        "address": "1730 Berkley St", "city": "Elgin", "state": "IL", "zip": "60123",
        "source_name": "PADS of Elgin", "source_url": "https://padsofelgin.org/pads-of-elgin-services/",
        "source_record_id": "s52-il-pads-elgin",
    }
    return all(row[key] == value for key, value in expected.items())


def public_direction_identity(row):
    category = row["category"]
    title, street, city, state, zipcode = (str(row[f] or "").strip()
                                           for f in ("title","address","city","state","zip"))
    if category not in DIRECTION_LOCATION_KINDS or state not in DIRECTION_STATES:
        return False
    public_shelter = confirmed_public_pads_elgin(row)
    if category == "emergency-shelter" and not public_shelter:
        return False
    if not title or len(title)>(150 if category=="legal" else 512) or (_DIRECTION_PROTECTED.search(" ".join((title,street))) and not public_shelter):
        return False
    # Only the already-screened school-based federal Head Start class is
    # eligible; generic childcare or home-based centers remain excluded.
    if category=="childcare" and (row["source_name"]!="HHS Office of Head Start — Service Location Dataset" or row["source_url"]!="https://headstart.gov/about-us/article/head-start-service-location-datasets"):
        return False
    if category=="legal" and (re.search(r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}\b",title) or re.search(r"\b\d{1,6}\s+[^,]{1,45}\b(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way)\b",title,re.I) or street.lower() in title.lower()):
        return False
    if re.search(r"[\x00-\x1f\x7f<>@]", title+" "+street) or re.search(r"https?://|\bp\.?\s*o\.?\s*box\b|\b(?:apt|apartment)\b", street, re.I):
        return False
    if not re.fullmatch(r"\d{5}(?:-\d{4})?", zipcode) or not re.match(r"^\d{1,8}[A-Za-z]?(?:-\d{1,8}[A-Za-z]?)?\s+\S",street):
        return False
    if not city or len(city)>80 or len(street)>200 or not row["source_record_id"]:
        return False
    return True


def eoir_public_roster(row):
    return (row["category"]=="legal"
            and row["source_name"] in {"U.S. DOJ EOIR Recognized Organizations Roster", "U.S. DOJ Executive Office for Immigration Review"}
            and re.fullmatch(r"https://www\.justice\.gov/eoir/media/1398081/dl\?inline(?:=|#page=[0-9]{1,4})",str(row["source_url"]))
            and re.fullmatch(r"eoir:[0-9a-f]{24}",str(row["source_record_id"])))


def confirmed_nonresidential_jobcorps(row):
    # Exact public institutional site in the pinned Dec20 DOL feed and current
    # operator listing, https://indypendence.jobcorps.gov/node/335, checked
    # Dec26: NonResidential, Campus Active, physical office address.
    # Do not infer public access for any other youth/residential campus.
    return (row["category"]=="jobs"
            and row["source_name"]=="U.S. Department of Labor / Job Corps"
            and row["source_url"]=="https://www.jobcorps.gov/api/location-search?query_type=get_all"
            and str(row["source_record_id"])=="335"
            and row["title"]=="IndyPendence Job Corps Center"
            and row["address"]=="135 N Pennsylvania St, 20th floor"
            and row["city"]=="Indianapolis" and row["state"]=="IN" and row["zip"]=="46204")


def pinned_public_feed_identity(row, fingerprint):
    """For legacy approved rows, require the same exact pinned feed identity.
    The allowlist is derived from checked import metadata, not arbitrary titles.
    """
    from app import staging_approved_feeds as feeds
    for feed in feeds.FEEDS:
        if (feed.source_name, feed.source_url, feed.category) != (row["source_name"], row["source_url"], row["category"]):
            continue
        if feed.kind not in DIRECTION_LOCATION_KINDS.get(feed.category, set()):
            continue
        if fingerprint in _pinned_direction_fingerprints(feed):
            return True
    return False


from functools import lru_cache

@lru_cache(maxsize=32)
def _pinned_direction_fingerprints(feed):
    from app import staging_approved_feeds as feeds, staging_review_import as intake
    try:
        return frozenset(staging_identity(r) for _, r in intake.parse_csv(feeds.read_feed(feed)))
    except (OSError, RuntimeError, ValueError):
        return frozenset()


from app.historical_public_intake_directions import HISTORICAL_PUBLIC_INTAKE_DIRECTIONS


def guarded_direction_identity(conn, row, *, ledger_rows=None, approved_fingerprints=None):
    # No inference from an arbitrary "public_" prefix or from mappability.
    # Reject changed source/address/title/coordinates and malformed raw data.
    fingerprint = staging_identity(row)
    if not fingerprint or not public_direction_identity(row):
        return False
    has_ledger = False
    if ledger_rows is None:
        ledger_rows = conn.execute("""SELECT raw_data FROM resource_source_records
            WHERE resource_id=? AND source_name=? AND source_record_id=? AND needs_review=1""",
            (row["id"],row["source_name"],row["source_record_id"]))
    for item in ledger_rows:
        has_ledger = True
        try:
            raw = json.loads(item["raw_data"])
            if not isinstance(raw,dict):
                continue
            kind = raw.get("location_kind")
            # Existing signed EOIR batch spelling; only the exact federal
            # roster tuple and ID format can use this legacy public kind.
            kind_ok = (kind in DIRECTION_LOCATION_KINDS[row["category"]]
                       or (kind=="public_legal_office" and eoir_public_roster(row))
                       or (kind=="public_youth_workforce_training_campus" and confirmed_nonresidential_jobcorps(row))
                       or (kind, fingerprint) in HISTORICAL_PUBLIC_INTAKE_DIRECTIONS)
            if (raw.get("preview_review")!="REVIEW_ONLY_RELEASE_PENDING"
                or not kind_ok
                or any(raw.get(k) for k in ("confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"))
                or staging_identity(raw)!=fingerprint):
                continue
            return True
        except (TypeError, ValueError, KeyError):
            continue
    # Narrow legacy EOIR roster exception: approved exact fingerprint plus
    # the federal public-organization roster's existing source and ID shape.
    # Staging scope has already checked the current withdrawal list.
    if has_ledger:
        return False
    if approved_fingerprints is None:
        approved_fingerprints = (staging_preview.DATA / "approved_draft_fingerprints.txt").read_text().splitlines()
    if fingerprint not in approved_fingerprints:
        return False
    return eoir_public_roster(row) or confirmed_public_pads_elgin(row) or pinned_public_feed_identity(row, fingerprint)


@router.post("/v2/resources/staging-directions")
def staging_directions(lookup: StagingDirectionLookup, response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    conn = get_conn()
    try:
        conn.execute("BEGIN")
        guarded = staging_scope(conn, ids=(lookup.resource_id,))
        sql = ("SELECT " + ",".join(DIRECTION_FIELDS) + ",lat,lng FROM grants WHERE id=? "
               "AND status='draft' AND lat BETWEEN 18 AND 72 AND lng BETWEEN -180 AND -60 AND " + guarded)
        row = conn.execute(sql,(lookup.resource_id,)).fetchone()
        if row is None or not guarded_direction_identity(conn,row):
            raise HTTPException(404,"Resource directions unavailable")
        # Only exact fields already shown by the staged resource card; no
        # coordinates, raw provenance, user location, or private source notes.
        proof = {field:row[field] for field in DIRECTION_FIELDS}
        if public_legal_favorite_identity(row):
            proof["favorite_public_office"] = True
        return proof
    finally:
        conn.close()


@router.post("/v2/resources/staging-direction-return")
def staging_direction_return(lookup: StagingDirectionLookup, response: Response):
    """Restore exactly one previously opened public-intake draft. Same scope
    and proof as directions, no publication or public draft GET endpoint."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    conn = get_conn()
    try:
        conn.execute("BEGIN")
        guarded = staging_scope(conn, ids=(lookup.resource_id,))
        fields = """id,title,summary,lat,lng,category,working_hours,weekly_service_hours,url,
                    address,source_name,source_url,source_record_id,phone,city,state,zip,
                    verification_date,status"""
        row = conn.execute("SELECT " + fields + " FROM grants WHERE id=? AND status='draft' "
                           "AND lat BETWEEN 18 AND 72 AND lng BETWEEN -180 AND -60 AND " + guarded,
                           (lookup.resource_id,)).fetchone()
        if row is None or not guarded_direction_identity(conn, row):
            raise HTTPException(404, "Resource directions unavailable")
        return dict(row)
    finally:
        conn.close()


# Favorites are an explicit, bounded lookup of already saved IDs only. POST
# keeps saved IDs out of query strings, URL history and access-log paths.
# Draft IDs have a distinct local staging scope; the same closed staging
# predicate as the map is reapplied, including hold/withdrawal checks.
FAVORITE_DRAFT_CATEGORIES = frozenset((
    "jobs","education","food","wic","snap","tax-preparation","utility",
    "affordable-housing","rental-assistance","clothing","financial",
))


# Additional draft categories require an exact public-location proof on every retrieval.
GUARDED_FAVORITE_CATEGORIES = frozenset(DIRECTION_LOCATION_KINDS) - FAVORITE_DRAFT_CATEGORIES


LEGACY_EOIR_FAVORITE_SQL = """(lower(trim(category))='legal'
              AND source_name IN ('U.S. DOJ EOIR Recognized Organizations Roster',
                                  'U.S. DOJ Executive Office for Immigration Review')
              AND (source_url='https://www.justice.gov/eoir/media/1398081/dl?inline='
                OR (substr(source_url,1, length('https://www.justice.gov/eoir/media/1398081/dl?inline#page=')) =
                     'https://www.justice.gov/eoir/media/1398081/dl?inline#page='
                    AND length(substr(source_url,length('https://www.justice.gov/eoir/media/1398081/dl?inline#page=')+1)) BETWEEN 1 AND 4
                    AND substr(source_url,length('https://www.justice.gov/eoir/media/1398081/dl?inline#page=')+1) NOT GLOB '*[^0-9]*'))
              AND lower(title) NOT LIKE '%confidential%' AND lower(title) NOT LIKE '%safe house%'
              AND lower(title) NOT LIKE '%domestic violence%' AND lower(title) NOT LIKE '%shelter%'
              AND lower(title) NOT LIKE '%battered%' AND lower(title) NOT LIKE '%survivor%'
              AND instr(lower(title),lower(trim(address)))=0 AND instr(title,'@')=0
              AND ((length(source_record_id)=29 AND substr(source_record_id,1,5)='eoir:'
                    AND substr(source_record_id,6) NOT GLOB '*[^0-9a-f]*')
                OR (length(source_record_id)=31 AND substr(source_record_id,1,7)='office:'
                    AND substr(source_record_id,8) NOT GLOB '*[^0-9a-f]*'
                    AND EXISTS(SELECT 1 FROM resource_source_records AS s
                        WHERE s.resource_id=grants.id AND s.source_name=grants.source_name
                        AND s.source_record_id=grants.source_record_id AND s.needs_review=1
                        AND CASE WHEN json_valid(s.raw_data) THEN json_extract(s.raw_data,'$.location_kind') END
                            ='public_nonprofit_immigration_legal_office_pending_renewal'))))"""


class FavoritesMapLookup(BaseModel):
    ids: list[StrictInt] = Field(max_length=40)
    pending_ids: list[StrictInt] = Field(default_factory=list, max_length=40)

    @field_validator("ids", "pending_ids")
    @classmethod
    def check_ids(cls, values):
        if any(not 1 <= value <= 2**53-1 for value in values):
            raise ValueError("Invalid resource ID")
        return list(dict.fromkeys(values))


@router.post("/v2/resources/favorites-map")
def favorites_map(lookup: FavoritesMapLookup, response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    ids = list(dict.fromkeys(lookup.ids + lookup.pending_ids))
    if len(ids) > 40:
        raise HTTPException(422, "At most 40 saved resources")
    # Do not reveal why any ID is unavailable. No public draft status/metadata.
    # Deliberately narrower than the ordinary map: no guarded shelter, DV,
    # legacy aliases or other categories that require public-location flags.
    fields = """id,title,summary,lat,lng,lower(trim(category)) AS category,
              working_hours,weekly_service_hours,url,address,source_name,source_url,
              source_record_id,phone,city,state,zip,verification_date,status"""
    mapped = """ AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180
              AND (lat<>0 OR lng<>0) AND trim(coalesce(title,''))<>''
              AND trim(coalesce(address,''))<>'' """
    public_categories = tuple(sorted(SHAREABLE_CATEGORIES))
    draft_categories = tuple(sorted(FAVORITE_DRAFT_CATEGORIES | GUARDED_FAVORITE_CATEGORIES))
    def slots(values):
        return ",".join("?" for _ in values)
    if not ids:
        return {"resources": []}
    conn = get_conn()
    try:
        conn.execute("BEGIN")
        public = f"(status='published' AND lower(trim(category)) IN ({slots(public_categories)}))"
        args = [*ids, *public_categories]
        where = public
        legacy_eoir_favorite = "0"
        if lookup.pending_ids:
            # Production DB paths are rejected before any draft selection.
            guarded = staging_scope(conn, ids=lookup.pending_ids)
            # Do not broaden draft Legal Aid to all providers. The previous
            # EOIR public-organization roster feed has a precise source tuple.
            # New office IDs must also have the guarded public-office ledger
            # location_kind. Legacy roster IDs must satisfy the same closed
            # staging_scope (approved fingerprint or guarded ledger).
            eoir = LEGACY_EOIR_FAVORITE_SQL
            legacy_eoir_favorite = eoir
            where += f" OR (status='draft' AND id IN ({slots(lookup.pending_ids)}) AND (lower(trim(category)) IN ({slots(draft_categories)}) OR {eoir} OR lower(trim(category))='disability') AND {guarded})"
            args.extend((*lookup.pending_ids, *draft_categories))
        # Preserve the pre-existing narrowly scoped EOIR exception; all newly
        # eligible legal providers must pass the exact public directions guard.
        sql = f"SELECT {fields}, CASE WHEN {legacy_eoir_favorite} THEN 1 ELSE 0 END AS legacy_eoir_favorite FROM grants WHERE id IN ({slots(ids)}) {mapped} AND ({where}) ORDER BY id"
        rows=[]
        for row in conn.execute(sql,args):
            record=dict(row)
            legacy_eoir = record.pop("legacy_eoir_favorite", 0)
            if record["status"]=="draft" and record["category"] in GUARDED_FAVORITE_CATEGORIES:
                # Reuse the guarded, exact public-office proof, not the category alone.
                # No authorization or publication scope is changed.
                if (record["category"]!="legal" or public_legal_favorite_identity(record)) and guarded_direction_identity(conn,record):
                    record["favorite_public_office"]=True
                elif not (record["category"]=="legal" and legacy_eoir):
                    continue
            if record["status"]=="draft" and record["category"]=="legal":
                name=record["title"].strip()
                # Match the existing client-side contact/title exclusions
                # before returning newly allowed draft legal coordinates.
                if (not 0<len(name)<=150 or re.search(r"[<>\x00-\x1f@]",name)
                    or re.search(r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}\b",name)
                    or re.search(r"\b\d{1,6}\s+[^,]{1,45}\b(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way)\b",name,re.I)):
                    continue
            rows.append(record)
        return {"resources": rows}
    finally:
        conn.close()

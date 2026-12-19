"""Aggregate existing HelpMap records without revealing addresses or internal IDs."""
from fastapi import APIRouter, Header, Query

from app.db import get_conn
from app.security import require_admin
from app.staging_preview import scope as staging_scope

router = APIRouter()
STATES_DC = frozenset("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split())
FIELDS = ("title", "summary", "category", "address", "city", "state", "zip", "phone",
          "url", "working_hours", "source_name", "source_url", "verification_date")


@router.get("/v2/statistics")
def resource_statistics(
    scope: str = Query(default="public", pattern="^(public|review|staging)$"),
    x_admin_token: str = Header(default=""),
):
    if scope == "review":
        require_admin(x_admin_token)
    statuses = ("published",) if scope == "public" else ("published", "draft")
    where = " WHERE status IN (" + ",".join("?" for _ in statuses) + ")"
    present = lambda field: f"NULLIF(TRIM({field}), '')"
    metrics = ", ".join(f"COUNT({present(field)}) AS has_{field}" for field in FIELDS)
    conn = get_conn()
    try:
        if scope == "staging":
            where, statuses = " WHERE " + staging_scope(conn), ()
        row = conn.execute(
            f"""SELECT COUNT(*) AS total, COUNT(DISTINCT lower({present("title")})) AS title_proxy,
                       COUNT(DISTINCT upper({present("state")}) || ':' || lower({present("city")})) AS cities,
                       COUNT(DISTINCT county_geoid) AS counties,
                       COUNT(CASE WHEN status='draft' THEN 1 END) AS drafts,
                       MAX({present("imported_at")}) AS last_recorded_import,
                       COUNT(CASE WHEN lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180
                                  AND (lat<>0 OR lng<>0) THEN 1 END) AS mapped, {metrics}
                FROM grants""" + where, statuses,
        ).fetchone()
        breakdown = {}
        mapped_breakdown = {}
        for group, expr in {
            "state": f"upper({present('state')})",
            "category": f"lower({present('category')})",
            "source": present("source_name"),
        }.items():
            grouped = conn.execute(
                f"SELECT {expr}, COUNT(*), "
                "COUNT(CASE WHEN lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180 "
                "AND (lat<>0 OR lng<>0) THEN 1 END) FROM grants" + where +
                " GROUP BY 1 ORDER BY 2 DESC, 1 ASC", statuses
            ).fetchall()
            breakdown[group] = [{"label": label, "count": amount}
                                for label, amount, mapped in grouped if label is not None]
            mapped_breakdown[group] = [{"label": label, "count": mapped}
                                      for label, amount, mapped in grouped if label is not None]
    finally:
        conn.close()
    total = row["total"]
    fields = {field: row[f"has_{field}"] for field in FIELDS}
    return {
        "scope": scope,
        "total_resources": total,
        "mapped_resources": row["mapped"],
        "distinct_resource_titles_proxy": row["title_proxy"],
        "unique_organizations": None,
        "states_and_dc_covered": len({r["label"] for r in breakdown["state"]} & STATES_DC),
        "total_jurisdictions_with_state_code": len(breakdown["state"]),
        "counties_covered": row["counties"] or None,
        "cities_covered": row["cities"],
        "categories_covered": len(breakdown["category"]),
        "data_sources": len(breakdown["source"]),
        "verification_dates_recorded": fields["verification_date"],
        "records_requiring_review": row["drafts"] if scope in ("review", "staging") else None,
        "published_resources": total - row["drafts"],
        "pending_resources": row["drafts"] if scope == "staging" else None,
        "duplicate_records_removed": None,
        "last_recorded_import": row["last_recorded_import"],
        "field_completeness_percent": round(100 * sum(fields.values()) / (total * len(FIELDS)), 1) if total else None,
        "coverage_fields": fields,
        "breakdown": breakdown,
        "mapped_breakdown": mapped_breakdown,
        "definitions": {
            "unique_organizations": "Not tracked as stable organization IDs; distinct titles are a separate proxy.",
            "counties_covered": "Count of known Census county GEOIDs assigned by conservative spatial join; unknown if no records are enriched.",
            "verification_dates_recorded": "Count of records with a date value, not independently confirmed eligibility or hours.",
            "duplicate_records_removed": "Available in individual import logs, not recoverable from the grants table.",
            "field_completeness_percent": "Presence across the listed fields, not a measure of correctness.",
        },
    }

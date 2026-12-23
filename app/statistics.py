"""Aggregate existing HelpMap records without revealing addresses or internal IDs."""
import sqlite3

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
        # One fresh read transaction for visibility fingerprints and every
        # aggregate. The query-local CTE holds row IDs only, not provider data.
        conn.execute("BEGIN")
        if scope == "staging":
            where, statuses = " WHERE " + staging_scope(conn), ()
        mapped_count = (
            "COUNT(CASE WHEN lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180 "
            "AND (lat<>0 OR lng<>0) THEN 1 END)"
        )
        joined = " FROM visible JOIN grants USING(id)"
        summary = f"""SELECT 0 AS group_id, NULL AS label, COUNT(*) AS total,
                       COUNT(DISTINCT lower({present("title")})) AS title_proxy,
                       COUNT(DISTINCT upper({present("state")}) || ':' || lower({present("city")})) AS cities,
                       COUNT(DISTINCT county_geoid) AS counties,
                       COUNT(CASE WHEN status='draft' THEN 1 END) AS drafts,
                       MAX({present("imported_at")}) AS last_recorded_import,
                       {mapped_count} AS mapped, {metrics}""" + joined
        groups = {
            "state": f"upper({present('state')})",
            "category": f"lower({present('category')})",
            "source": present("source_name"),
        }
        # The old four SELECTs each repeated the full visibility predicate and
        # correlated provenance lookup. Reuse its result within this single SQL
        # statement. No schema changes or persistent cache are needed.
        empty_fields = ", ".join("NULL" for _ in FIELDS)
        grouped_queries = [
            f"SELECT {i}, {expr}, COUNT(*), NULL, NULL, NULL, NULL, NULL, "
            f"{mapped_count}, {empty_fields}" + joined + " GROUP BY 2"
            for i, expr in enumerate(groups.values(), 1)
        ]
        # SQLite can inline a CTE even when referenced four times. Explicitly
        # request statement-local materialization where supported (SQLite 3.35+).
        # Older SQLite keeps valid CTE syntax; count semantics are unchanged.
        materialized = " MATERIALIZED" if sqlite3.sqlite_version_info >= (3, 35, 0) else ""
        sql = (
            "WITH visible AS" + materialized + " (SELECT id FROM grants" + where + ") "
            + " UNION ALL ".join((summary, *grouped_queries))
            + " ORDER BY group_id ASC, total DESC, label ASC"
        )
        records = conn.execute(sql, statuses)
        row = next(records)
        breakdown = {group: [] for group in groups}
        mapped_breakdown = {group: [] for group in groups}
        group_names = tuple(groups)
        for entry in records:
            if entry["label"] is None:
                continue
            group = group_names[entry["group_id"] - 1]
            breakdown[group].append({"label": entry["label"], "count": entry["total"]})
            mapped_breakdown[group].append({"label": entry["label"], "count": entry["mapped"]})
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

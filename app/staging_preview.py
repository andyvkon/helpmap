"""Closed staging map scope. No draft access from the production database."""
import hashlib
import json
from pathlib import Path

from app import staging_review_import as intake

DATA = Path(__file__).resolve().parents[1] / "data" / "staging-open"
IDENTITY_FIELDS = ("source_record_id", "category", "title", "state", "city", "address", "zip",
                   "source_name", "source_url")

def identity(row):
    try:
        # split/join has the same Unicode-whitespace semantics as strip + re.sub,
        # but avoids dispatching a regex substitution for each of nine fields and
        # each draft on every staging query. Fingerprint bytes are unchanged.
        parts = [" ".join(str(row[f] or "").split()).casefold() for f in IDENTITY_FIELDS]
        parts += [format(float(row[f]), ".5f") for f in ("lat", "lng")]
        return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    except (ValueError, TypeError, KeyError, IndexError):
        return None

def scope(conn, *, bounds=None, state=None, ids=None):
    """Only guarded importer ledger or explicitly fingerprinted drafts.

    Optional bounds/state/IDs narrow the explicit-identity scan AND the returned
    visibility predicate. Thus no out-of-scope ledger rows can bypass a
    withdrawal if a caller forgets its final geography filter. Use in one read
    transaction. Without restrictions national behavior is unchanged.
    SQLite binds scan parameters and quotes the returned constants.
    """
    intake.staging_only()
    approved = set((DATA / "approved_draft_fingerprints.txt").read_text().splitlines())
    withdrawn = set((DATA / "withdrawn_draft_fingerprints.txt").read_text().splitlines())
    approved_ids, held = [], []
    scan_sql = "SELECT id," + ",".join(IDENTITY_FIELDS) + ",lat,lng FROM grants WHERE status='draft'"
    params = []
    restrictions = []
    if bounds is not None:
        if len(bounds) not in (2, 4):
            raise ValueError("Invalid bounded staging scope")
        restrictions.append("lat BETWEEN ? AND ?")
        params.extend(bounds[:2])
        if len(bounds) == 4:
            restrictions.append("lng BETWEEN ? AND ?" if bounds[2] <= bounds[3] else "(lng >= ? OR lng <= ?)")
            params.extend(bounds[2:])
    if state is not None:
        restrictions.append("upper(trim(state))=?")
        params.append(state)
    if ids is not None:
        ids = tuple(dict.fromkeys(ids))
        if not ids or len(ids)>40 or any(type(value) is not int or not 1<=value<=2**53-1 for value in ids):
            raise ValueError("Invalid bounded staging IDs")
        restrictions.append("id IN (" + ",".join("?" for _ in ids) + ")")
        params.extend(ids)
    if restrictions:
        scan_sql += " AND " + " AND ".join(restrictions)
    # If both lists are empty, ledger-only access still uses the exact SQL
    # below; no identity calculation is required. Read both files on each
    # request so withdrawal/reapproval changes are not hidden by caching.
    if approved or withdrawn:
        for row in conn.execute(scan_sql, params):
            fingerprint = identity(row)
            if fingerprint in withdrawn:
                held.append(int(row["id"]))
            elif fingerprint in approved:
                approved_ids.append(int(row["id"]))
    # Intake ledger entry must be created by the guarded review importer.
    ledger = """EXISTS (SELECT 1 FROM resource_source_records AS s
      WHERE s.resource_id=grants.id AND s.needs_review=1
      AND s.source_name=grants.source_name AND s.source_record_id=grants.source_record_id
      AND CASE WHEN json_valid(s.raw_data) THEN json_extract(s.raw_data,'$.preview_review') END
        = 'REVIEW_ONLY_RELEASE_PENDING')"""
    explicit = " OR id IN (" + ",".join(map(str, approved_ids)) + ")" if approved_ids else ""
    not_held = " AND id NOT IN (" + ",".join(map(str, held)) + ")" if held else ""
    result = "(status='published' OR (status='draft' AND category NOT IN ('domestic-violence','shelter') " + not_held + " AND (" + ledger + explicit + ")))"
    if restrictions:
        # quote() is SQLite's own SQL-literal encoder, not interpolation of
        # untrusted request text. Only the fixed predicates above contain '?'.
        quoted = iter(conn.execute("SELECT " + ",".join("quote(?)" for _ in params), params).fetchone())
        pieces = " AND ".join(restrictions).split("?")
        literal = pieces[0] + "".join(next(quoted)+part for part in pieces[1:])
        result = "(" + result + " AND " + literal + ")"
    return result

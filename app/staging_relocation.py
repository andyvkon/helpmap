"""One reviewed in-place relocation of an existing Staging draft; no insert path."""
import json
import logging
from contextlib import closing

from app import db
from app import staging_preview as preview
from app import staging_review_import as intake

NOTE = "Pending review. Confirm suite, current access and eligibility with the operator."


def apply_west_la_relocation():
    if db.DB_PATH.resolve() != intake.STAGING_DB:
        return 0
    intake.staging_only()
    change = json.loads((preview.DATA / "west_la_relocation.json").read_text())
    approved = set((preview.DATA / "approved_draft_fingerprints.txt").read_text().splitlines())
    withdrawn = set((preview.DATA / "withdrawn_draft_fingerprints.txt").read_text().splitlines())
    if change["old_identity"] not in withdrawn or change["new_identity"] not in approved:
        raise RuntimeError("Staging relocation lacks exact source and target scope checks")
    with closing(db.get_conn()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute(
            "SELECT id," + ",".join(preview.IDENTITY_FIELDS) +
            ",lat,lng,summary,url FROM grants WHERE status='draft' AND category='jobs' AND state='CA' AND zip='90230'"
        ).fetchall()
        found = [r for r in rows if preview.identity(r) == change["old_identity"]]
        if len(found) != 1:
            return 0
        old = found[0]
        address = change["address"]
        building = intake.key(address.split(",")[0])
        conflicts = conn.execute(
            "SELECT id,address FROM grants WHERE category='jobs' AND state='CA' AND zip='90230' AND id<>?",
            (old["id"],),
        )
        if any(intake.key(r["address"]).startswith(building) for r in conflicts):
            logging.getLogger("uvicorn.error").warning("Staging West LA relocation held: target address already listed")
            return 0
        target = dict(old, address=address, lat=change["lat"], lng=change["lng"], source_url=change["source_url"])
        if preview.identity(target) != change["new_identity"]:
            raise RuntimeError("Staging relocation target differs from approved draft")
        intake.backup_database()
        changed = conn.execute(
            "UPDATE grants SET address=?,lat=?,lng=?,source_url=?,url=?,summary=? WHERE id=? AND status='draft'",
            (target["address"], target["lat"], target["lng"], target["source_url"], target["source_url"], NOTE, old["id"]),
        ).rowcount
        if changed != 1 or conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Staging relocation integrity check failed")
    logging.getLogger("uvicorn.error").info("Staging West LA relocation: updated=1 inserted=0")
    return 1

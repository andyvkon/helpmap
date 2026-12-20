"""Pinned public-facts feeds; closed Staging drafts only."""
import hashlib
import logging
from dataclasses import dataclass

from app import db, staging_review_import as intake
from app.staging_preview import DATA


@dataclass(frozen=True)
class Feed:
    file: str
    sha256: str
    rows: int
    source_name: str
    source_url: str
    category: str
    kind: str
    checked: str


FEEDS = (
    Feed("nyc_dcp_20261220_food_projection.csv",
         "baeced42e79ed945584ecd06268e4891cee191326105b18d25a416f5b0deb5cb",
         175, "NYC Planning Facilities Database", "https://data.cityofnewyork.us/d/ji82-xba5",
         "food", "public_food_distribution", "2026-12-20"),
    Feed("nyc_dycd_20261220_esol_projection.csv",
         "8ea6ff055e1fa21beeb685385d9b382fc629341f47e3bb04dd0f7d4f04ad5d58",
         89, "NYC DYCD Program Sites",
         "https://data.cityofnewyork.us/Social-Services/DYCD-Program-Sites/ebkm-iyma",
         "education", "public_adult_education_site", "2026-12-20"),
)


def read_feed(feed):
    raw = (DATA / feed.file).read_bytes()
    if hashlib.sha256(raw).hexdigest() != feed.sha256:
        raise RuntimeError("Staging feed checksum mismatch")
    txt = raw.decode("utf-8")
    rows = [r for _, r in intake.parse_csv(txt)]
    if len(rows) != feed.rows or len({r["source_record_id"] for r in rows}) != feed.rows:
        raise RuntimeError("Staging feed row count or identity mismatch")
    if any((r["source_name"], r["source_url"], r["category"], r["location_kind"],
            r["last_checked"], r["preview_review"], r["phone"]) !=
           (feed.source_name, feed.source_url, feed.category, feed.kind, feed.checked,
            intake.PENDING, "") or intake.validate(r) for r in rows):
        raise RuntimeError("Unexpected staging feed provenance or row type")
    return txt


def import_approved_feeds():
    if db.DB_PATH.resolve() != intake.STAGING_DB:
        return
    intake.staging_only()
    log = logging.getLogger("uvicorn.error")
    for feed in FEEDS:
        text = read_feed(feed)
        plan = intake.preview(intake.Intake(csv_text=text))
        result = intake.apply(intake.Intake(csv_text=text, preview_digest=plan["preview_digest"]))
        log.info("Staging approved feed %s: rows=%d inserted=%d duplicate=%d held=%d",
                 feed.file, result["rows"], result["inserted"], result["duplicate"], result["held"])

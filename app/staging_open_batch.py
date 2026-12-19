"""Idempotent import of an explicitly pinned, CC0 public-facts projection to Staging only."""
import csv
import hashlib
import io
import logging
from app import db
from app import staging_review_import as intake
from app.staging_preview import DATA

FILE = "hrsa_20261218_public_projection.csv"
SHA256 = "63a6e9cf52887ae2a4a5611f7f1c257b733684360c047079d4b08d3424adb370"
ROWS = 1198
SOURCE = "https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.xlsx"

def batch_text():
    raw = (DATA / FILE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise RuntimeError("Public HRSA batch hash mismatch")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if len(rows) != ROWS:
        raise RuntimeError("Public HRSA batch row count mismatch")
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=intake.FIELDS)
    writer.writeheader()
    for r in rows:
        writer.writerow(dict(source_record_id=r["site_id"], category="medical", title=r["name"],
            state=r["state"], city=r["city"], address=r["address"], zip=r["zip"],
            lat=r["latitude"], lng=r["longitude"], phone=r["phone"],
            source_name="HRSA Health Center Service Delivery and Look-Alike Sites",
            source_url=SOURCE, location_kind="public_registry_clinic",
            preview_review=intake.PENDING, last_checked="2026-12-18"))
    return out.getvalue()

def import_open_batch():
    if db.DB_PATH.resolve() != intake.STAGING_DB:
        return
    intake.staging_only()
    text = batch_text()
    planned = intake.preview(intake.Intake(csv_text=text))
    result = intake.apply(intake.Intake(csv_text=text, preview_digest=planned["preview_digest"]))
    logging.getLogger("uvicorn.error").info("Staging HRSA review batch: rows=%s inserted=%s duplicate=%s held=%s",
        result["rows"], result["inserted"], result["duplicate"], result["held"])

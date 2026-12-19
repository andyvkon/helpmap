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


NYC_FILE = "nyc_dycd_20261219_esol_projection.csv"
NYC_SHA256 = "9f685ec90908c970d260eafb7e1602afc77371f6417fc367cb925c2071322dc3"
NYC_ROWS = 5
NYC_SOURCE = "https://data.cityofnewyork.us/Social-Services/DYCD-Program-Sites/ebkm-iyma"


def nyc_batch_text():
    raw = (DATA / NYC_FILE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != NYC_SHA256:
        raise RuntimeError("NYC ESOL facts projection hash mismatch")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if len(rows) != NYC_ROWS or len({r["site_id"] for r in rows}) != NYC_ROWS:
        raise RuntimeError("NYC ESOL facts projection row count mismatch")
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=intake.FIELDS)
    writer.writeheader()
    for r in rows:
        writer.writerow(dict(source_record_id=r["site_id"], category="education",
            title="BronxWorks — Adult English (ESOL)", state="NY", city="Bronx",
            address=r["address"], zip=r["zip"], lat=r["latitude"], lng=r["longitude"],
            source_name="NYC DYCD Program Sites", source_url=NYC_SOURCE,
            location_kind="public_adult_education_site", preview_review=intake.PENDING,
            last_checked="2026-12-19"))
    return out.getvalue()


def import_nyc_esol_batch():
    if db.DB_PATH.resolve() != intake.STAGING_DB:
        return
    intake.staging_only()
    text = nyc_batch_text()
    planned = intake.preview(intake.Intake(csv_text=text))
    result = intake.apply(intake.Intake(csv_text=text, preview_digest=planned["preview_digest"]))
    logging.getLogger("uvicorn.error").info(
        "Staging NYC ESOL review batch: rows=%s inserted=%s duplicate=%s held=%s",
        result["rows"], result["inserted"], result["duplicate"], result["held"],
    )


WORKFORCE_FILE = "nyc_sbs_20261219_workforce1_projection.csv"
WORKFORCE_SHA256 = "3d6c9e6d23229224b392a7374bc884eeebd3d35dd9de022a60b76ec40e6de7b4"
WORKFORCE_ROWS = 11
WORKFORCE_SOURCE = "https://data.cityofnewyork.us/d/6smc-7mk6"


def workforce_batch_text():
    raw = (DATA / WORKFORCE_FILE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != WORKFORCE_SHA256:
        raise RuntimeError("NYC Workforce1 facts projection hash mismatch")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if len(rows) != WORKFORCE_ROWS or len({r["site_id"] for r in rows}) != WORKFORCE_ROWS:
        raise RuntimeError("NYC Workforce1 facts projection row count mismatch")
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=intake.FIELDS)
    writer.writeheader()
    for r in rows:
        writer.writerow(dict(source_record_id=r["site_id"], category="jobs",
            title=r["name"], state="NY", city=r["city"],
            address=r["address"], zip=r["zip"], lat=r["latitude"], lng=r["longitude"],
            source_name="NYC SBS Center & Service Locations", source_url=WORKFORCE_SOURCE,
            location_kind="public_workforce_center", preview_review=intake.PENDING,
            last_checked="2026-12-19"))
    return out.getvalue()


def import_workforce_batch():
    if db.DB_PATH.resolve() != intake.STAGING_DB:
        return
    intake.staging_only()
    text = workforce_batch_text()
    planned = intake.preview(intake.Intake(csv_text=text))
    result = intake.apply(intake.Intake(csv_text=text, preview_digest=planned["preview_digest"]))
    logging.getLogger("uvicorn.error").info(
        "Staging NYC Workforce1 review batch: rows=%s inserted=%s duplicate=%s held=%s",
        result["rows"], result["inserted"], result["duplicate"], result["held"],
    )

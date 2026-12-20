"""Pinned Seattle food pilot. No production or publish path."""
import hashlib
import logging
from app import db, staging_review_import as intake
from app.staging_preview import DATA

FILE = "seattle_hsd_20261219_food_projection.csv"
SHA256 = "1c9a6e062b20d9e3868c2c765c9a72a6b8ae6a5147f2d3d79d8e953fdb481175"


def batch_text():
    raw = (DATA / FILE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise RuntimeError("Seattle food projection hash mismatch")
    text = raw.decode("utf-8")
    if len(intake.parse_csv(text)) != 2:
        raise RuntimeError("Seattle food projection row count mismatch")
    return text


def import_pending():
    if db.DB_PATH.resolve() != intake.STAGING_DB:
        return
    intake.staging_only()
    text = batch_text()
    planned = intake.preview(intake.Intake(csv_text=text))
    if planned["held"]:
        logging.getLogger("uvicorn.error").warning("Staging Seattle food pilot held: rows=%s held=%s", planned["rows"], planned["held"])
        return
    result = intake.apply(intake.Intake(csv_text=text, preview_digest=planned["preview_digest"]))
    logging.getLogger("uvicorn.error").info("Staging Seattle food pilot: inserted=%s duplicate=%s held=%s", result["inserted"], result["duplicate"], result["held"])
    return result

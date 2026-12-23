"""Owner-authorized review-only CSV intake. No production path and no publish operation."""
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import db
from app.resource_categories import LABELS, canonicalize
from app.security import require_admin

router = APIRouter()
STAGING_DB = Path("/srv/helpmap-staging/data/data.db")
STATES = set("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split())
SEATTLE_SOURCE = "Seattle HSD Emergency Food and Meals"
SEATTLE_URL = "https://data.seattle.gov/Community-and-Culture/Emergency-Food-and-Meals-Seattle-and-King-County/kkzf-ntnu"
STREET_WORDS = {
    "north":"n", "south":"s", "east":"e", "west":"w", "northeast":"ne",
    "northwest":"nw", "southeast":"se", "southwest":"sw", "street":"st",
    "avenue":"ave", "road":"rd", "way":"way", "drive":"dr", "boulevard":"blvd",
    "place":"pl", "lane":"ln", "court":"ct", "parkway":"pkwy", "highway":"hwy", "terrace":"ter",
}
PENDING = "REVIEW_ONLY_RELEASE_PENDING"
# Opt-in only, so older 14-column batches and previously ignored extra
# working_hours columns retain identical plan/provenance/replay behavior.
PUBLIC_HOURS = "SOURCE_REPORTED_PUBLIC_HOURS"
HOURS_FIELDS = ("working_hours", "working_hours_source_url", "working_hours_review")
# Explicit public-service types supported by existing review sources; never
# infer public accessibility from a new or ambiguous location-kind spelling.
PUBLIC_HOURS_LOCATION_KINDS = frozenset({
    "public_office", "public_intake_office", "public_food_distribution",
    "public_clothing_distribution", "public_clinic", "public_free_clinic",
    "public_health_insurance_enrollment_office",
    "public_medical_financial_assistance_office", "public_wic_clinic",
    "public_appointment_intake", "public_rental_intake", "public_meal_site",
    "public_community_meal", "public_food_pantry", "public_assessment_office",
    "public_connection_site",
})
REQUIRED = {"source_record_id", "category", "title", "state", "city", "address", "zip", "lat", "lng", "source_name", "source_url", "location_kind", "preview_review"}
FIELDS = ("source_record_id", "category", "title", "state", "city", "address", "zip", "lat", "lng", "phone", "source_name", "source_url", "location_kind", "preview_review", "last_checked")
class Intake(BaseModel):
    csv_text: str = Field(min_length=1, max_length=2_000_000)
    preview_digest: str = Field(default="", max_length=64)

def staging_only():
    # The database is an external symlink on Staging. Never accept a caller path.
    if db.DB_PATH.resolve() != STAGING_DB or not STAGING_DB.is_file():
        raise HTTPException(404, "Staging review intake is unavailable")

def key(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").casefold())

def source_key(row):
    return (key(row["source_name"]), str(row["source_record_id"] or "").strip().casefold())

def location_key(row):
    return (canonicalize(str(row["category"] or "")), key(row["state"]), key(row["address"]), key(row["city"]))

def title_key(row):
    return (canonicalize(str(row["category"] or "")), key(row["state"]), key(row["title"]), key(row["address"]))

def valid_url(value):
    try:
        u = urlsplit(value)
        return u.scheme in {"http", "https"} and bool(u.hostname) and u.username is None and u.password is None
    except ValueError:
        return False

def parse_csv(text):
    try:
        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
        headers = reader.fieldnames or []
        if not REQUIRED.issubset(headers) or len(headers) != len(set(headers)):
            raise HTTPException(422, "Unexpected review CSV header")
        rows = []
        for i, raw in enumerate(reader, 2):
            if i > 2001:
                raise HTTPException(422, "Maximum 2,000 rows per batch")
            if None in raw or any(value is None for value in raw.values()):
                raise HTTPException(422, f"Malformed CSV row {i}")
            r = {f: str(raw.get(f, "") or "").strip() for f in FIELDS}
            if str(raw.get("working_hours_review", "") or "").strip():
                r.update({f: str(raw.get(f, "") or "").strip() for f in HOURS_FIELDS})
            rows.append((i, r))
        if not rows:
            raise HTTPException(422, "CSV is empty")
        return rows
    except csv.Error:
        raise HTTPException(422, "Invalid CSV")

def validate(r):
    if r["preview_review"] != PENDING:
        return "hold or unapproved review status"
    if r["category"] not in LABELS or r["category"] in {"domestic-violence", "shelter"}:
        return "unsupported or protected category"
    if r["category"] == "emergency-shelter" and r["location_kind"] != "public_shelter_intake":
        return "public intake not established"
    medical_kinds = {
        "free-clinics": "public_free_clinic",
        "medical-financial-assistance": "public_medical_financial_assistance_office",
        "health-insurance-enrollment": "public_health_insurance_enrollment_office",
    }
    if r["category"] in medical_kinds and r["location_kind"] != medical_kinds[r["category"]]:
        return "public medical access location not established"
    if r["state"] not in STATES or not re.fullmatch(r"\d{5}(?:-\d{4})?", r["zip"]):
        return "invalid state or ZIP"
    if not all(r[f] for f in ("title", "address", "city", "source_name", "source_record_id")) or not valid_url(r["source_url"]):
        return "missing source or address"
    if "working_hours_review" in r:
        reason = validate_public_hours(r)
        if reason:
            return reason
    if any(len(r[f]) > 1000 for f in FIELDS):
        return "field too long"
    try:
        r["lat"], r["lng"] = float(r["lat"]), float(r["lng"])
        if not (18 <= r["lat"] <= 72 and -180 <= r["lng"] <= -60):
            return "coordinates outside accepted US envelope"
    except (ValueError, OverflowError):
        return "invalid coordinates"
    return None

def validate_public_hours(r):
    # The protected-address rules remain unchanged. Even a public shelter
    # intake does not publish hours here; never retain its raw schedule.
    kind = r["location_kind"]
    if r["category"] in {"shelter", "emergency-shelter", "domestic-violence"} or kind not in PUBLIC_HOURS_LOCATION_KINDS:
        return "hours not allowed for protected or nonpublic location"
    if r.get("working_hours_review") != PUBLIC_HOURS:
        return "hours review not approved"
    hours = r.get("working_hours", "")
    if not hours or len(hours) > 1000 or any(ord(c) < 32 and c not in "\n\t" or 127 <= ord(c) <= 159 for c in hours):
        return "invalid source-reported hours"
    # The exact row source must carry the hours. This is a recorded reviewer
    # attestation, not automated remote verification of that page.
    if r.get("working_hours_source_url") != r["source_url"] or not valid_url(r.get("working_hours_source_url", "")):
        return "hours source does not match row source"
    try:
        checked = r["last_checked"]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked):
            raise ValueError("date format")
        if datetime.strptime(checked, "%Y-%m-%d").date() > datetime.now(timezone.utc).date():
            raise ValueError("future check")
    except ValueError:
        return "hours source check date invalid"
    return None


def seattle_address(value):
    # Directional variants before or after the street name resolve to one key.
    words = [STREET_WORDS.get(w, w) for w in re.findall(r"[a-z0-9]+", str(value or "").casefold())]
    if len(words) > 3 and words[1] in {"n","s","e","w","ne","nw","se","sw"}:
        words.append(words.pop(1))
    return "".join(words)


def building_address(value):
    # Hold possible shared buildings across categories, rather than silently merge.
    street = re.split(r"[,#]|\b(?:suite|unit|ste|floor|apt|apartment|room|rm|fl)\b", str(value or ""), maxsplit=1, flags=re.I)[0]
    return seattle_address(street)


def building_collision(row, addresses):
    state, zip5, city = seattle_place(row)
    for other_state, other_zip, other_city in addresses.get(building_address(row["address"]), ()):
        if other_state == state and (not other_zip or not other_city or other_zip == zip5 or other_city == city):
            return True
        if (not other_state or other_state != state) and other_zip == zip5:
            return True
        if not other_state and (not other_city or other_city == city):
            return True
    return False


def seattle_place(row):
    z = str(row["zip"] or "").strip()
    return (key(row["state"]), z[:5] if re.fullmatch(r"\d{5}(?:-\d{4})?", z) else "", key(row["city"]))


def seattle_collision(row, addresses):
    state, zip5, city = seattle_place(row)
    for other_state, other_zip, other_city in addresses.get(seattle_address(row["address"]), ()):
        if other_state == state and (not other_zip or not other_city or other_zip == zip5 or other_city == city):
            return True
        if (not other_state or other_state != state) and other_zip == zip5:
            return True
        if not other_state and (not other_city or other_city == city):
            return True
    return False


# Expanded only to places in the vetted, King County boundary-checked HSD feed.
SEATTLE_COUNTY_CITIES = frozenset(key(city) for city in ('Auburn', 'Bellevue', 'Burien', 'Carnation', 'Covington', 'Des Moines', 'Fall City', 'Federal Way', 'Issaquah', 'Kenmore', 'Kent', 'Kirkland', 'North Bend', 'Pacific', 'Redmond', 'Renton', 'Sammamish', 'SeaTac', 'Seattle', 'Shoreline', 'Tukwila', 'Woodinville'))


def plan(conn, text):
    seen_source, seen_location, seen_title = set(), set(), set()
    parsed = parse_csv(text)
    piloting = any(key(row["source_name"]) == key(SEATTLE_SOURCE) for _, row in parsed)
    addresses, buildings, seattle_payloads = {}, {}, {}
    for row in conn.execute("SELECT source_name,source_record_id,category,title,address,city,state,zip FROM grants"):
        if row["address"]:
            buildings.setdefault(building_address(row["address"]), []).append(seattle_place(row))
        if piloting and row["address"]:
            addresses.setdefault(seattle_address(row["address"]), []).append(seattle_place(row))
        if row["source_name"] and row["source_record_id"]:
            seen_source.add(source_key(row))
        if row["address"] and row["city"]:
            seen_location.add(location_key(row))
        if row["address"] and row["title"]:
            seen_title.add(title_key(row))
    # Also honor the separate provenance ledger, if previously imported there.
    provenance_fields = "source_name,source_record_id,raw_data" if piloting else "source_name,source_record_id"
    for row in conn.execute("SELECT " + provenance_fields + " FROM resource_source_records"):
        sk = source_key(row)
        seen_source.add(sk)
        if piloting and sk[0] == key(SEATTLE_SOURCE):
            try:
                seattle_payloads[sk] = json.loads(row["raw_data"])
            except (TypeError, ValueError):
                pass
    candidates, outcome = [], []
    for line, row in parsed:
        reason = validate(row)
        if reason:
            outcome.append([line, "held", reason])
            continue
        sk, lk, tk = source_key(row), location_key(row), title_key(row)
        if sk[0] == key(SEATTLE_SOURCE):
            if row["source_url"] != SEATTLE_URL or row["state"] != "WA" or key(row["city"]) not in SEATTLE_COUNTY_CITIES or row["category"] != "food":
                outcome.append([line, "held", "unexpected Seattle HSD source or location"])
                continue
            if sk in seen_source:
                if seattle_payloads.get(sk) == row:
                    outcome.append([line, "duplicate", "exact Seattle source replay"])
                else:
                    outcome.append([line, "held", "Seattle source payload changed or provenance missing"])
                continue
            if seattle_collision(row, addresses):
                outcome.append([line, "held", "Seattle address already exists or is ambiguous"])
                continue
            seattle_payloads[sk] = row.copy()
        if sk in seen_source or lk in seen_location or tk in seen_title:
            outcome.append([line, "duplicate", "existing or repeated source/address"])
            continue
        if building_collision(row, buildings):
            outcome.append([line, "held", "possible shared building or conflicting location across categories"])
            continue
        buildings.setdefault(building_address(row["address"]), []).append(seattle_place(row))
        if piloting:
            addresses.setdefault(seattle_address(row["address"]), []).append(seattle_place(row))
        seen_source.add(sk)
        seen_location.add(lk)
        seen_title.add(tk)
        candidates.append(row)
        outcome.append([line, "new_draft", ""])
    counts = {k: sum(o[1] == k for o in outcome) for k in ("new_draft", "duplicate", "held")}
    digest = hashlib.sha256(json.dumps([hashlib.sha256(text.encode()).hexdigest(), outcome], separators=(",", ":")).encode()).hexdigest()
    return candidates, {"rows": len(outcome), **counts, "preview_digest": digest, "outcomes": outcome}

def backup_database():
    folder = STAGING_DB.parent / "review-backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink() or folder.resolve() != folder:
        raise RuntimeError("Backup directory must not be a symlink")
    folder.chmod(0o700)
    fd, name = tempfile.mkstemp(prefix="before-review-", suffix=".sqlite", dir=folder)
    os.close(fd)
    with closing(sqlite3.connect(STAGING_DB.as_uri() + "?mode=ro", uri=True)) as src, closing(sqlite3.connect(name)) as dest:
        src.backup(dest)
        if dest.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError("Backup failed integrity check")
    return Path(name).name

@router.post("/v2/staging/review-import/preview", dependencies=[Depends(require_admin)])
def preview(payload: Intake):
    staging_only()
    with closing(db.get_conn()) as conn:
        conn.execute("BEGIN")
        _, stats = plan(conn, payload.csv_text)
        return stats

@router.post("/v2/staging/review-import/apply", dependencies=[Depends(require_admin)])
def apply(payload: Intake):
    staging_only()
    if not re.fullmatch(r"[0-9a-f]{64}", payload.preview_digest):
        raise HTTPException(422, "Preview this exact batch first")
    with closing(db.get_conn()) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
            candidates, stats = plan(conn, payload.csv_text)
            if payload.preview_digest != stats["preview_digest"]:
                raise HTTPException(409, "Batch changed; preview again")
            if not candidates:
                conn.rollback()
                return {**stats, "inserted": 0}
            backup = backup_database()
            before = conn.execute("SELECT count(*) FROM grants WHERE status='published'").fetchone()[0]
            now = datetime.now(timezone.utc).isoformat()
            for r in candidates:
                fields = ("source_record_id", "category", "title", "state", "city", "address", "zip", "lat", "lng", "phone", "source_name", "source_url")
                if "working_hours_review" in r:
                    fields += ("working_hours",)
                cur = conn.execute("INSERT INTO grants (" + ",".join(fields) + ",status,summary,url,imported_at) VALUES (" + ",".join("?" for _ in range(len(fields)+4)) + ")", [r[f] for f in fields]+["draft", "Preliminary review only. Confirm details and release rights before publishing.", r["source_url"], now])
                conn.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)", (cur.lastrowid, r["source_name"], r["source_record_id"], json.dumps(r, ensure_ascii=False)))
            if conn.execute("SELECT count(*) FROM grants WHERE status='published'").fetchone()[0] != before or conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Import integrity check failed")
            conn.commit()
            return {**stats, "inserted": len(candidates), "backup": backup}
        except Exception:
            conn.rollback()
            raise


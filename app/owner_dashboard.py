"""Staging-only, read-only owner dashboard sessions. No legacy credentials in UI.

Password verifier is provisioned out of band by the server operator. Session
secrets are random, hashed at rest in process memory, bounded and revocable.
A restart invalidates sessions; multiple workers may require reauthentication.
"""
import hashlib
import hmac
import os
import re
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from app import db
from app.control_center import control_center_summary

router = APIRouter()
PREFIX = "/api/v2/owner-dashboard"
SUMMARY_PATH = PREFIX + "/summary"
ORIGIN = "https://staging.myhelpmap.com"
COOKIE = "__Host-helpmap-owner"
HASH_SETTING = "HELPMAP_OWNER_DASHBOARD_PASSWORD_HASH"
STAGE_SETTING = "HELPMAP_OWNER_DASHBOARD_STAGE_ONLY"
HASH_ROUNDS = 600_000
ABSOLUTE_SECONDS = 8 * 3600
IDLE_SECONDS = 30 * 60
MAX_SESSIONS = 4
MAX_LOGIN_ATTEMPTS = 8
LOGIN_WINDOW = 300
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}", re.ASCII)
VERIFIER_PATTERN = re.compile(r"pbkdf2-sha256:600000:([0-9a-f]{32}):([0-9a-f]{64})", re.ASCII)


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=256)


@dataclass
class Session:
    issued: float
    last_seen: float
    csrf: str


class OwnerSessions:
    def __init__(self, verifier=None, clock=time.monotonic):
        self.verifier = verifier
        self.clock = clock
        self.lock = Lock()
        self.sessions = {}
        self.attempts = []

    @classmethod
    def configured(cls):
        raw = os.getenv(HASH_SETTING, "")
        match = VERIFIER_PATTERN.fullmatch(raw)
        try:
            staging = (os.getenv(STAGE_SETTING) == "staging" and
                       db.DB_PATH.resolve().is_relative_to(Path("/srv/helpmap-staging")))
        except (OSError, RuntimeError):
            staging = False
        if not (staging and match):
            return cls()
        return cls(tuple(bytes.fromhex(v) for v in match.groups()))

    @property
    def enabled(self):
        return self.verifier is not None

    def purge(self, now):
        for key, value in list(self.sessions.items()):
            if now - value.issued >= ABSOLUTE_SECONDS or now - value.last_seen >= IDLE_SECONDS:
                self.sessions.pop(key)

    def admit_login(self):
        with self.lock:
            now = self.clock()
            self.attempts = [at for at in self.attempts if now - at < LOGIN_WINDOW]
            if len(self.attempts) >= MAX_LOGIN_ATTEMPTS:
                return False
            self.attempts.append(now)
            return True

    def authenticate(self, password):
        if not self.enabled:
            return None
        salt, expected = self.verifier
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ROUNDS)
        if not hmac.compare_digest(digest, expected):
            return None
        raw = secrets.token_urlsafe(32)
        key = hashlib.sha256(raw.encode("ascii")).digest()
        with self.lock:
            now = self.clock()
            self.purge(now)
            # Successful login is still counted in the global quota. Do not
            # let an attacker use a valid login to reset other attempt limits.
            while len(self.sessions) >= MAX_SESSIONS:
                oldest = min(self.sessions, key=lambda k: self.sessions[k].last_seen)
                self.sessions.pop(oldest)
            record = Session(now, now, secrets.token_urlsafe(32))
            self.sessions[key] = record
            return raw, record.csrf

    def lookup(self, raw, *, revoke=False, csrf=None):
        if not self.enabled or not isinstance(raw, str) or not TOKEN_PATTERN.fullmatch(raw):
            return None
        key = hashlib.sha256(raw.encode("ascii")).digest()
        with self.lock:
            now = self.clock()
            self.purge(now)
            record = self.sessions.get(key)
            if record is None:
                return None
            if revoke:
                if not isinstance(csrf, str) or not TOKEN_PATTERN.fullmatch(csrf) or not hmac.compare_digest(csrf, record.csrf):
                    return None
                self.sessions.pop(key)
            else:
                record.last_seen = now
            return record.csrf


def configure_owner_dashboard(app):
    app.state.owner_sessions = OwnerSessions.configured()


def state(request):
    sessions = getattr(request.app.state, "owner_sessions", None)
    if sessions is None or not sessions.enabled:
        raise HTTPException(503, "Owner sign-in disabled")
    return sessions


def require_origin(request):
    # Staging is behind Nginx Basic Auth. A second, independent password is
    # provisioned only for the owner; no trust in proxy-provided username/IP.
    if (request.headers.getlist("origin") != [ORIGIN] or
            request.headers.get("sec-fetch-site") not in (None, "same-origin")):
        raise HTTPException(403, "Same-origin request required")


def cookie_raw(request):
    return request.cookies.get(COOKIE)


def require_owner(request):
    csrf = state(request).lookup(cookie_raw(request))
    if csrf is None:
        raise HTTPException(401, "Sign in required")
    return csrf


def private_json(content, status_code=200):
    return JSONResponse(content, status_code=status_code,
                        headers={"Cache-Control":"no-store", "Referrer-Policy":"no-referrer"})


@router.get("/owner-dashboard", include_in_schema=False)
def dashboard():
    return RedirectResponse("/web/owner-dashboard.html", headers={"Cache-Control":"no-store"})


@router.get(PREFIX + "/session", include_in_schema=False)
def session(request: Request):
    try:
        sessions = state(request)
    except HTTPException:
        return private_json({"status":"disabled"}, 503)
    csrf = sessions.lookup(cookie_raw(request))
    return private_json({"status":"signed_in", "csrf":csrf} if csrf else {"status":"signed_out"})


@router.post(PREFIX + "/login", include_in_schema=False)
async def login(request: Request):
    sessions = state(request)
    require_origin(request)
    if request.headers.get("content-type","").split(";",1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "JSON required")
    if not sessions.admit_login():
        raise HTTPException(429, "Try again later", headers={"Retry-After":str(LOGIN_WINDOW)})
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 2048:
            raise HTTPException(413, "Body too large")
        body.extend(chunk)
    try:
        msg = Login.model_validate_json(bytes(body))
    except ValidationError:
        raise HTTPException(422, "Invalid login")
    try:
        result = await run_in_threadpool(sessions.authenticate, msg.password)
    except UnicodeEncodeError:
        raise HTTPException(422, "Invalid login")
    if result is None:
        raise HTTPException(401, "Invalid login")
    raw, csrf = result
    response = private_json({"status":"signed_in", "csrf":csrf})
    response.set_cookie(COOKIE, raw, max_age=ABSOLUTE_SECONDS,
                        secure=True, httponly=True, samesite="strict", path="/")
    return response


@router.post(PREFIX + "/logout", include_in_schema=False)
def logout(request: Request):
    sessions = state(request)
    require_origin(request)
    if (len(request.headers.getlist("x-owner-csrf")) != 1 or
            sessions.lookup(cookie_raw(request), revoke=True, csrf=request.headers.get("x-owner-csrf")) is None):
        raise HTTPException(403, "Invalid owner session")
    response = private_json({"status":"signed_out"})
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")
    return response


@router.get(SUMMARY_PATH, include_in_schema=False)
def dashboard_summary(request: Request, hours: int = Query(168, ge=1, le=2160)):
    require_owner(request)
    # This read-only endpoint returns the already suppressed and aggregated
    # report only; browser cookies NEVER grant technical/admin API permission.
    return private_json(control_center_summary(request, window_hours=hours))

import os
from hmac import compare_digest

from fastapi import Header, HTTPException, Request, status
from fastapi.responses import JSONResponse


ADMIN_TOKEN = os.getenv("ADMIN_TOKEN")

if not ADMIN_TOKEN:
    raise RuntimeError(
        "ADMIN_TOKEN environment variable is required. "
        "Set it before starting the HelpMap API."
    )


def require_admin(x_admin_token: str = Header(default="")):
    if not compare_digest(x_admin_token.encode("utf-8"), ADMIN_TOKEN.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid admin token required",
        )
    return True


# Optional credentials are limited by route, not by a caller-supplied role.
# Existing full ADMIN_TOKEN behavior is intentionally unchanged everywhere else.
SCOPED_HEADER = "x-helpmap-scoped-token"
MAX_CREDENTIAL_BYTES = 4096


class AdminCredentialHeaderGuard:
    """Reject ambiguous admin credential headers before any route parser.

    Legacy and scoped routes accept exactly one header family. This guard
    protects legacy scalar-header dependencies and manual token checks from
    duplicate/dual headers. No header values are retained or logged.
    """
    _families = (b"x-admin-token", b"x-helpmap-scoped-token")
    def __init__(self, app):
        self.app=app

    async def __call__(self, scope, receive, send):
        if scope["type"]=="http" and scope.get("path","").startswith("/api/"):
            credentials=[value for name,value in scope.get("headers",()) if name.lower() in self._families]
            if len(credentials)>1 or any(len(value)>MAX_CREDENTIAL_BYTES for value in credentials):
                response=JSONResponse({"detail":"Valid authorized token required"},status_code=401,
                                      headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
                return await response(scope,receive,send)
        return await self.app(scope,receive,send)



def configure_scoped_credentials(app):
    """Load each optional scope once at app creation; fail closed on bad config."""
    import re
    configured = {}
    for scope, setting in (
        ("control_center", "HELPMAP_CONTROL_CENTER_TOKEN"),
        ("review_moderation", "HELPMAP_REVIEW_MODERATOR_TOKEN"),
    ):
        value = os.getenv(setting)
        if value is None or value == "":
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", value):
            raise RuntimeError("Invalid optional HelpMap scoped credential configuration")
        token = value.encode("ascii")
        if compare_digest(token, ADMIN_TOKEN.encode("utf-8")) or any(
            compare_digest(token, previous) for previous in configured.values()
        ):
            raise RuntimeError("HelpMap credentials must be distinct")
        configured[scope] = token
    app.state.scoped_credentials = configured


def _deny_scoped():
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Valid authorized token required",
    )


def _require_scope(request, scope):
    # Explicit header families and no ambiguous duplicate/combined values.
    legacy = request.headers.getlist("x-admin-token")
    scoped = request.headers.getlist(SCOPED_HEADER)
    if len(legacy) + len(scoped) != 1:
        _deny_scoped()
    presented = (legacy or scoped)[0].encode("utf-8")
    if not presented or len(presented) > MAX_CREDENTIAL_BYTES:
        _deny_scoped()
    # The full admin credential remains accepted for both existing workflows
    # and the updated scoped UI; legacy header never accepts a limited key.
    is_admin = compare_digest(presented, ADMIN_TOKEN.encode("utf-8"))
    permitted = getattr(request.app.state, "scoped_credentials", {}).get(scope) if scope is not None else None
    is_scoped = bool(scoped and permitted is not None and compare_digest(presented, permitted))
    if not (is_admin or is_scoped):
        _deny_scoped()
    return True


def require_control_center(request: Request):
    return _require_scope(request, "control_center")


def require_review_moderator(request: Request):
    return _require_scope(request, "review_moderation")


def require_evidence_export_owner(request: Request):
    """A private export needs the owner/admin key, never a scoped moderator key."""
    return _require_scope(request, None)

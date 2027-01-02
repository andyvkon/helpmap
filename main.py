import os
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import MutableHeaders

from app.start_v2 import mount_static_and_routes
from app.security import configure_scoped_credentials, AdminCredentialHeaderGuard
from app.control_center import ApiMetrics, ApiMetricsMiddleware, SUMMARY_PATH
from app.map_read_capacity import MapReadCapacity
from app.privacy_metrics import router as visit_metrics_router
from app.owner_dashboard import router as owner_dashboard_router, configure_owner_dashboard
from app.security_enforcement import router as security_events_router, SecurityControlMiddleware


def allowed_public_origins(config: str) -> tuple[str, ...]:
    """Parse serialized HTTP(S) origins with no wildcard, credentials, or paths."""
    origins = []
    for raw in config.split(","):
        raw = raw.strip()
        if not raw:
            continue
        parsed = urlsplit(raw)
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Use comma-separated HTTP(S) origins in HELPMAP_PUBLIC_ORIGINS") from exc
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or any(char.isspace() for char in raw)
            or parsed.path
            or "?" in raw
            or "#" in raw
            or "*" in raw
            or "\\" in raw
            or port == 0
            or raw.endswith(":")
        ):
            raise ValueError("Use comma-separated HTTP(S) origins in HELPMAP_PUBLIC_ORIGINS")
        # Browser Origin values omit default ports and serialize hosts in lowercase.
        hostname = parsed.hostname.lower()
        if ":" in hostname:
            hostname = f"[{hostname}]"
        if port is not None and port != {"http": 80, "https": 443}[parsed.scheme]:
            hostname = f"{hostname}:{port}"
        origin = f"{parsed.scheme}://{hostname}"
        if origin not in origins:
            origins.append(origin)
    return tuple(origins)


class PublicApiCors(CORSMiddleware):
    async def __call__(self, scope, receive, send):
        if (
            scope["type"] == "http"
            and scope["path"].startswith("/api/")
            and not scope["path"].startswith("/api/v2/control-center/")
            and not scope["path"].startswith("/api/v2/owner-dashboard/")
            and scope["path"].rstrip("/") != SUMMARY_PATH
            and not scope["path"].startswith("/api/v2/admin/")
            and scope["method"] in {"GET", "HEAD", "OPTIONS"}
        ):
            return await super().__call__(scope, receive, send)
        return await self.app(scope, receive, send)


# Non-map public pages have external same-origin scripts/styles only. This
# dedicated allowlist prevents the map's Leaflet/tile/geolocation dependencies
# from broadening policy for information, review and public-link pages.
STRICT_PUBLIC_SHELLS = frozenset(
    "/web/helpmap/" + name + ".html"
    for name in ("resource","roadmap","impact","reviews","services","statistics","favorites","partnership","about")
)
STRICT_PUBLIC_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'"
)


class ResponsePrivacy:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
                headers.setdefault("Permissions-Policy", "geolocation=(self), camera=(), microphone=()")
                if path == "/api" or path.startswith("/api/") or path in {"/web/admin.html", "/web/control-center.html", "/web/owner-dashboard.html", "/owner-dashboard", "/web/card-audit.html", "/control-center", "/web/review-moderation.html", "/web/partnership-inbox.html"}:
                    headers["Cache-Control"] = "no-store"
                    headers["Referrer-Policy"] = "no-referrer"
                if path in STRICT_PUBLIC_SHELLS:
                    headers["Cache-Control"] = "no-store"
                    headers["Content-Security-Policy"] = STRICT_PUBLIC_CSP
                    headers["Referrer-Policy"] = "no-referrer"
                    headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
                if path in {"/web/admin.html", "/web/control-center.html", "/web/owner-dashboard.html", "/web/card-audit.html", "/web/review-moderation.html", "/web/partnership-inbox.html"}:
                    headers["Content-Security-Policy"] = (
                        "default-src 'none'; script-src 'self'; style-src 'self'; "
                        "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
                    )
            await send(message)

        return await self.app(scope, receive, send_with_headers)


def create_app() -> FastAPI:
    app = FastAPI(title="Edu Grants API", version="0.1.0")
    configure_scoped_credentials(app)
    configure_owner_dashboard(app)
    public_origins = allowed_public_origins(os.getenv("HELPMAP_PUBLIC_ORIGINS", ""))
    if public_origins:
        app.add_middleware(
            PublicApiCors,
            allow_origins=public_origins,
            allow_credentials=False,
            allow_methods=["GET", "HEAD"],
            allow_headers=[],
        )

    app.add_middleware(MapReadCapacity)
    app.add_middleware(AdminCredentialHeaderGuard)
    app.add_middleware(ResponsePrivacy)
    app.add_middleware(SecurityControlMiddleware)
    app.state.api_metrics = ApiMetrics()
    app.add_middleware(ApiMetricsMiddleware, metrics=app.state.api_metrics)

    app.include_router(visit_metrics_router)
    app.include_router(owner_dashboard_router)
    app.include_router(security_events_router)
    mount_static_and_routes(app)
    return app


app = create_app()

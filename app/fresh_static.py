"""Serve updated public UI code without relying on browser cache clearing."""
from pathlib import PurePosixPath
from starlette.staticfiles import StaticFiles

class FreshStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        # Every released HTML/JS/CSS shell response, including a revalidation,
        # must be refreshed. Keep API routes and static map data/images separate.
        if response.status_code in (200, 206, 304) and (
            PurePosixPath(path).suffix.lower() in {".html", ".js", ".css", ".webmanifest"}
            or response.headers.get("content-type", "").startswith("text/html")
        ):
            response.headers["Cache-Control"] = "no-store, max-age=0"
        return response

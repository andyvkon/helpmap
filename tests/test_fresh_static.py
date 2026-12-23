from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.fresh_static import FreshStaticFiles

def test_ui_release_no_store_without_affecting_map_data(tmp_path):
    for name in ("index.html", "app.js", "style.css", "manifest.webmanifest", "map.json", "icon.png"):
        (tmp_path/name).write_text(name)
    app=FastAPI()
    app.mount("/web", FreshStaticFiles(directory=tmp_path,html=True), name="web")
    with TestClient(app) as client:
        for name in ("index.html", "app.js", "style.css", "manifest.webmanifest"):
            first=client.get("/web/"+name)
            assert first.status_code==200
            assert first.headers["cache-control"]=="no-store, max-age=0"
            second=client.get("/web/"+name,headers={"If-None-Match":first.headers["etag"]})
            assert second.status_code==304 and second.headers["cache-control"]=="no-store, max-age=0"
        assert client.get("/web/").headers["cache-control"]=="no-store, max-age=0"
        assert "cache-control" not in client.get("/web/map.json").headers
        assert "cache-control" not in client.get("/web/icon.png").headers
        assert client.get("/web/missing.js").status_code==404

# CI uses unittest discovery, so run the same real ASGI test there too.
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
class FreshStaticTests(unittest.TestCase):
    def test_http_cache_policy_and_boundaries(self):
        with TemporaryDirectory() as d:
            test_ui_release_no_store_without_affecting_map_data(Path(d))

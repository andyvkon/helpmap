import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import db


class WebSecurityTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(db, "DB_PATH", Path(folder) / "web-security-test.db"))
        self.enterContext(patch.dict(os.environ, {
            "ADMIN_TOKEN": os.environ.get("ADMIN_TOKEN", "isolated-security-fixture"),
            "HELPMAP_PUBLIC_ORIGINS": "",
        }))
        from main import create_app, allowed_public_origins
        self.create_app = create_app
        self.parse_origins = allowed_public_origins
        self.client = self.enterContext(TestClient(create_app()))
        with db.get_conn() as conn:
            conn.execute("INSERT INTO grants(title,category,status) VALUES ('Visible fixture','legal','published')")
            conn.execute("INSERT INTO grants(title,category,status) VALUES ('Draft fixture','legal','draft')")

    def test_same_origin_is_default_and_no_credentials_cors(self):
        response = self.client.get("/api/v2/grants/", headers={"Origin": "https://unconfigured.example"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("access-control-allow-origin", response.headers)
        self.assertNotIn("access-control-allow-credentials", response.headers)
        self.assertEqual([x["title"] for x in response.json()], ["Visible fixture"])

    def test_configured_origin_only_for_reading_public_api(self):
        with patch.dict(os.environ, {"HELPMAP_PUBLIC_ORIGINS": "https://Map.EXAMPLE:443"}):
            client = self.enterContext(TestClient(self.create_app()))
        allowed = {"Origin": "https://map.example"}
        response = client.get("/api/v2/grants/", headers=allowed)
        self.assertEqual(response.headers["access-control-allow-origin"], "https://map.example")
        self.assertNotIn("access-control-allow-credentials", response.headers)
        self.assertNotIn("access-control-allow-origin", client.get("/web/admin.html", headers=allowed).headers)
        denied = client.options("/api/v2/grants/", headers={
            **allowed, "Access-Control-Request-Method": "PATCH", "Access-Control-Request-Headers": "X-Admin-Token",
        })
        self.assertEqual(denied.status_code, 400)
        with_read = client.options("/api/v2/grants/", headers={
            **allowed, "Access-Control-Request-Method": "GET",
        })
        self.assertEqual(with_read.status_code, 200)

    def test_malformed_origins_are_rejected(self):
        for value in ["*", "https://*.example.com", "https://example.com/", "https://example.com/api",
                      "https://name@example.com", "ftp://example.com", "https://localhost:notaport",
                      "https://example.com#fragment", "https://example.com?"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.parse_origins(value)
        self.assertEqual(self.parse_origins("http://127.0.0.1:8001, https://map.example"),
                         ("http://127.0.0.1:8001", "https://map.example"))

    def test_draft_authorization_and_api_cache_policy(self):
        path = "/api/v2/grants/?include_status=published,draft"
        rejected = self.client.get(path)
        self.assertEqual(rejected.status_code, 401)
        self.assertEqual(rejected.headers["cache-control"], "no-store")
        authorized = self.client.get(path, headers={"X-Admin-Token": os.environ["ADMIN_TOKEN"]})
        self.assertEqual(authorized.status_code, 200)
        self.assertEqual({x["title"] for x in authorized.json()}, {"Draft fixture", "Visible fixture"})
        self.assertEqual(authorized.headers["cache-control"], "no-store")
        self.assertEqual(authorized.headers["referrer-policy"], "no-referrer")

    def test_public_map_and_admin_headers_preserve_expected_behavior(self):
        public = self.client.get("/web/helpmap/index.html")
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.headers["referrer-policy"], "strict-origin-when-cross-origin")
        self.assertEqual(public.headers["x-content-type-options"], "nosniff")
        self.assertIn("geolocation=(self)", public.headers["permissions-policy"])
        admin = self.client.get("/web/admin.html")
        self.assertEqual(admin.status_code, 200)
        self.assertEqual(admin.headers["cache-control"], "no-store")
        self.assertEqual(admin.headers["x-frame-options"], "DENY")
        self.assertIn("connect-src 'self'", admin.headers["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", admin.headers["content-security-policy"])
        self.assertIn('type="password"', admin.text)
        self.assertNotIn("cdn.tailwindcss.com", admin.text)
        self.assertNotIn("dev-admin", admin.text)
        self.assertEqual(self.client.get("/web/helpmap-admin.js").status_code, 200)


if __name__ == "__main__":
    unittest.main()

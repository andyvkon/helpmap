"""Combined release wiring/privacy tests. No live server or user data."""
import os
from pathlib import Path
from urllib.parse import urljoin
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import db

with TemporaryDirectory() as tmp, patch.object(db,"DB_PATH",Path(tmp)/"boot.db"), patch.dict(os.environ,{"ADMIN_TOKEN": os.environ.get("ADMIN_TOKEN", "integration-synthetic")}):
    from main import create_app


class IntegratedReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(db,"DB_PATH",Path(tmp)/"test.db"))
        self.enterContext(patch("app.security.ADMIN_TOKEN","integration-synthetic"))
        self.enterContext(patch.dict(os.environ,{"HELPMAP_PUBLIC_ORIGINS":"https://fixture.invalid","HELPMAP_REVIEW_QUARANTINE_DIR":""}))
        self.client=self.enterContext(TestClient(create_app()))

    def test_navigation_and_private_shell_headers(self):
        public=self.client.get("/")
        self.assertEqual(public.status_code,200)
        self.assertIn('id="aboutHelpMap" href="./about.html"',public.text)
        about=self.client.get(urljoin(str(public.url),"./about.html"))
        self.assertEqual(about.status_code,200)
        self.assertIn('data-hm-page="about"',about.text)
        # Same public destinations, now reachable through the standalone
        # About navigation. Verify actual HTTP route, not just static markup.
        for route in ("/community-reviews","/professional-reviews","/web/helpmap/impact.html","/web/helpmap/roadmap.html"):
            self.assertIn('href="'+route+'"',about.text)
            self.assertEqual(self.client.get(route).status_code,200)
        self.assertIn('href="/web/helpmap/favorites.html" id="helpmapFavoritesLink"',about.text)
        self.assertEqual(self.client.get("/web/helpmap/favorites.html").status_code,200)
        self.assertEqual(about.headers["cache-control"],"no-store")
        self.assertEqual(about.headers["referrer-policy"],"no-referrer")
        self.assertEqual(about.headers["permissions-policy"],"geolocation=(), camera=(), microphone=()")
        self.assertIn("frame-ancestors 'none'",about.headers["content-security-policy"])
        self.assertEqual(self.client.get("/reviews").status_code,200)
        self.assertIn("?kind=community",str(self.client.get("/community-reviews").url))
        self.assertIn("?kind=expert",str(self.client.get("/professional-reviews").url))
        self.assertNotIn('href="/control-center"',public.text)
        self.assertNotIn('href="/control-center"',about.text)
        self.assertIn('href="/control-center"',self.client.get("/web/admin.html").text)
        for path in ("/web/review-moderation.html","/control-center","/web/admin.html"):
            response=self.client.get(path)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers["cache-control"],"no-store")
            self.assertIn("frame-ancestors 'none'",response.headers["content-security-policy"])

    def test_protected_routes_and_quarantine_off(self):
        headers={"Origin":"https://fixture.invalid","X-Admin-Token":"integration-synthetic"}
        for path in ("/api/v2/admin/reviews","/api/v2/control-center/summary"):
            self.assertEqual(self.client.get(path).status_code,401)
            authorized=self.client.get(path,headers=headers)
            self.assertEqual(authorized.status_code,200)
            self.assertNotIn("access-control-allow-origin",authorized.headers)
            self.assertEqual(authorized.headers["cache-control"],"no-store")
        self.assertEqual(self.client.post("/api/v2/reviews/quarantine",json={}).status_code,503)
        self.assertEqual(self.client.get("/api/v2/admin/reviews/quarantine").status_code,401)
        self.assertEqual(self.client.get("/api/v2/admin/reviews/quarantine",headers=headers).status_code,503)


if __name__=="__main__":
    unittest.main()

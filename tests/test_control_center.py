import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db

# No production token: module import creates an application and initializes a local DB.
with TemporaryDirectory() as bootstrap, patch.object(db, "DB_PATH", Path(bootstrap) / "bootstrap.db"), patch.dict(os.environ, {"ADMIN_TOKEN": os.environ.get("ADMIN_TOKEN", "synthetic-monitor-test")}):
    from main import create_app
from app.control_center import ApiMetrics, MAP_READ_GROUPS
from app.map_read_capacity import HEAVY_READS

TOKEN = "synthetic-monitor-test"
SUMMARY = "/api/v2/control-center/summary"


class ControlCenterTest(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(db, "DB_PATH", Path(self.folder) / "fixture.db"))
        self.enterContext(patch("app.security.ADMIN_TOKEN", TOKEN))
        self.enterContext(patch.dict(os.environ, {"HELPMAP_PUBLIC_ORIGINS": "https://allow.example"}))
        self.app = create_app()
        self.client = self.enterContext(TestClient(self.app))
        self.auth = {"X-Admin-Token": TOKEN}

    def summary(self):
        response = self.client.get(SUMMARY, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_requires_admin_and_never_retains_credentials(self):
        unauthorized = self.client.get(SUMMARY)
        self.assertEqual(unauthorized.status_code, 401)
        self.assertEqual(unauthorized.headers["cache-control"], "no-store")
        self.assertEqual(self.client.get(SUMMARY, headers={"X-Admin-Token": "incorrect"}).status_code, 401)
        data = self.summary()
        self.assertEqual(data["api_responses_observed"], 0)  # Summary route excluded.
        self.assertEqual(data["control_center_authorization_denials"], 2)
        self.assertIsNone(data["response_latency_bucket_upper_ms"]["p50"])
        self.assertNotIn(TOKEN, str(data))
        self.assertEqual(data["threat_detection"], "passive_indicators_only")
        self.assertEqual(data["passive_security_signals"]["protected_route_denial"],2)
        self.assertEqual(data["resource_database_main_file_bytes"], db.DB_PATH.stat().st_size)

    def test_aggregate_status_codes_latency_and_no_path_query_or_identity(self):
        responses = [
            self.client.get("/api/v2/statistics?scope=public&query=NeverRecordSearchString"),
            self.client.get("/api/v2/statistics?scope=review"),
            self.client.get("/api/private-path-marker?private=NeverRecordSearchString",
                headers={"X-Forwarded-For": "192.0.2.44", "User-Agent": "NeverRecordUserAgent"}),
        ]
        self.assertEqual([r.status_code for r in responses], [200, 401, 404])
        data = self.summary()
        self.assertEqual(data["api_responses_observed"], 3)
        self.assertEqual(data["response_indicators"]["401"], 1)
        self.assertEqual(data["response_indicators"]["404"], 1)
        self.assertEqual(data["http_status_classes"]["2xx"], 1)
        self.assertEqual(data["http_status_classes"]["4xx"], 2)
        self.assertGreater(data["response_latency_bucket_upper_ms"]["p50"], 0)
        for forbidden in ("192.0.2.44", "NeverRecordSearchString", "NeverRecordUserAgent", "private-path-marker"):
            self.assertNotIn(forbidden, str(data))
        self.assertEqual(self.summary()["api_responses_observed"], 3)

    def test_passive_indicators_retain_no_request_detail(self):
        self.client.get("/api/v2/statistics",params={"probe":"union select"})
        self.client.get("/api/v2/statistics",params={"probe":"<script> NeverRecordThis"})
        self.client.get("/api/v2/admin/reviews")
        data=self.summary()
        self.assertEqual(data["passive_security_signals"]["possible_sql_pattern"],1)
        self.assertEqual(data["passive_security_signals"]["possible_script_pattern"],1)
        self.assertEqual(data["passive_security_signals"]["protected_route_denial"],1)
        self.assertNotIn("NeverRecordThis",str(data))
        self.assertNotIn("union select",str(data))

    def test_monitor_is_same_origin_and_shell_csp(self):
        response = self.client.get(SUMMARY, headers={**self.auth, "Origin": "https://allow.example"})
        self.assertNotIn("access-control-allow-origin", response.headers)
        preflight = self.client.options(SUMMARY, headers={"Origin": "https://allow.example",
            "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "X-Admin-Token"})
        self.assertNotIn("access-control-allow-origin", preflight.headers)
        shell = self.client.get("/control-center")
        self.assertEqual(shell.status_code, 200)
        self.assertEqual(shell.headers["cache-control"], "no-store")
        self.assertIn("default-src 'none'", shell.headers["content-security-policy"])
        self.assertIn("form-action 'none'", shell.headers["content-security-policy"])
        self.assertIn('id="metrics"', shell.text)
        self.assertIn("hidden", shell.text)
        self.assertIn('type="password"', shell.text)
        self.assertNotIn(TOKEN, shell.text)
        self.assertEqual(self.client.get("/web/control-center.js").status_code, 200)

    def test_independent_process_observation_windows(self):
        self.client.get("/api/v2/statistics")
        other = self.enterContext(TestClient(create_app()))
        self.assertEqual(self.summary()["api_responses_observed"], 1)
        self.assertEqual(other.get(SUMMARY, headers=self.auth).json()["api_responses_observed"], 0)

    def test_map_read_group_metrics_are_fixed_and_not_search_or_visitor_tracking(self):
        self.assertEqual(set(MAP_READ_GROUPS),set(HEAVY_READS))
        self.assertEqual(self.client.get("/api/v2/statistics?query=NeverRecordThisMapSearch").status_code,200)
        self.client.get("/api/v2/statistics?scope=review")
        self.client.get("/api/v2/not-a-map-thing?query=NeverRecordThisMapSearch")
        groups=self.summary()["map_read_group_metrics"]
        self.assertEqual(set(groups),set(MAP_READ_GROUPS.values()))
        self.assertEqual(groups["national_statistics"]["responses"],2)
        self.assertEqual(groups["national_statistics"]["successful_responses"],1)
        self.assertEqual(groups["nearby"]["responses"],0)
        self.assertIsNone(groups["nearby"]["success_latency_p95_upper_ms"])
        self.assertNotIn("NeverRecordThisMapSearch",str(groups))
        self.assertNotIn("not-a-map-thing",str(groups))

    def test_busy_and_failed_responses_never_improve_success_latency(self):
        counters=ApiMetrics()
        for status,ms,failed in [(200,900,False),(429,1,False),(422,2,False),(200,10,True),(None,10,True)]:
            counters.record(status,ms,failed,"nearby")
        counters.record(200,1,False,"arbitrary-untrusted-label")
        groups=counters.snapshot()["map_read_group_metrics"]
        self.assertEqual(groups["nearby"],{"responses":4,"successful_responses":1,"responses_429":1,"exceptions":2,
            "success_latency_p95_upper_ms":1000,"success_latency_overflow_count":0})
        self.assertNotIn("arbitrary-untrusted-label",groups)
        counters.record(200,70000,False,"nearby")
        group=counters.snapshot()["map_read_group_metrics"]["nearby"]
        self.assertIsNone(group["success_latency_p95_upper_ms"])
        self.assertEqual(group["success_latency_overflow_count"],1)

    def test_private_worker_process_snapshot_is_numeric_and_not_host_certification(self):
        data=self.summary()
        snapshot=data["worker_process_health"]
        self.assertEqual(set(snapshot),{"worker_user_cpu_seconds","worker_system_cpu_seconds","worker_peak_rss_bytes",
            "worker_current_rss_bytes","worker_python_threads","worker_open_fd_count","data_volume_total_bytes","data_volume_available_bytes"})
        self.assertTrue(all(v is None or isinstance(v,(int,float)) and v>=0 for v in snapshot.values()))
        self.assertGreater(snapshot["worker_python_threads"],0)
        self.assertNotIn(str(db.DB_PATH),str(snapshot))
        self.assertIn("Not CloudWatch",data["worker_process_health_note"])
        self.assertIn("host_monitoring",data)
        self.assertEqual(self.client.get(SUMMARY).status_code,401)

    def test_histogram_overflow_and_unhandled_error_are_not_fake_successes(self):
        counters = ApiMetrics()
        counters.record(200, 2, False)
        counters.record(500, 400, True)
        counters.record(None, 30, True)
        counters.record(200, 100000, False)
        data = counters.snapshot()
        self.assertEqual(data["api_responses_observed"], 3)
        self.assertEqual(data["application_exceptions_observed"], 2)
        self.assertEqual(data["response_latency_bucket_upper_ms"], {"p50": 500, "p95": None, "p99": None})
        self.assertEqual(data["latency_overflow_count"], 1)
        self.assertEqual(sum(data["http_status_classes"].values()), 3)


if __name__ == "__main__":
    unittest.main()

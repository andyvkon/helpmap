"""Mocked fixed-origin transport, no credential output or real network."""
import base64
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock
spec=importlib.util.spec_from_file_location("staging_live_smoke",Path(__file__).with_name("staging_live_smoke.py"))
smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)

class BasicProbeTests(unittest.TestCase):
    def test_unauthorized_and_redirect_are_status_only(self):
        for status in (401,302,200):
            conn=Mock();conn.getresponse.return_value.status=status
            factory=Mock(return_value=conn)
            result=smoke.basic_auth_preflight("qa-fixture","fake-password",factory)
            self.assertEqual(result,{"status":status,"state":"response"})
            factory.assert_called_once_with("staging.myhelpmap.com",443,timeout=10)
            method,path=conn.request.call_args.args
            self.assertEqual((method,path),("GET","/web/helpmap/index.html"))
            self.assertEqual(conn.request.call_args.kwargs["headers"]["Authorization"],"Basic "+base64.b64encode(b"qa-fixture:fake-password").decode())
            conn.getresponse.assert_called_once_with()
            conn.getresponse.return_value.read.assert_not_called()
            conn.close.assert_called_once_with()
    def test_transport_error_has_no_detail(self):
        conn=Mock();conn.request.side_effect=OSError("pretend-sensitive")
        r=smoke.basic_auth_preflight("u","p",Mock(return_value=conn))
        self.assertEqual(r,{"status":None,"state":"transport_error","exception_type":"OSError"})
        conn.close.assert_called_once_with()
    def test_invalid_username_or_absent_credentials_no_network(self):
        f=Mock()
        for user,pw in (("", "p"),("u",""),("u:x","p")):
            self.assertEqual(smoke.basic_auth_preflight(user,pw,f)["state"],"invalid_credentials_configuration")
        f.assert_not_called()

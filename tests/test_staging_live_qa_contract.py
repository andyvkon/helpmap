import contextlib,io,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import staging_live_smoke as m
class Response:
    status=200
    def read(self,n):return json.dumps({"version":"a"*40}).encode()
class Connection:
    def __init__(self,host,port,timeout):assert host=="staging.myhelpmap.com" and port==443 and timeout==10
    def request(self,method,path,headers):
        assert method=="GET" and path in ("/web/helpmap/index.html","/web/helpmap/release-version.json")
        assert headers.get("Authorization","").startswith("Basic ")
    def getresponse(self):return Response()
    def close(self):pass
class Request:
    def __init__(self,url,method="GET",nav=False):self.url=url;self.method=method;self.nav=nav
    def is_navigation_request(self):return self.nav
class Route:
    def __init__(self,*args):self.request=Request(*args);self.action=None
    def abort(self):self.action="abort"
    def continue_(self):self.action="continue"
class LiveContract(unittest.TestCase):
    def test_marker_fixed_origin_validates_revision(self):
        self.assertEqual(m.release_probe("fixture","synthetic",Connection),"a"*40)
        with patch.object(Response,"read",return_value=b'{"version":"QA_SECRET"}'):
            self.assertIsNone(m.release_probe("fixture","synthetic",Connection))
        with patch.object(Response,"status",401):
            self.assertIsNone(m.release_probe("fixture","synthetic",Connection))
    def test_missing_credentials_no_network(self):
        with patch.dict(os.environ,{},clear=True),patch.object(sys,"argv",["fixture"]),patch.object(m,"basic_auth_preflight") as probe,contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(),2);probe.assert_not_called()
            self.assertIn("not configured",out.getvalue())
    def test_401_no_retry_or_browser(self):
        with patch.dict(os.environ,{"STAGING_QA_USERNAME":"fixture","STAGING_QA_PASSWORD":"QA_SECRET_PASSWORD"},clear=True),patch.object(sys,"argv",["fixture"]),patch.object(m,"basic_auth_preflight",return_value={"status":401,"state":"response"}) as probe,patch.object(m,"release_probe") as marker,contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(),3);probe.assert_called_once();marker.assert_not_called()
            self.assertIn("browser not started",out.getvalue());self.assertNotIn("QA_SECRET_PASSWORD",out.getvalue())
    def test_revision_mismatch_no_browser(self):
        with patch.dict(os.environ,{"STAGING_QA_USERNAME":"fixture","STAGING_QA_PASSWORD":"QA_SECRET_PASSWORD"},clear=True),patch.object(sys,"argv",["fixture","--expected-revision","b"*40]),patch.object(m,"basic_auth_preflight",return_value={"status":200,"state":"response"}),patch.object(m,"release_probe",return_value="a"*40),contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m.main(),4)
            self.assertNotIn("QA_SECRET_PASSWORD",out.getvalue())
    def test_routes_fixed_origin_document_and_no_mutation(self):
        for u,method,nav,expected in [
         ("https://staging.myhelpmap.com/", "GET",True,"continue"),
         ("https://myhelpmap.com/", "GET",False,"abort"),
         ("https://www.myhelpmap.com/", "GET",True,"abort"),
         ("https://staging.myhelpmap.com.evil.invalid/", "GET",True,"abort"),
         ("https://staging.myhelpmap.com/api/v2/reviews", "POST",False,"abort"),
         ("https://staging.myhelpmap.com/api/v2/resources/staging-directions", "POST",False,"continue"),
         ("https://external.invalid/api", "POST",False,"abort"),
         ("https://unpkg.com/leaflet.js", "GET",False,"continue")]:
            r=Route(u,method,nav);m.route_read_only(r);self.assertEqual(r.action,expected)
    def test_origin_strict(self):
        for bad in ("http://staging.myhelpmap.com/","https://staging.myhelpmap.com:444/","https://user@staging.myhelpmap.com/","https://staging.myhelpmap.com.evil.invalid/"):
            self.assertFalse(m.same_origin(bad))

    def test_auth_output_only_boolean_after_verified_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"output"
            with patch.dict(os.environ,{"STAGING_QA_USERNAME":"fixture","STAGING_QA_PASSWORD":"QA_SECRET_PASSWORD","GITHUB_OUTPUT":str(output)},clear=True),patch.object(sys,"argv",["fixture","--expected-revision","a"*40,"--performance-only"]),patch.object(m,"basic_auth_preflight",return_value={"status":200,"state":"response"}),patch.object(m,"release_probe",return_value="a"*40),patch("staging_live_performance.measure",return_value={"score":{"score_out_of_20":None}}),contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(m.main(),6)
                self.assertEqual(output.read_text(),"authenticated=true\n")
                self.assertNotIn("QA_SECRET_PASSWORD",out.getvalue())
if __name__=="__main__":unittest.main()

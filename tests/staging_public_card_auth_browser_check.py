"""Offline actual browser + loopback Basic challenge fixture; synthetic only.
A single exact-origin literal is substituted for the loopback fixture origin.
The real deployed origin, production default and invalid origins are tested by
separate exact-source VM unit. No live HTTP, owner credentials, or DB data.
"""
import argparse,base64,json,mimetypes,threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
ROOT=Path(__file__).resolve().parents[1]/"web/helpmap"
ORIGIN_LITERAL='location.origin==="https://staging.myhelpmap.com"'
USER="synthetic-staging-fixture";PASSWORD="synthetic-only-password"
FAKE_BASIC="Basic "+base64.b64encode((USER+":"+PASSWORD).encode()).decode()
DOC="/web/helpmap/resource.html?id=7";API="/api/v2/resources/public-detail/7"
STATIC={"resource.html","resource-page.js","i18n.js","resource-link.js","cost-guidance.js","housing-programs.js","opening-hours.js","favorites.js","visit-metrics.js","resource.css","opening-hours.css","detail-blocks.css","favorites.css","public-nav.css"}
PUBLIC={"id":7,"title":"Synthetic public office","category":"jobs","status":"published","address":"123 Fixture Rd","city":"Fixture","state":"IL","zip":"60000","source_name":"Synthetic public directory","source_url":"https://example.invalid","source_record_id":"fixture-7"}
@contextmanager
def server(kind,remote=None):
    observations={"document":[],"api":[],"cross":[]}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,status,body=b"",mime="text/plain",extra=()):
            self.send_response(status);self.send_header("Content-Type",mime);self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)))
            for k,v in extra:self.send_header(k,v)
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            u=urlsplit(self.path);auth=self.headers.get("Authorization")==FAKE_BASIC
            if kind=="cross":
                observations["cross"].append({"has_auth":bool(self.headers.get("Authorization")),"has_cookie":bool(self.headers.get("Cookie")),"has_referrer":bool(self.headers.get("Referer"))});return self.reply(200,b"{}","application/json")
            if self.path==DOC:observations["document"].append(auth)
            if u.path==API:
                observations["api"].append({"auth":auth,"has_authorization":bool(self.headers.get("Authorization")),"has_referrer":bool(self.headers.get("Referer"))})
            if not auth:return self.reply(401,b"Unauthorized",extra=[("WWW-Authenticate",'Basic realm="Synthetic HelpMap fixture"')])
            if u.path==API:
                if kind=="redirect":return self.reply(302,extra=[("Location",remote+"/cross")])
                return self.reply(200,json.dumps(PUBLIC).encode(),"application/json")
            if not u.path.startswith("/web/helpmap/"):return self.reply(404)
            file=u.path.removeprefix("/web/helpmap/")
            if file not in STATIC:return self.reply(404)
            data=(ROOT/file).read_bytes()
            if file=="resource-page.js" and kind in ("stage","redirect"):
                # Synthetic loopback origin only; every other production source
                # byte preserved. No DNS mapping, cert bypass, or real secret.
                text=data.decode();assert text.count(ORIGIN_LITERAL)==1
                data=text.replace(ORIGIN_LITERAL,'location.origin==='+json.dumps(self.server.origin),1).encode()
            return self.reply(200,data,mimetypes.guess_type(file)[0] or "application/octet-stream")
    http=ThreadingHTTPServer(("127.0.0.1",0),Handler);http.daemon_threads=True
    http.origin=f"http://127.0.0.1:{http.server_address[1]}"
    thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
    try:yield http.origin,observations
    finally:http.shutdown();http.server_close();thread.join(timeout=3)

def check(browser,kind,remote=None,remote_observations=None):
    with server(kind,remote) as (origin,observed):
        ctx=browser.new_context(service_workers="block",http_credentials={"username":USER,"password":PASSWORD,"origin":origin})
        try:
            page=ctx.new_page()
            # Only the two disposable loopback origins may be used. Never visit
            # external source/map links, production or the real Staging domain.
            allowed=(origin+"/",)+( (remote+"/",) if remote else ())
            ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(allowed) else route.abort())
            response=page.goto(origin+DOC,wait_until="domcontentloaded",timeout=20000)
            assert response and response.status==200 and observed["document"] and observed["document"][-1] is True
            if kind=="stage":
                expect(page.locator("#resourcePageTitle")).to_have_text(PUBLIC["title"])
                expect(page.locator("#resourcePage")).to_be_visible()
                expect(page.locator("#resourceCopy")).to_be_visible()
                assert observed["api"] and observed["api"][-1]["auth"] is True
            else:
                expect(page.locator("#resourcePageStatus")).to_have_text("This public listing is unavailable or cannot be shared. Return to the map to find other help.")
                expect(page.locator("#resourcePage")).to_be_hidden()
                assert observed["api"]
                if kind=="nonstage":assert not any(x["has_authorization"] for x in observed["api"])
                else:assert observed["api"][-1]["auth"] is True
            assert all(not x["has_referrer"] for x in observed["api"])
            if remote_observations is not None:
                # Existing strict connect-src self may block the redirect before
                # any cross request; if it does make one it must carry no auth,
                # cookie or referrer. Only booleans are retained, never headers.
                assert all(not any(x.values()) for x in remote_observations["cross"])
        finally:ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--engine",choices=("chromium","webkit"),default="chromium");args=p.parse_args()
    with sync_playwright() as pw:
        browser=getattr(pw,args.engine).launch()
        try:
            check(browser,"stage");check(browser,"nonstage")
            with server("cross") as (remote,observed):check(browser,"redirect",remote,observed)
        finally:browser.close()
    print("PASS local Basic browser fixture: exact same-origin auth GET, nonstage omit, no cross-origin credential/referrer leakage.")
if __name__=="__main__":main()

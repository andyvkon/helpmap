"""Offline Chromium SRI smoke test using exact independently retrieved CDN bytes."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app
from test_map_asset_integrity import EXPECTED

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--leaflet-cache",required=True,type=Path)
    p.add_argument("--executable")
    p.add_argument("--screenshots",type=Path)
    opts=p.parse_args()
    if opts.screenshots: opts.screenshots.mkdir(parents=True,exist_ok=True)
    for key,digest in EXPECTED.items():
        assert hashlib.sha256((opts.leaflet_cache/key.rsplit("/",1)[-1]).read_bytes()).hexdigest()==digest
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(tmp)/"sri.db")
        try:
            browser=pw.chromium.launch(**({"executable_path":opts.executable} if opts.executable else {}))
            for profile,tamper in (("desktop",False),("iphone14",False),("tampered-leaflet",True)):
                device={k:v for k,v in pw.devices["iPhone 14"].items() if k!="default_browser_type"} if profile=="iphone14" else {"viewport":{"width":1440,"height":900}}
                ctx=browser.new_context(**device,service_workers="block")
                page=ctx.new_page();errors=[];cdn=[]
                page.on("pageerror",lambda err:errors.append(str(err)))
                page.on("console",lambda msg:errors.append(msg.text) if msg.type=="error" else None)
                def route(req):
                    u=urlsplit(req.request.url)
                    if u.netloc==urlsplit(base).netloc:req.continue_()
                    elif u.netloc=="unpkg.com":
                        name=u.path.rsplit("/",1)[-1]; f=opts.leaflet_cache/name
                        if not f.is_file():req.abort();return
                        body=f.read_bytes()
                        if tamper and name=="leaflet.js":body+=b"\n/* synthetic tamper fixture */\n"
                        cdn.append(name)
                        req.fulfill(body=body,content_type="text/css" if name.endswith(".css") else "application/javascript",
                                    headers={"Access-Control-Allow-Origin":"*"})
                    else:req.abort()
                page.route("**/*",route)
                page.goto(base)
                if tamper:
                    page.wait_for_function("typeof L === 'undefined'")
                    assert "leaflet.js" in cdn
                    assert any("integrity" in e.lower() or "digest" in e.lower() for e in errors),errors
                    print("PASS Chromium tampered Leaflet asset blocked by SRI; map library not executed")
                else:
                    page.wait_for_function("typeof L !== 'undefined' && typeof L.markerClusterGroup === 'function' && typeof map !== 'undefined' && map.getZoom() > 0")
                    assert set(cdn)=={k.rsplit("/",1)[-1] for k in EXPECTED},cdn
                    assert not any("integrity" in e.lower() or "digest" in e.lower() for e in errors),errors
                    assert page.evaluate("getComputedStyle(document.querySelector('.leaflet-container')).overflow")=="hidden"
                    assert page.locator(".leaflet-control-zoom").count()==1
                    # Attribution remains present at the documented destinations.
                    attribution=page.locator(".leaflet-control-attribution")
                    expect(attribution).to_be_visible()
                    for label,url in (("Stadia Maps","https://stadiamaps.com/attribution/"),
                                      ("OpenMapTiles","https://openmaptiles.org/"),
                                      ("OpenStreetMap","https://www.openstreetmap.org/copyright")):
                        credit=attribution.get_by_role("link",name=label,exact=True)
                        expect(credit).to_be_visible()
                        expect(credit).to_have_attribute("href",url)
                    if opts.screenshots:page.screenshot(path=opts.screenshots/f"{profile}-map-sri-fixture.png")
                    print(f"PASS Chromium {profile}: exact four assets, SRI accepted, Leaflet and marker clustering loaded, map controls visible")
                ctx.close()
            browser.close()
        finally:
            server.should_exit=True;thread.join(5)
if __name__=="__main__":
    main()

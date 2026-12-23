"""Isolated Chromium visual-viewport magnification fixture; not physical iOS."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
def main():
    with sync_playwright() as p:
        browser=p.chromium.launch()
        ctx=browser.new_context(viewport={"width":390,"height":844},device_scale_factor=2,is_mobile=True,has_touch=True)
        page=ctx.new_page()
        page.set_content("""<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
        <style>body{margin:0;overflow:hidden;min-height:100vh}.sidebar{position:fixed;bottom:22px;left:10px;right:10px;height:70dvh;background:#151f30;color:white;overflow:auto}.sidebar-toggle{width:44px;height:44px}</style>
        <section class="sidebar" data-drawer-position="half" id="drawer"><button class="sidebar-toggle">Menu</button><p>Search controls</p></section>""")
        page.add_style_tag(path=str(ROOT/"web/helpmap/map-viewport-recovery.css"))
        page.add_script_tag(path=str(ROOT/"web/helpmap/map-viewport-recovery.js"))
        page.evaluate("""() => {window.recovered=0;HelpMapViewportRecovery.install({drawer:document.getElementById('drawer'),recover:()=>{window.recovered++},compact:()=>true});}""")
        recovery=page.locator(".hm-vv-recovery")
        expect(recovery).to_be_hidden()
        cdp=ctx.new_cdp_session(page)
        cdp.send("Emulation.setPageScaleFactor",{"pageScaleFactor":2})
        page.wait_for_function("visualViewport.scale>1.5")
        expect(recovery).to_be_visible()
        assert page.evaluate("""() => {const r=document.querySelector('.hm-vv-recovery').getBoundingClientRect(),v=visualViewport;return r.left>=v.offsetLeft-1&&r.right<=v.offsetLeft+v.width+1&&r.top>=v.offsetTop-1&&r.bottom<=v.offsetTop+v.height+1;}""")
        # Use DOM click so fixture is independent of Chromium CDP coordinate conversion after zoom.
        page.locator(".hm-vv-recovery-button").evaluate("(el)=>el.click()")
        assert page.evaluate("window.recovered===1")
        expect(page.locator("#drawer")).to_have_class("sidebar hm-vv-docked hm-vv-narrow")
        assert page.evaluate("""() => {const r=document.getElementById('drawer').getBoundingClientRect(),v=visualViewport;return r.left>=v.offsetLeft-1&&r.right<=v.offsetLeft+v.width+1&&r.top>=v.offsetTop-1&&r.bottom<=v.offsetTop+v.height+1;}""")
        assert page.evaluate("visualViewport.scale>1.5"), "accessibility pinch magnification remains enabled"
        cdp.send("Emulation.setPageScaleFactor",{"pageScaleFactor":1})
        expect(recovery).to_be_hidden()
        expect(page.locator("#drawer")).to_have_class("sidebar")
        ctx.close();browser.close()
    print("PASS isolated Chromium visualViewport scale, recovery action, docked drawer, undock, no forced page zoom reset")
if __name__=="__main__":main()

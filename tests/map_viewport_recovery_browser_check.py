"""Isolated Chromium visual-viewport magnification fixture; not physical iOS."""
from pathlib import Path
import os
import re
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
def keyboard_fixture(browser):
    # Deterministic visualViewport shrink, not the physical iOS keyboard.
    ctx=browser.new_context(viewport={"width":390,"height":844},device_scale_factor=2,is_mobile=True,has_touch=True)
    page=ctx.new_page()
    css=re.search(r"<style>(.*?)</style>",(ROOT/"web/helpmap/index.html").read_text(),re.S).group(1)
    page.set_content("""<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">
    <main class="map-page"><div id="mapSurface" style="position:absolute;inset:0">Map</div>
    <section class="sidebar" id="drawer" data-drawer-position="half">
      <button class="drawer-grip" type="button">Grip</button>
      <div class="title-row"><h1>Community Aid Map</h1><button class="sidebar-toggle">Menu</button></div>
      <div id="sidebarContent" class="sidebar-content"><form id="resourceSearch">
        <div id="statePicker"><label for="stateInput">State</label><input id="stateInput">
        <button type="button" id="stateDrop">Choose</button><button type="button" role="option" id="stateOption">Illinois</button></div>
        <div id="cityPicker"><label for="searchCity">City</label><input id="searchCity">
        <button type="button" role="option" id="cityOption">Palatine</button></div>
        <button type="button" id="category">Food</button><p style="height:500px">Other filters</p>
      </form></div>
      <div class="hm-search-action" id="drawerSearchActions"><div class="search-button-row">
        <button id="findResources" type="submit" form="resourceSearch">Find Resources</button><button id="resetFilters" type="button">Clear filters</button>
      </div></div><footer class="hm-footer">Footer</footer>
    </section></main>""")
    page.add_style_tag(content=css)
    page.add_style_tag(path=str(ROOT/"web/helpmap/map-keyboard-dock.css"))
    page.evaluate("""()=>{
      Object.defineProperty(window,'visualViewport',{configurable:true,value:Object.assign(new EventTarget(),{height:844,width:390,offsetTop:0,offsetLeft:0,scale:1})});
      window.qaResize=(h,y=0,scale=1)=>{Object.assign(visualViewport,{height:h,offsetTop:y,scale});visualViewport.dispatchEvent(new Event('resize'));};
      window.qaClicks={state:0,city:0,find:0,clear:0,category:0,map:0};
      window.qaRow=document.getElementById('drawerSearchActions');
      for(const [id,input,key,value] of [['stateOption','stateInput','state','Illinois'],['cityOption','searchCity','city','Palatine']]){
        const option=document.getElementById(id);option.addEventListener('pointerdown',e=>e.preventDefault());
        option.addEventListener('click',()=>{document.getElementById(input).value=value;qaClicks[key]++;});
      }
      document.getElementById('resourceSearch').addEventListener('submit',e=>{e.preventDefault();qaClicks.find++;});
      for(const [id,key] of [['resetFilters','clear'],['category','category'],['mapSurface','map']])document.getElementById(id).addEventListener('click',()=>qaClicks[key]++);
      // Model the platform beginning viewport expansion on focus loss BEFORE
      // the compatibility click: the target must not jump during dispatch.
      document.addEventListener('focusout',e=>{if(e.target.matches('input'))qaResize(844);});
    }""")
    page.add_script_tag(path=str(ROOT/"web/helpmap/map-keyboard-dock.js"))
    page.evaluate("""()=>HelpMapKeyboardDock.install({drawer:document.getElementById('drawer'),content:document.getElementById('sidebarContent'),compact:()=>true})""")
    drawer=page.locator("#drawer");actions=page.locator("#drawerSearchActions");state=page.locator("#stateInput")
    def dock(input):
        input.tap();page.evaluate("qaResize(490,30)")
        expect(drawer).to_have_class("sidebar hm-keyboard-docked")
        assert page.evaluate("""()=>{const a=qaRow.getBoundingClientRect(),h=document.querySelector('.title-row').getBoundingClientRect(),b=document.getElementById('findResources').getBoundingClientRect(),v=visualViewport;
        return qaRow===document.getElementById('drawerSearchActions')&&document.querySelectorAll('#findResources,#resetFilters').length===2&&a.top>=h.bottom-1&&a.bottom<=v.offsetTop+v.height&&a.top>=v.offsetTop&&document.elementFromPoint(b.x+b.width/2,b.y+b.height/2).closest('#findResources');}""")
    def undocked():
        expect(drawer).to_have_class("sidebar")
        assert page.evaluate("qaRow.getBoundingClientRect().top>=document.getElementById('sidebarContent').getBoundingClientRect().bottom-1")
    undocked()
    # Address bar changes or magnification must not trigger keyboard docking.
    state.tap();page.evaluate("qaResize(775)")
    expect(drawer).to_have_class("sidebar")
    page.evaluate("qaResize(420,0,2)")
    expect(drawer).to_have_class("sidebar")
    page.evaluate("qaResize(844)")
    dock(state);state.fill("Ill");page.keyboard.press("ArrowDown");expect(state).to_be_focused()
    if os.environ.get("RUNNER_TEMP"):
        # Existing hosted artifact wildcard *-drawer-*-fixture.png; fixture only.
        evidence = Path(os.environ["RUNNER_TEMP"]) / "helpmap-mobile-fixtures"
        evidence.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=evidence/"chromium-emulated-keyboard-drawer-dock-fixture.png", scale="css")
    page.locator("#stateOption").tap();expect(state).to_have_value("Illinois");expect(state).not_to_be_focused();undocked()
    assert page.evaluate("qaClicks.state===1")
    city=page.locator("#searchCity")
    dock(city);city.fill("Pala");page.locator("#cityOption").tap();expect(city).to_have_value("Palatine");expect(city).not_to_be_focused();undocked()
    assert page.evaluate("qaClicks.city===1")
    dock(state);page.locator("#findResources").tap();undocked();assert page.evaluate("qaClicks.find===1")
    dock(state);page.locator("#resetFilters").tap();undocked();assert page.evaluate("qaClicks.clear===1")
    dock(state);page.locator("#category").tap();undocked();assert page.evaluate("qaClicks.category===1")
    dock(state);page.touchscreen.tap(5,20);expect(state).not_to_be_focused();undocked();assert page.evaluate("qaClicks.map===1")
    ctx.close()
    print("PASS emulated keyboard viewport: one same row above form, genuine state/city clicks and blur, Find/Clear/category/map clicks preserved, normal layout restored and zoom independent")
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
        ctx.close();keyboard_fixture(browser);browser.close()
    print("PASS isolated Chromium visualViewport scale, recovery action, docked drawer, undock, no forced page zoom reset")
if __name__=="__main__":main()

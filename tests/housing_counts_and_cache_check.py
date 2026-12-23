"""Isolated Chromium regression for independent housing filters and public shell revalidation.
No live API, Staging or Production requests.
"""
import argparse, json, re, tempfile, threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/'web/helpmap'
src=(WEB/'index.html').read_text()
def between(start,end):
    return src[src.index(start):src.index(end,src.index(start))]
keys=between('    const CATEGORY_KEYS =','    const NATIONAL_HELP')
order=between('    const categoryOrder =','    const categoryGrid =')
badges=between('    function drawCategoryBadges()','    function drawCoverage()')
filters=between('    function renderFilterCount()','    multiCategoryButton.addEventListener')
def build_fixture():
    grid=between('    <div class="categories"','    <section id="categoryContext"')
    ctx='''<section id="categoryContext"><div id="categoryContextName"></div><div id="housingSubcategories"><p id="housingCategoryNote"></p></div><div id="medicalSubcategories"></div><details id="categoryStatesDetails"></details><p id="lifeScenarioStatus"></p><p id="lifeScenarioNote"></p></section><p id="categoryScopeLabel"></p>'''
    return grid+ctx
def counts(page):
    page.set_content(build_fixture())
    page.add_script_tag(content=keys+order+'''
const $=id=>document.getElementById(id);
const t=key=>key; const i18n={number:n=>String(n)};
const categoryGrid=document.querySelector(".categories");
let selectedCategories=[], localCountsActive=false,localCounts=null,activeLifeScenario=null,searchMode="overview"; const LIFE_SCENARIOS={};
let coverageSnapshot={mapped_resources:10263,mapped_breakdown:{category:[{label:"affordable-housing",count:10202},{label:"emergency-shelter",count:28},{label:"rental-assistance",count:33}]}};
let requests=[]; function closeDetail(){} function searchOptionsChanged(){} function loadCategoryCoverage(){requests.push([...selectedCategories]);}
for(const c of categoryOrder){if(!categoryGrid.querySelector('[data-type="'+c+'"]')){const b=document.createElement("button");b.className="category-btn";b.dataset.type=c;categoryGrid.append(b);}}
'''+badges+filters+'\ndrawCategoryBadges();')
    def cls(c):return page.locator(f'[data-type="{c}"] .hm-category-count')
    expect(cls('emergency-shelter')).to_have_text('28')
    expect(cls('affordable-housing')).to_have_text('10202')
    expect(cls('rental-assistance')).to_have_text('33')
    assert page.locator('#categoryScopeLabel').evaluate("e=>e.classList.contains('visually-hidden')")
    assert page.locator('[data-type="shelter"],[data-housing="shelter"]').count()==0
    # Legacy/mixed unknown entries must not contribute to any of the three cards.
    page.evaluate('coverageSnapshot.mapped_breakdown.category.push({label:"shelter",count:99},{label:"housing",count:7}); drawCategoryBadges()')
    expect(cls('emergency-shelter')).to_have_text('28')
    expect(cls('affordable-housing')).to_have_text('10202')
    expect(cls('rental-assistance')).to_have_text('33')
    page.evaluate('searchMode="state";localCountsActive=true;localCounts={total:6,categories:{"shelter":6,"emergency-shelter":1,"affordable-housing":2,"rental-assistance":3}};drawCategoryBadges()')
    for k,v in [('emergency-shelter','1'),('affordable-housing','2'),('rental-assistance','3')]:expect(cls(k)).to_have_text(v)
    assert page.locator('#categoryScopeLabel').evaluate("e=>e.classList.contains('visually-hidden')")
    for k,note in [('emergency-shelter','homelessShelterNote'),('affordable-housing','subsidizedHousingNote'),('rental-assistance','rentalAssistanceNote')]:
        page.evaluate('(k)=>setCategories([k])',k)
        expect(page.locator(f'[data-type="{k}"]')).to_have_attribute('aria-pressed','true')
        expect(page.locator('#housingCategoryNote')).to_have_text(note)
        assert page.evaluate('selectedCategories')==[k]
    page.evaluate('setCategories(["shelter","affordable-housing","rental-assistance"])')
    assert page.evaluate('selectedCategories')==['affordable-housing','rental-assistance']
    print('PASS: 3 independent national and local counters, legacy exclusion, selected filter and context, multiselect')
def cache(browser):
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp);(p/'icons').mkdir()
        for name in ['offline.html','manifest.webmanifest','icons/helpmap-192.png','icons/helpmap-512.png']:(p/name).write_text('fixture')
        (p/'index.html').write_text("<meta charset=utf-8><script src='./pwa-register.js'></script><script src='./fresh.js?v=20261223-r01b'></script><p id='status'>Fixture</p>")
        (p/'pwa-register.js').write_bytes((WEB/'pwa-register.js').read_bytes())
        (p/'service-worker.js').write_bytes((WEB/'service-worker.js').read_bytes())
        (p/'fresh.js').write_text('window.assetVersion=1')
        class Handler(SimpleHTTPRequestHandler):
            def end_headers(self):
                if self.path.startswith('/fresh.js'):self.send_header('Cache-Control','public, max-age=86400')
                super().end_headers()
            def log_message(self,*a):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=temp))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        ctxt=browser.new_context();page=ctxt.new_page()
        base=f'http://127.0.0.1:{server.server_port}/index.html'
        try:
            page.goto(base);page.wait_for_function('Boolean(navigator.serviceWorker.controller)')
            assert page.evaluate('assetVersion')==1
            page.evaluate("""async ()=>{localStorage.setItem('favorites-test','keep'); await caches.open('unrelated-cache'); await caches.open('helpmap-public-offline-v1');}""")
            (p/'fresh.js').write_text('window.assetVersion=2')
            page.reload();page.wait_for_function('assetVersion===2')
            assert page.evaluate("localStorage.getItem('favorites-test')")=='keep'
            assert page.evaluate("(async()=>{const keys=await caches.keys();return keys.includes('unrelated-cache')})()")
            # A worker-version change purges only earlier HelpMap offline caches.
            (p/'service-worker.js').write_text((WEB/'service-worker.js').read_text().replace('CACHE_PREFIX + "v2"','CACHE_PREFIX + "v3"'))
            page.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())")
            page.wait_for_function("(async()=>{const keys=await caches.keys();return keys.includes('helpmap-public-offline-v3')&&!keys.includes('helpmap-public-offline-v2')&&!keys.includes('helpmap-public-offline-v1')})()")
            assert page.evaluate("localStorage.getItem('favorites-test')")=='keep'
            assert page.evaluate("caches.keys().then(keys=>keys.includes('unrelated-cache'))")
            assert page.evaluate("""async()=>{const c=await caches.open('helpmap-public-offline-v3');return (await c.keys()).every(r=>!r.url.includes('fresh.js'))}""")
            print('PASS: future UI JS bypasses stale HTTP cache; new worker purges only old HelpMap caches, localStorage and unrelated cache preserved; no runtime JS in Cache Storage')
        finally:
            ctxt.close();server.shutdown();server.server_close();thread.join()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--executable');args=ap.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(**({'executable_path':args.executable} if args.executable else {}))
        try:
            context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            counts(context.new_page());context.close();cache(browser)
        finally:browser.close()
if __name__=='__main__':main()

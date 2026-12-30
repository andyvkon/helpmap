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
filters=between('    function renderMedicalEligibilityReferrals()','    multiCategoryButton.addEventListener')
def build_fixture():
    grid=between('    <div class="categories"','    <section id="categoryContext"')
    ctx='''<section id="categoryContext"><div id="categoryContextName"></div><div id="housingSubcategories"><p id="housingCategoryNote"></p></div><div id="medicalSubcategories"><section id="medicalIllinoisEmergencyReferral" hidden>Emergency medical fixture</section><a id="medicalMarketplaceIlApply" hidden>Illinois marketplace fixture</a><details id="medicalAccessModels"><summary>Access</summary><p id="medicalAccessScope"></p><button data-medical="free-clinics"></button><button data-medical="medical-financial-assistance"></button><button data-medical="health-insurance-enrollment"></button></details></div><p id="medicalCostCategoryNote" hidden></p><details id="categoryStatesDetails"></details><p id="lifeScenarioStatus"></p><p id="lifeScenarioNote"></p></section><p id="categoryScopeLabel"></p>'''
    # Keep exact real referral disclosures alongside the minimal count fixture.
    # These are used by renderFilterCount; missing markup must not silently pass.
    referrals=[]
    for ident in ("legalReferralLinks","employmentReferralLinks","financialReferralLinks"):
        matches=re.findall(r'<details id="'+ident+r'"(?:\s[^>]*)?>[\s\S]*?</details>',src)
        assert len(matches)==1,(ident,"missing or duplicate referral markup")
        referrals.append(matches[0])
    ctx=ctx.replace('<details id="categoryStatesDetails">',''.join(referrals)+'<details id="categoryStatesDetails">',1)
    return grid+ctx
def counts(page):
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.set_content(build_fixture())
    page.add_script_tag(content=keys+order+'''
const $=id=>document.getElementById(id);
const t=key=>key; const i18n={number:n=>String(n)};
const categoryGrid=document.querySelector(".categories");
let selectedCategories=[], selectedServiceCosts=[], nationalCostCounts=null, localCountsActive=false,localCounts=null,activeLifeScenario=null,searchMode="overview",selectedState=null,searchCenter=null; const LIFE_SCENARIOS={};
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
    # Preserve independent housing counters under explicit cost-filter scope.
    page.evaluate('selectedServiceCosts=["free"];nationalCostCounts={total:4,categories:{"emergency-shelter":1,"affordable-housing":2,"rental-assistance":1}};drawCategoryBadges()')
    for k,v in [('emergency-shelter','1'),('affordable-housing','2'),('rental-assistance','1')]:expect(cls(k)).to_have_text(v)
    page.evaluate('selectedServiceCosts=[];nationalCostCounts=null;drawCategoryBadges()')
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
    # Medical access models are hidden until nationwide mapped evidence;
    # local zero still stays visible when the nationwide cohort is positive.
    page.evaluate('localCountsActive=false;selectedCategories=[];drawCategoryBadges()')
    expect(page.locator('#medicalAccessModels')).to_be_hidden()
    page.evaluate('coverageSnapshot.mapped_breakdown.category.push({label:"medical",count:10},{label:"free-clinics",count:4},{label:"medical-financial-assistance",count:2});drawCategoryBadges();setCategories(activeMedicalAccess())')
    expect(cls('medical')).to_have_text('16')
    expect(page.locator('#medicalAccessModels')).to_be_visible()
    page.locator('#medicalAccessModels summary').click()
    expect(page.locator('[data-medical="free-clinics"]')).to_be_visible()
    expect(page.locator('[data-medical="medical-financial-assistance"]')).to_be_visible()
    expect(page.locator('[data-medical="health-insurance-enrollment"]')).to_be_hidden()
    assert page.evaluate('selectedCategories')==['medical','free-clinics','medical-financial-assistance']
    assert page.evaluate('activeMedicalAccess()')==['medical','free-clinics','medical-financial-assistance']
    page.evaluate('localCountsActive=true;localCounts={total:2,categories:{"medical":2,"free-clinics":0,"medical-financial-assistance":0}};drawCategoryBadges()')
    expect(cls('medical')).to_have_text('2')
    expect(page.locator('[data-medical="free-clinics"] .hm-category-count')).to_have_text('0')
    expect(page.locator('[data-medical="free-clinics"]')).to_be_visible()
    expect(page.locator('#medicalAccessScope')).to_have_text('categoryScopeLocal')
    page.evaluate('setCategories(["free-clinics"]);drawCategoryBadges()')
    expect(page.locator('[data-type="medical"]')).to_have_attribute('aria-pressed','true')
    expect(page.locator('[data-medical="free-clinics"]')).to_have_attribute('aria-pressed','true')
    assert page.evaluate('selectedCategories')==['free-clinics']
    page.evaluate('searchMode="state";selectedState="IL";drawCategoryBadges()')
    expect(page.locator('#medicalIllinoisEmergencyReferral')).to_be_visible()
    expect(page.locator('#medicalMarketplaceIlApply')).to_be_visible()
    page.evaluate('selectedState="IN";drawCategoryBadges()')
    expect(page.locator('#medicalIllinoisEmergencyReferral')).to_be_hidden()
    expect(page.locator('#medicalMarketplaceIlApply')).to_be_hidden()
    # Keep the new disclosures independent of one another and housing/medical counts.
    ids=("legalReferralLinks","employmentReferralLinks","financialReferralLinks")
    page.evaluate('setCategories(["legal","jobs","financial"])')
    assert page.evaluate('selectedCategories')==["legal","jobs","financial"]
    for ident in ids:
        disclosure=page.locator("#"+ident)
        expect(disclosure).to_have_count(1)
        expect(disclosure).to_be_visible()
        disclosure.locator("summary").click()
        expect(disclosure).to_have_js_property("open",True)
    page.evaluate('setCategories(["jobs"])')
    for ident in ("legalReferralLinks","financialReferralLinks"):
        expect(page.locator("#"+ident)).to_be_hidden()
        expect(page.locator("#"+ident)).to_have_js_property("open",False)
    expect(page.locator("#employmentReferralLinks")).to_be_visible()
    expect(page.locator("#employmentReferralLinks")).to_have_js_property("open",True)
    page.evaluate('setCategories([])')
    for ident in ids:
        expect(page.locator("#"+ident)).to_be_hidden()
        expect(page.locator("#"+ident)).to_have_js_property("open",False)
    assert page.evaluate('selectedCategories')==[]
    assert not errors, errors
    print('PASS: independent housing counts plus distinct medical models, gated nationwide/local scope, legacy and child selection, independent referral disclosures')
def cache(browser):
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp);(p/'icons').mkdir()
        for name in ['offline.html','manifest.webmanifest','icons/helpmap-192.png','icons/helpmap-512.png']:(p/name).write_text('fixture')
        (p/'index.html').write_text("<meta charset=utf-8><script src='./pwa-register.js'></script><script src='./fresh.js?v=20261223-r01b'></script><p id='status'>Fixture</p><input id='draft' aria-label='Draft form'>")
        (p/'pwa-register.js').write_bytes((WEB/'pwa-register.js').read_bytes())
        (p/'service-worker.js').write_bytes((WEB/'service-worker.js').read_bytes())
        (p/'fresh.js').write_text('window.assetVersion=1')
        versions=[c*40 for c in ('a','b','c')]
        def marker(v):
            (p/'release-version.json').write_text('{"version":"'+v+'"}')
        marker(versions[0])
        marker_gate=[None]
        marker_started=[None]
        http_events=[]
        class Handler(SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path=='/release-version.json' and marker_gate[0]:
                    marker_started[0].set()
                    marker_gate[0].wait(timeout=10)
                super().do_GET()
            def send_response(self,code,message=None):
                if self.path.startswith(('/fresh.js','/service-worker.js','/release-version.json')):
                    http_events.append((self.path,code,self.headers.get('If-Modified-Since'),self.headers.get('If-None-Match')))
                super().send_response(code,message)
            def end_headers(self):
                if self.path.startswith('/fresh.js'):self.send_header('Cache-Control','public, max-age=86400')
                super().end_headers()
            def log_message(self,*a):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=temp))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        ctxt=browser.new_context();page=ctxt.new_page()
        base=f'http://127.0.0.1:{server.server_port}/index.html'
        try:
            navigations=[]
            ui_responses=[]
            page.on("response",lambda r:ui_responses.append({"url":r.url,"status":r.status,"cache":r.headers.get("cache-control",""),"worker":r.from_service_worker}) if "/fresh.js?" in r.url else None)
            page.on("framenavigated",lambda frame:navigations.append(frame.url) if frame==page.main_frame else None)
            guard="helpmap:pwa:reloaded-release"
            def fresh_http_count():
                return sum(path.startswith('/fresh.js') and code==200 for path,code,_,_ in http_events)
            def assert_ui_no_store():
                assert ui_responses and ui_responses[-1]["worker"] and ui_responses[-1]["status"]==200 and "no-store" in ui_responses[-1]["cache"],(ui_responses,http_events)
            def diagnostic():
                return page.evaluate("""async()=>{
                    const r=await navigator.serviceWorker.getRegistration();
                    const describe=w=>w?{url:w.scriptURL,state:w.state}:null;
                    return {asset:window.assetVersion,controller:describe(navigator.serviceWorker.controller),
                        active:describe(r?.active),waiting:describe(r?.waiting),installing:describe(r?.installing),
                        caches:await caches.keys(),guard:sessionStorage.getItem('helpmap:pwa:reloaded-release'),
                        form:document.querySelector('#draft')?.value};
                }""")
            def fresh_asset(asset):
                try:page.wait_for_function("a=>window.assetVersion===a",arg=asset,timeout=10000)
                except Exception:
                    print("Fresh asset condition failed:",asset,diagnostic(),http_events,ui_responses,flush=True)
                    raise
            def ready(version, asset):
                fresh_asset(asset)
                try:page.wait_for_function("v=>navigator.serviceWorker.controller?.scriptURL.endsWith('?v='+v)",arg=version,timeout=20000)
                except Exception:
                    print("Controller condition failed:",version,diagnostic(),http_events,ui_responses,flush=True)
                    raise
            page.goto(base);ready(versions[0],1)
            page.wait_for_timeout(300)
            assert len(navigations)==1 and page.evaluate("k=>sessionStorage.getItem(k)",guard) is None
            preferences={"helpmap.language":"es","helpmap.favorites.jobcorps.v1":"[{\"name\":\"Fixture\",\"id\":1}]",
                         "helpmap-analytics-consent-v3":"no","unrelated-key":"keep"}
            page.evaluate("""async values=>{for(const [k,v] of Object.entries(values))localStorage.setItem(k,v);
                sessionStorage.setItem('unrelated-session','retain');await caches.open('unrelated-cache');
                await caches.open('helpmap-public-offline-v1');}""",preferences)
            # A second release gets fresh bytes despite a deliberately stale
            # HTTP cache and adopts its worker once on first ordinary refresh.
            (p/'fresh.js').write_text('window.assetVersion=2');marker(versions[1])
            page.reload(wait_until="commit")
            page.wait_for_function("v=>sessionStorage.getItem('helpmap:pwa:reloaded-release')===v",arg=versions[1])
            ready(versions[1],2);page.wait_for_timeout(500)
            assert len(navigations)==3,navigations
            assert_ui_no_store()
            before_same=fresh_http_count()
            page.reload(wait_until="commit");ready(versions[1],2);page.wait_for_timeout(400)
            assert len(navigations)==4,navigations # no loop on ordinary same-release refresh
            assert fresh_http_count()>before_same,(http_events,ui_responses)
            assert_ui_no_store()
            # A third startup release activates after real user input. It must
            # not reload a working form, even though the controller changed.
            before_c=fresh_http_count()
            marker_gate[0]=threading.Event();marker_started[0]=threading.Event()
            marker(versions[2]);(p/'fresh.js').write_text('window.assetVersion=3')
            page.reload(wait_until="domcontentloaded")
            assert marker_started[0].wait(timeout=5),("C marker request did not start",http_events)
            # Prove the previous B worker served new UI bytes independently of C
            # installation. The C marker remains held until genuine form input.
            fresh_asset(3)
            assert fresh_http_count()>before_c,(http_events,ui_responses)
            assert_ui_no_store()
            page.locator("#draft").click();page.keyboard.type("Keep this unfinished form")
            expect(page.locator("#draft")).to_have_value("Keep this unfinished form")
            with page.expect_response(lambda r:r.url.endswith('/release-version.json') and r.status==200,timeout=10000) as c_response:
                marker_gate[0].set()
            assert c_response.value.json()=={"version":versions[2]},http_events
            ready(versions[2],3);page.wait_for_timeout(400)
            expect(page.locator("#draft")).to_have_value("Keep this unfinished form")
            assert len(navigations)==5,navigations
            assert page.evaluate("k=>sessionStorage.getItem(k)",guard)==versions[1]
            marker_gate[0]=None
            # Losing a marker (e.g. rollback or offline response) never
            # downgrades an already activated versioned worker.
            (p/'release-version.json').unlink()
            page.reload(wait_until="commit");ready(versions[2],3);page.wait_for_timeout(400)
            assert len(navigations)==6,navigations
            assert page.evaluate("keys=>Object.fromEntries(keys.map(k=>[k,localStorage.getItem(k)]))",list(preferences))==preferences
            assert page.evaluate("sessionStorage.getItem('unrelated-session')")=="retain"
            expected_cache='helpmap-public-offline-'+versions[2]
            assert page.evaluate("async name=>{const keys=await caches.keys();return keys.includes('unrelated-cache') && keys.filter(k=>k.startsWith('helpmap-public-offline-')).join(',')===name}",expected_cache)
            assert page.evaluate("async name=>{const c=await caches.open(name);return (await c.keys()).every(r=>!r.url.includes('fresh.js'))}",expected_cache)
            print('PASS: two successive release versions adopted; startup controller reload exactly once; later active form untouched; old HelpMap caches only; local/session settings and unrelated cache retained.')
        finally:
            if marker_gate[0]:marker_gate[0].set()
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

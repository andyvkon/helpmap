"""Authorized, read-only live Staging QA for GitHub Actions.
Credentials remain in runner environment; no screenshot, trace, page dump, private
resource names, credential output, production access, or mutation requests.
"""
import argparse, base64, http.client, json, os, re, sys
from urllib.parse import urlsplit

BASE='https://staging.myhelpmap.com'
LIVE_BADGES_JS = """() => {
                          const slugs=['food','medical','legal','jobs','clothing','wic','emergency-shelter','affordable-housing','rental-assistance','mental-health','substance-use','dental','refugee','childcare','snap','utility','transportation','education','financial','tax-preparation','veterans','disability','domestic-violence','benefits'];
                          const subtypes=['free-clinics','medical-financial-assistance','health-insurance-enrollment'];
                          const canonical=new Set(['shelter',...slugs,...subtypes]);
                          const housing=new Set(['emergency-shelter','affordable-housing','rental-assistance']);
                          const legacy={food:['food'],medical:['medical','clinic','health'],legal:['legal'],jobs:['job','employment','workforce'],clothing:['cloth'],wic:['wic']};
                          const values=coverageSnapshot?.mapped_breakdown?.category;
                          if(!Array.isArray(values))return false;
                          const category=(slug)=>values.reduce((total,row)=>{
                            const raw=String(row.label).trim().toLowerCase();
                            return total+(raw===slug||(!housing.has(slug)&&!canonical.has(raw)&&(legacy[slug]||[]).some(a=>raw.includes(a)))?row.count:0);
                          },0);
                          const desired=(slug)=>slug==='all'?coverageSnapshot.mapped_resources:
                            slug==='medical'?category('medical')+subtypes.reduce((n,k)=>n+category(k),0):category(slug);
                          const badges=[...document.querySelectorAll('.category-btn[data-type]')];
                          const expected=new Set(['all',...slugs]);
                          const count=(b)=>Number(b.querySelector('.hm-category-count')?.textContent.replaceAll(',',''));
                          const models=subtypes.map(k=>document.querySelector('#medicalAccessModels [data-medical="'+k+'"]'));
                          return badges.length===25 && new Set(badges.map(b=>b.dataset.type)).size===25 &&
                            badges.every(b=>expected.has(b.dataset.type)&&count(b)===desired(b.dataset.type)) &&
                            models.every((b,i)=>b&&count(b)===category(subtypes[i])&&b.hidden===(category(subtypes[i])===0));
                        }"""

def basic_auth_preflight(user,password,connection_factory=None):
    # One fixed-origin HTTPS GET, no redirect follow, no page body, no header
    # content or exception strings printed. Distinguishes incorrect secrets
    # from browser HTTP-auth negotiation while retaining the browser gate.
    connection_factory=connection_factory or http.client.HTTPSConnection
    if not user or not password or ':' in user:
        return {"status":None,"state":"invalid_credentials_configuration"}
    conn=None
    try:
        authorization="Basic "+base64.b64encode((user+":"+password).encode("utf-8")).decode("ascii")
        conn=connection_factory("staging.myhelpmap.com",443,timeout=10)
        conn.request("GET","/web/helpmap/index.html",headers={"Authorization":authorization,
                     "Cache-Control":"no-cache","Connection":"close"})
        response=conn.getresponse()
        status=response.status
        return {"status":status,"state":"response"}
    except Exception as exc:
        return {"status":None,"state":"transport_error","exception_type":type(exc).__name__}
    finally:
        if conn is not None:
            try:conn.close()
            except OSError:pass

def release_probe(user,password,connection_factory=None):
    connection_factory=connection_factory or http.client.HTTPSConnection
    conn=None
    try:
        authorization="Basic "+base64.b64encode((user+":"+password).encode("utf-8")).decode("ascii")
        conn=connection_factory("staging.myhelpmap.com",443,timeout=10)
        conn.request("GET","/web/helpmap/release-version.json",headers={"Authorization":authorization,
                     "Cache-Control":"no-cache","Connection":"close"})
        res=conn.getresponse()
        if res.status!=200:return None
        raw=res.read(1025)
        if len(raw)>1024:return None
        value=json.loads(raw)
        revision=value.get("version") if isinstance(value,dict) else None
        return revision if isinstance(revision,str) and re.fullmatch("[a-f0-9]{40}",revision) else None
    except Exception:return None
    finally:
        if conn is not None:
            try:conn.close()
            except OSError:pass

def same_origin(url):
    try:
        u=urlsplit(url)
        return u.scheme=="https" and u.hostname=="staging.myhelpmap.com" and u.port in (None,443) and not u.username and not u.password
    except ValueError:return False

def route_read_only(route):
    request=route.request
    same=same_origin(request.url)
    # Normal CDN assets/tiles may load, but never send credentials off the
    # fixed Staging origin or follow a document navigation outside Staging.
    if request.is_navigation_request() and not same:return route.abort()
    host=urlsplit(request.url).hostname or ""
    if (host=="myhelpmap.com" or host.endswith(".myhelpmap.com")) and not same:return route.abort()
    if request.method in ("GET","HEAD","OPTIONS"):return route.continue_()
    if same and request.method=="POST" and urlsplit(request.url).path=="/api/v2/resources/staging-directions":
        return route.continue_() # existing non-mutating public-intake policy lookup
    return route.abort()

def check_known_ssa(page,expect):
    # Exact existing public SSA field-office identity from prior user report.
    # No protected/address inference, never log names or click external links.
    page.locator('#stateInput').fill('Indi')
    page.locator('#stateChoices').get_by_role('option',name='Indiana',exact=True).click()
    page.locator('#findResources').click()
    page.wait_for_function("searchMode==='state' && selectedState==='IN' && ['ready','empty'].includes(searchState)",timeout=30000)
    page.locator('[data-type="benefits"]').click()
    page.wait_for_function("selectedState==='IN' && selectedCategories.join(',')==='benefits' && ['ready','empty'].includes(searchState)",timeout=30000)
    page.locator('[data-service-cost="free"]').click()
    page.wait_for_function("selectedServiceCosts.includes('free') && ['ready','empty'].includes(searchState)",timeout=30000)
    # UI's rendered result buttons have no persisted resource identity; locate
    # only if exact source identity is present in current results.
    candidate=page.evaluate("""()=>results.find(r=>r.source==='Social Security Administration' &&
      r.sourceUrl==='https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html' &&
      String(r.source_record_id)==='D60')?.name || null""")
    if not candidate:return False
    item=page.locator('#resourceList .resource-name').filter(has_text=re.compile("^"+re.escape(candidate)+"$"))
    if item.count()!=1:return False
    item.click()
    expect(page.locator('#detailCard.active #resourceDetailTitle')).to_have_text(candidate)
    expect(page.locator('#resourceDetailTitle')).to_be_focused()
    assert page.locator('#resourceDetailTitle').evaluate("e=>e.tabIndex===-1 && (getComputedStyle(e).outlineStyle==='none'||parseFloat(getComputedStyle(e).outlineWidth)===0)")
    cta=page.locator('#detailCard .hm-qualification a')
    expect(cta).to_have_text('See if you qualify')
    expect(cta).to_have_attribute('href','https://www.ssa.gov/prepare/check-eligibility-for-benefits')
    assert cta.evaluate("e=>!Array.from(e.querySelectorAll('.hm-question')).some(n=>getComputedStyle(n).display!=='none')")
    expect(page.locator('#detailCard .hm-review-info .hm-question')).to_have_count(1)
    # No clicks on share, Favorite, or external navigation. Only verify
    # available buttons/links for this exact known public office.
    expect(page.locator('#detailCard #favoriteAction button')).to_have_count(1)
    expect(page.locator('#detailCard .detail-share-btn')).to_be_visible()
    expect(page.locator('#detailCard .hm-map-actions .hm-map-google')).to_have_count(1)
    expect(page.locator('#detailCard .hm-map-actions .hm-map-apple')).to_have_count(1)
    return True

def select_safe_public_fixture(page):
    # Select only already-rendered published, explicitly ordinary public
    # location; never a protected or draft resource. Return in memory only.
    return page.evaluate("""()=>{const r=results.find(r=>r.status==='published'&&
      ['jobs','education','food','benefits','utility','wic','legal','financial','tax-preparation','medical','free-clinics'].includes(r.type)&&
      Number.isSafeInteger(Number(r.id))&&Number(r.id)>0&&r.name&&r.address&&r.city&&/^[A-Z]{2}$/.test(r.state||'')&&
      /^[0-9]{5}(?:-[0-9]{4})?$/.test(r.zip||'')&&/^[0-9]+/.test(r.address)&&
      !/confidential|shelter|private residence|domestic violence|safe house|@/i.test(r.name+' '+r.address));
      return r?{id:Number(r.id),name:r.name}:null}""")

class PublicCardCheckFailure(Exception):
    def __init__(self,code):self.code=code

def card_check(code,fn):
    """Fixed reason only. Never include actual locator text, URL/query or API."""
    try:
        value=fn()
        if value is False:raise AssertionError()
        return value
    except Exception:raise PublicCardCheckFailure(code) from None

def check_public_detail(page,expect,fixture):
    # Read the exact existing public-detail request made by the page itself.
    # No added API request, raw response logging, or new permission.
    route=BASE+'/web/helpmap/resource.html?id='+str(fixture["id"])
    api=BASE+'/api/v2/resources/public-detail/'+str(fixture["id"])
    def load():
        with page.expect_response(lambda r:r.url==api,timeout=20000) as received:
            response=page.goto(route,wait_until='domcontentloaded')
            if not response or response.status!=200 or not same_origin(page.url) or page.url!=route:
                raise PublicCardCheckFailure("PUBLIC_CARD_ROUTE")
        return received.value
    api_response=card_check("PUBLIC_CARD_ROUTE_OR_API_UNAVAILABLE",load)
    # Fixed status classes only; no response content, record ID or credentials.
    if api_response.status!=200:
        code={401:"PUBLIC_CARD_API_AUTH_REQUIRED",403:"PUBLIC_CARD_API_FORBIDDEN",404:"PUBLIC_CARD_API_NOT_FOUND"}.get(api_response.status)
        if code is None:code="PUBLIC_CARD_API_SERVER_ERROR" if 500<=api_response.status<=599 else "PUBLIC_CARD_API_OTHER_STATUS"
        raise PublicCardCheckFailure(code)
    record=card_check("PUBLIC_CARD_API_SHAPE",api_response.json)
    card_check("PUBLIC_CARD_EXACT_ID_STATUS",lambda:isinstance(record,dict) and record.get("id")==fixture["id"] and record.get("status")=="published")
    card_check("PUBLIC_CARD_VISIBLE",lambda:expect(page.locator("#resourcePage")).to_be_visible())
    card_check("PUBLIC_CARD_EXACT_TITLE",lambda:expect(page.locator("#resourcePageTitle")).to_have_text(fixture["name"]))
    # Evaluate the actual existing client policy using only this exact public
    # projection; only booleans/counts leave browser memory.
    def policy():
        return page.evaluate("""r=>{
          const normalized={...r,type:r.category,name:r.title,source:r.source_name,sourceUrl:r.source_url,website:r.url};
          return {favorite_allowed:window.HelpMapFavorites.isMatch({id:r.id,name:r.title},normalized)===true,
            navigation_allowed:!!window.HelpMapResourceLink.navigation(normalized),
            public_link_allowed:!!window.HelpMapResourceLink.publicUrl(normalized,location.origin),
            favorite_dom:document.querySelectorAll('#resourceFavoriteAction button').length,
            map_dom:document.querySelectorAll('#resourceAddress .hm-map-actions a').length};
        }""",record)
    diagnostic=card_check("PUBLIC_CARD_POLICY_UNAVAILABLE",policy)
    card_check("PUBLIC_CARD_POLICY_SHAPE",lambda:isinstance(diagnostic,dict) and set(diagnostic)=={"favorite_allowed","navigation_allowed","public_link_allowed","favorite_dom","map_dom"} and
               all(type(diagnostic[k]) is bool for k in ("favorite_allowed","navigation_allowed","public_link_allowed")) and
               all(type(diagnostic[k]) is int and 0<=diagnostic[k]<=10 for k in ("favorite_dom","map_dom")))
    print("Standalone public card policy: "+json.dumps(diagnostic,separators=(",",":")),flush=True)
    card_check("PUBLIC_CARD_TITLE_FOCUS",lambda:page.locator("#resourcePageTitle").focus())
    card_check("PUBLIC_CARD_TITLE_FOCUSED",lambda:expect(page.locator("#resourcePageTitle")).to_be_focused())
    card_check("PUBLIC_CARD_TITLE_OUTLINE",lambda:page.locator("#resourcePageTitle").evaluate("e=>e.tabIndex===-1 && (getComputedStyle(e).outlineStyle==='none'||parseFloat(getComputedStyle(e).outlineWidth)===0)"))
    card_check("PUBLIC_CARD_COPY_CONTROL",lambda:expect(page.locator("#resourceCopy")).to_be_visible())
    # Explicit policy-denied fixture remains an incomplete/failing QA gate,
    # not silently changed to another resource or a pass.
    card_check("PUBLIC_CARD_FAVORITE_POLICY_WITHHELD",lambda:diagnostic["favorite_allowed"])
    card_check("PUBLIC_CARD_NAVIGATION_POLICY_WITHHELD",lambda:diagnostic["navigation_allowed"])
    card_check("PUBLIC_CARD_LINK_POLICY_WITHHELD",lambda:diagnostic["public_link_allowed"])
    card_check("PUBLIC_CARD_FAVORITE_CONTROL",lambda:expect(page.locator("#resourceFavoriteAction button")).to_have_count(1))
    card_check("PUBLIC_CARD_MAP_CONTROLS",lambda:expect(page.locator("#resourceAddress .hm-map-actions a")).to_have_count(2))
    # No Share/Copy/Favorite/maps clicks in live QA.
    for locale in ("es","uk","ru","en"):
        card_check("PUBLIC_CARD_LANGUAGE_SELECT",lambda:page.locator("#helpmapLanguage").select_option(locale))
        card_check("PUBLIC_CARD_TRANSLATED_TITLE",lambda:expect(page.locator("#resourcePageTitle")).to_have_text(fixture["name"]))
        card_check("PUBLIC_CARD_TRANSLATED_LOCALE",lambda:expect(page.locator("html")).to_have_attribute("lang",locale))

def check_public_pages(page,expect):
    # Fixed same-origin navigation only; no forms submitted, no links clicked.
    paths=("/web/helpmap/impact.html","/web/helpmap/roadmap.html","/web/helpmap/services.html",
           "/web/helpmap/statistics.html","/web/helpmap/partnership.html","/web/helpmap/favorites.html")
    for path in paths:
        response=page.goto(BASE+path,wait_until="domcontentloaded",timeout=20000)
        assert response and response.status==200 and same_origin(page.url)
        expect(page.locator("h1").first).to_be_visible()
        language=page.locator("#helpmapLanguage")
        if path.endswith("favorites.html"):
            expect(page.locator("#favoritesEmpty")).to_be_visible()
        else:
            expect(language).to_have_count(1)
            for locale in ("es","uk","ru","en"):
                language.select_option(locale)
                expect(page.locator("html")).to_have_attribute("lang",locale)
                expect(language).to_have_value(locale)
    return len(paths)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--expected-revision",default="")
    parser.add_argument("--performance-only",action="store_true")
    parser.add_argument("--performance-fixture",default="")
    args=parser.parse_args()
    if args.performance_fixture and not re.fullmatch("[a-f0-9]{64}",args.performance_fixture):
        print("Invalid performance fixture key; no authentication attempted.");return 2
    if args.expected_revision and not re.fullmatch("[a-f0-9]{40}",args.expected_revision):
        print("Invalid expected release revision; no authentication attempted.");return 2
    user=os.environ.get('STAGING_QA_USERNAME')
    password=os.environ.get('STAGING_QA_PASSWORD')
    if not user or not password:
        print('Staging QA credentials are not configured for this job.');return 2
    probe=basic_auth_preflight(user,password)
    print(f"Fixed-origin Basic-auth probe: HTTP {probe['status']}; state={probe['state']}; no redirect follow",flush=True)
    if probe["status"]!=200:
        print("BLOCKED: Staging authorization or transport failed; browser not started and no retry.",flush=True)
        return 3
    observed=release_probe(user,password)
    if not observed or (args.expected_revision and observed!=args.expected_revision):
        print("BLOCKED: Staging release revision unavailable or does not match expected revision.",flush=True)
        return 4
    print("Authenticated Staging release: "+observed,flush=True)
    # Only a nonsecret boolean for the existing job's guarded one-shot timing.
    output=os.environ.get("GITHUB_OUTPUT")
    if output:
        try:
            with open(output,"a",encoding="utf-8") as f:f.write("authenticated=true\n")
        except OSError:
            print("BLOCKED: CI step output unavailable.");return 4
    if args.performance_only:
        from staging_live_performance import measure,score
        try:
            result=measure(user,password,observed,route_read_only,args.performance_fixture)
            if release_probe(user,password)!=observed:
                result["status"]="incomplete";result["blocker"]="RELEASE_CHANGED_DURING_SAMPLE";result["score"]=score(result)
            print("HM-UX-v1 live aggregate: "+json.dumps(result,separators=(",",":")),flush=True)
            return 0 if result["score"]["score_out_of_20"] is not None else 6
        except Exception:
            print('HM-UX-v1 live aggregate: {"status":"incomplete","blocker":"BROWSER_SETUP_FAILED","score":{"score_out_of_20":null}}');return 6
    from playwright.sync_api import sync_playwright, expect
    stage='browser startup'
    fixture_blocked=False
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            try:
                device={k:v for k,v in p.devices['iPhone 14'].items() if k!='default_browser_type'}
                for profile,opts in [('desktop',{'viewport':{'width':1440,'height':900}}),('iphone14-emulated',device)]:
                    context=browser.new_context(**opts,locale='en-US',service_workers='block',
                        http_credentials={'username':user,'password':password,'origin':BASE})
                    try:
                        context.route("**/*",route_read_only)
                        page=context.new_page();errors=[]
                        page.on('pageerror',lambda exc:errors.append(True))
                        stage=f'{profile}: load secured Staging map'
                        response=page.goto(BASE+'/web/helpmap/index.html',wait_until='domcontentloaded',timeout=30000)
                        stage=f'{profile}: authenticated HTTP status and origin'
                        if not response:raise RuntimeError()
                        # Status and two header flags only, never page content, URLs or credentials.
                        cache=response.headers.get('cache-control','').lower()
                        print(f'{profile}: HTTP {response.status}; expected origin={page.url.startswith(BASE+"/")}; no-store={"no-store" in cache}; no-cache={"no-cache" in cache}',flush=True)
                        if response.status!=200 or not page.url.startswith(BASE+'/'):raise RuntimeError()
                        stage=f'{profile}: live HTTP cache policy'
                        assert 'no-store' in cache
                        stage=f'{profile}: map coverage data available'
                        page.wait_for_function('typeof coverageSnapshot!=="undefined" && coverageSnapshot!==null',timeout=30000)
                        stage=f'{profile}: 24 main category counters, medical subtypes and total match source aggregate'
                        page.wait_for_function(LIVE_BADGES_JS,timeout=30000)
                        print(f'{profile}: all 24 main category badges, 3 medical subtypes and total verified against live aggregate.',flush=True)
                        stage=f'{profile}: independent housing counters'
                        assert page.locator('[data-type="shelter"]').count()==0
                        assert page.evaluate("""() => {
                           const raw=new Map(coverageSnapshot.mapped_breakdown.category.map(x=>[x.label,x.count]));
                           return ['emergency-shelter','affordable-housing','rental-assistance'].every(k=>
                           Number(document.querySelector('[data-type="'+k+'"] .hm-category-count').textContent.replaceAll(',',''))===(raw.get(k)||0));
                        }""")
                        stage=f'{profile}: Illinois and category switch'
                        page.locator('#stateInput').fill('Ill')
                        page.locator('#stateChoices').get_by_role('option',name='Illinois',exact=True).click()
                        page.locator('#findResources').click()
                        page.wait_for_function("searchMode==='state' && ['ready','empty'].includes(searchState)",timeout=30000)
                        public_fixture=select_safe_public_fixture(page) if profile=="desktop" else None
                        page.locator('[data-type="emergency-shelter"]').click()
                        page.wait_for_function("selectedState==='IL' && selectedCategories.join(',')==='emergency-shelter' && ['ready','empty'].includes(searchState)",timeout=30000)
                        page.locator('[data-type="rental-assistance"]').click()
                        page.wait_for_function("selectedState==='IL' && selectedCategories.join(',')==='rental-assistance' && ['ready','empty'].includes(searchState)",timeout=30000)
                        stage=f'{profile}: Show on US map clears state'
                        page.locator('#categoryNationalOverview').click()
                        page.wait_for_function("searchMode==='overview' && selectedState===null && selectedCategories.join(',')==='rental-assistance'",timeout=30000)
                        expect(page.locator('#stateInput')).to_have_value('')
                        stage=f'{profile}: live count agrees with raw rental category'
                        page.wait_for_function("""() => {
                          const item=coverageSnapshot.mapped_breakdown.category.find(x=>x.label==='rental-assistance');
                          return Number(document.querySelector('#count').textContent.replaceAll(',',''))===(item?.count||0);
                        }""",timeout=30000)
                        stage=f'{profile}: exact known SSA public-office detail fixture'
                        if profile=='desktop':
                            if not check_known_ssa(page,expect):
                                print("BLOCKED: exact SSA D60 fixture not in rendered results; no replacement inferred.",flush=True)
                                fixture_blocked=True
                            else:
                                print("PASS desktop: exact SSA public detail, official CTA and available card actions (no clicks/writes).",flush=True)
                        stage=f'{profile}: public mission/roadmap locale navigation'
                        response=page.goto(BASE+'/web/helpmap/impact.html',wait_until='domcontentloaded')
                        assert response and response.status==200
                        expect(page.locator('nav [aria-current="page"]')).to_have_count(1)
                        page.locator('#helpmapLanguage').select_option('es')
                        expect(page.locator('html')).to_have_attribute('lang','es')
                        page.locator("nav a[href='./roadmap.html']").click()
                        expect(page.locator('html')).to_have_attribute('lang','es')
                        expect(page.locator('#helpmapLanguage')).to_have_value('es')
                        expect(page.locator('nav [aria-current="page"]')).to_have_count(1)
                        page.locator('#helpmapLanguage').select_option('en')
                        if profile=='desktop':
                            stage='desktop: all informational public pages and locales'
                            count=check_public_pages(page,expect)
                            print(f'PASS desktop: {count} informational public pages, language selectors and empty device favorites.',flush=True)
                            stage='desktop: standalone public resource card'
                            if public_fixture is None:
                                print('BLOCKED: ordinary published card fixture not in initial rendered Illinois results.',flush=True);fixture_blocked=True
                            else:
                                check_public_detail(page,expect,public_fixture)
                                print('PASS desktop: standalone published detail, stable ID link, available public actions, all four languages (no writes).',flush=True)
                        stage=f'{profile}: public reviews accessible'
                        response=page.goto(BASE+'/professional-reviews',wait_until='domcontentloaded')
                        assert response and response.status==200
                        expect(page.locator('#kind')).to_have_value('expert')
                        expect(page.locator('#expertFields')).to_be_visible()
                        expect(page.locator('#reviewHeading')).to_have_text('Independent Professional Reviews')
                        if profile=='desktop':
                            for locale in ("es","uk","ru","en"):
                                page.locator("#helpmapLanguage").select_option(locale)
                                expect(page.locator("html")).to_have_attribute("lang",locale)
                                expect(page.locator("#expertFields")).to_be_visible()
                        response=page.goto(BASE+'/community-reviews',wait_until='domcontentloaded')
                        assert response and response.status==200
                        expect(page.locator('#communityFields')).to_be_visible()
                        expect(page.locator('#reviewHeading')).to_have_text('Community Reviews')
                        if profile=='desktop':
                            for locale in ("es","uk","ru","en"):
                                page.locator("#helpmapLanguage").select_option(locale)
                                expect(page.locator("html")).to_have_attribute("lang",locale)
                                expect(page.locator("#communityFields")).to_be_visible()
                        assert not errors
                        print(f'PASS {profile}: live category scope, counts, national reset, expert review form; read-only.')
                    finally:context.close()
            finally:browser.close()
    except Exception as exc:
        # Deliberately avoid exceptions/traces containing authenticated page data.
        reason=("; reason="+exc.code) if isinstance(exc,PublicCardCheckFailure) else ""
        print('FAIL: '+stage+'; exception type='+type(exc).__name__+reason+' (sanitized; no authenticated DOM or credentials logged)')
        return 1
    return 5 if fixture_blocked else 0
if __name__=='__main__':sys.exit(main())

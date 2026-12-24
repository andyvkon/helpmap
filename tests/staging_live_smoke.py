"""Authorized, read-only live Staging QA for GitHub Actions.
Credentials remain in runner environment; no screenshot, trace, page dump, private
resource names, credential output, production access, or mutation requests.
"""
import base64, http.client, os, sys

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

def main():
    from playwright.sync_api import sync_playwright, expect
    user=os.environ.get('STAGING_QA_USERNAME')
    password=os.environ.get('STAGING_QA_PASSWORD')
    if not user or not password:
        print('Staging QA credentials are not configured for this job.');return 2
    probe=basic_auth_preflight(user,password)
    print(f"Fixed-origin Basic-auth probe: HTTP {probe['status']}; state={probe['state']}; no redirect follow",flush=True)
    stage='browser startup'
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            try:
                device={k:v for k,v in p.devices['iPhone 14'].items() if k!='default_browser_type'}
                for profile,opts in [('desktop',{'viewport':{'width':1440,'height':900}}),('iphone14-emulated',device)]:
                    context=browser.new_context(**opts,locale='en-US',service_workers='block',
                        http_credentials={'username':user,'password':password,'origin':BASE})
                    try:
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
                        stage=f'{profile}: public reviews accessible'
                        response=page.goto(BASE+'/professional-reviews',wait_until='domcontentloaded')
                        assert response and response.status==200
                        expect(page.locator('#kind')).to_have_value('expert')
                        expect(page.locator('#expertFields')).to_be_visible()
                        expect(page.locator('#reviewHeading')).to_have_text('Independent Professional Reviews')
                        response=page.goto(BASE+'/community-reviews',wait_until='domcontentloaded')
                        assert response and response.status==200
                        expect(page.locator('#communityFields')).to_be_visible()
                        expect(page.locator('#reviewHeading')).to_have_text('Community Reviews')
                        assert not errors
                        print(f'PASS {profile}: live category scope, counts, national reset, expert review form; read-only.')
                    finally:context.close()
            finally:browser.close()
    except Exception as exc:
        # Deliberately avoid exceptions/traces containing authenticated page data.
        print('FAIL: '+stage+'; exception type='+type(exc).__name__+' (sanitized; no authenticated DOM or credentials logged)')
        return 1
    return 0
if __name__=='__main__':sys.exit(main())

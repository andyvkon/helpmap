"""Authorized, read-only live Staging QA for GitHub Actions.
Credentials remain in runner environment; no screenshot, trace, page dump, private
resource names, credential output, production access, or mutation requests.
"""
import os, sys
from playwright.sync_api import sync_playwright, expect

BASE='https://staging.myhelpmap.com'
def main():
    user=os.environ.get('STAGING_QA_USERNAME')
    password=os.environ.get('STAGING_QA_PASSWORD')
    if not user or not password:
        print('Staging QA credentials are not configured for this job.');return 2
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

"""Offline public page locale QA using exact repository assets, no Staging or secrets."""
from argparse import ArgumentParser
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
STRICT_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
              "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
              "form-action 'none'; object-src 'none'")

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)
    def log_message(self, *_): pass
    def end_headers(self):
        if self.path.split("?")[0].endswith(".html"):
            self.send_header("Content-Security-Policy", STRICT_CSP)
        super().end_headers()

EXPECTED = {
    "impact.html": ["From Assistance to Independence", "De la asistencia a la independencia",
                    "Від допомоги до самостійності", "От помощи к самостоятельности"],
    "roadmap.html": ["Development roadmap", "Hoja de ruta de desarrollo", "План розвитку", "План развития"],
    "services.html": ["National service directories", "Directorios nacionales de servicios",
                      "Національні каталоги послуг", "Национальные каталоги услуг"],
    "statistics.html": ["Resource coverage", "Cobertura de recursos", "Охоплення ресурсів", "Охват ресурсов"],
}
STATS = {
    "scope": "public", "total_resources": 1234, "mapped_resources": 1234,
    "states_and_dc_covered": 1, "cities_covered": 2, "counties_covered": 1,
    "categories_covered": 1, "data_sources": 1, "unique_organizations": 1,
    "distinct_resource_titles_proxy": 1, "verification_dates_recorded": 1,
    "published_resources": 1, "records_requiring_review": 0, "duplicate_records_removed": None,
    "last_recorded_import": "2027-01-01T14:08:15.752828+00:00", "field_completeness_percent": 100, "coverage_fields": {"phone": 1},
    "breakdown": {"state": [{"label": "IL", "count": 1234}], "source": [{"label": "Official source unchanged", "count": 1234}],
                  "category": [{"label": "jobs", "count": 1234}]},
    "mapped_breakdown": {"state": [{"label": "IL", "count": 1234}], "source": [{"label": "Official source unchanged", "count": 1234}],
                         "category": [{"label": "jobs", "count": 1234}]},
}
def assert_no_horizontal_overflow(page, filename, lang):
    measured=page.evaluate("""() => {
      const elems=Array.from(document.querySelectorAll('body *'));
      const describe=el=>({tag:el.tagName,id:el.id,cls:typeof el.className==='string'?el.className:'svg',
        right:Math.round(el.getBoundingClientRect().right),clientWidth:el.clientWidth,scrollWidth:el.scrollWidth});
      const offenders=elems.filter(el=>{const r=el.getBoundingClientRect();return r.width>0&&(r.right>innerWidth+1||r.left < -1)}).slice(0,8).map(describe);
      const innerOverflow=elems.filter(el=>{const r=el.getBoundingClientRect();return r.width>0&&el.clientWidth>0&&el.scrollWidth>el.clientWidth+1}).slice(0,12).map(describe);
      const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
      const textOverflow=[];
      while(walker.nextNode()&&textOverflow.length<12){
        const node=walker.currentNode;if(!node.textContent.trim())continue;
        const range=document.createRange();range.selectNodeContents(node);
        for(const r of range.getClientRects())if(r.width>0&&(r.right>innerWidth+1||r.left < -1)){
          const el=node.parentElement;textOverflow.push({...describe(el),textRight:Math.round(r.right),font:getComputedStyle(el).fontSize});break;
        }
      }
      return {scrollWidth:document.documentElement.scrollWidth,innerWidth:innerWidth,offenders,innerOverflow,textOverflow,scrollX,visualWidth:visualViewport?.width};
    }""")
    assert measured["scrollWidth"]<=measured["innerWidth"]+1, (filename,lang,measured)

def run(engine: str):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    base = origin+"/web/helpmap/"
    try:
        with sync_playwright() as p:
            browser = getattr(p, engine).launch()
            context = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-MX",
                                          is_mobile=True, has_touch=True, service_workers="block")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            requests = []
            def receive(route):
                requests.append(route.request.url)
                if route.request.url.endswith("/summary"):
                    route.fulfill(json={"state": "ok", "counts": {"received_help": 6, "found_training": 4,
                                                               "reported_employment": None}})
                else:
                    route.fulfill(json=STATS)
            page.route("**/api/v2/outcomes/summary", receive)
            page.route("**/api/v2/statistics*", receive)
            page.goto(base + "impact.html")
            expect(page.locator("html")).to_have_attribute("lang", "en")
            expect(page.locator("h1")).to_have_text(EXPECTED["impact.html"][0])
            checks = 0
            navigation_checks = 0
            current_labels = ("Current page","Página actual","Поточна сторінка","Текущая страница")
            for index, lang in enumerate(("en", "es", "uk", "ru")):
                page.goto(base + "impact.html")
                page.locator("#outcome-help").select_option("true")
                page.locator("#outcome-consent").check()
                page.wait_for_function("!document.getElementById('outcome-summary').hasAttribute('data-page-text')")
                request_count = len(requests)
                page.locator("#helpmapLanguage").select_option(lang)
                expect(page.locator("#outcome-help")).to_have_value("true")
                expect(page.locator("#outcome-consent")).to_be_checked()
                assert len(requests) == request_count, "language switch must not refetch outcomes"
                for filename, headings in EXPECTED.items():
                    if filename == "roadmap.html":
                        page.locator("nav a[href='./roadmap.html']").click()
                    else:
                        page.goto(base+filename)
                    expect(page.locator("html")).to_have_attribute("lang", lang)
                    expect(page.locator("h1")).to_have_text(headings[index])
                    expect(page.locator("#helpmapLanguage")).to_have_value(lang)
                    assert page.evaluate("""Array.from(document.querySelectorAll('[data-page-text]')).every(
                        el=>el.textContent===HelpMapPublicContent.t(el.dataset.pageText))""")
                    if filename == "impact.html":
                        page.wait_for_function("!document.getElementById('outcome-summary').hasAttribute('data-page-text')")
                        page.locator("#outcome-help").select_option("true")
                        page.locator("#outcome-consent").check()
                        active = page.locator('nav [aria-current="page"]')
                        expect(active).to_have_count(1)
                        expect(active.locator("small")).to_have_text(current_labels[index])
                        assert active.evaluate("(el)=>el.tagName==='SPAN' && !el.hasAttribute('href') && el.tabIndex===-1 && getComputedStyle(el).cursor==='default'")
                        before = (page.url,page.evaluate("history.length"),len(requests))
                        active.tap()
                        assert (page.url,page.evaluate("history.length"),len(requests)) == before
                        expect(page.locator("#outcome-help")).to_have_value("true")
                        expect(page.locator("#outcome-consent")).to_be_checked()
                        assert_no_horizontal_overflow(page,filename,lang)
                        navigation_checks += 1
                        assert ("anonymous affirmative reports" in page.locator("#outcome-summary").inner_text()) == (lang=="en")
                        assert page.locator("#outcome-consent").count() == 1
                        assert not page.get_by_text("Mission and evaluation notes are in English.",exact=False).count()
                    elif filename == "roadmap.html":
                        total = page.locator("#developmentMilestones>li").count()
                        assert total >= 11
                        page.locator('[data-phase-filter="completed"]').click()
                        assert page.locator('#developmentMilestones>li:visible').count() == page.locator('#developmentMilestones>li[data-phase="completed"]').count()
                        assert page.locator("#developmentMilestones a").count() >= 8
                        first = page.locator("#developmentMilestones>li strong").first.inner_text()
                        assert (first == "Match counts to the search area") == (lang == "en")
                        active = page.locator('nav [aria-current="page"]')
                        expect(active.locator("small")).to_have_text(current_labels[index])
                        assert active.evaluate("(el)=>el.tagName==='SPAN' && !el.hasAttribute('href') && el.tabIndex===-1")
                        before = (page.url,page.evaluate("history.length"))
                        active.tap()
                        assert (page.url,page.evaluate("history.length"))==before
                        page.locator("nav a[href='./impact.html']").tap()
                        expect(page.locator("h1")).to_have_text(EXPECTED["impact.html"][index])
                        other_index=(index+1)%4
                        other_lang=("en","es","uk","ru")[other_index]
                        page.locator("#helpmapLanguage").select_option(other_lang)
                        page.go_back()
                        expect(page.locator("h1")).to_have_text(EXPECTED["roadmap.html"][other_index])
                        expect(page.locator("#helpmapLanguage")).to_have_value(other_lang)
                        page.locator("#helpmapLanguage").select_option(lang)
                        page.go_forward()
                        expect(page.locator("h1")).to_have_text(EXPECTED["impact.html"][index])
                        expect(page.locator("#helpmapLanguage")).to_have_value(lang)
                        page.go_back()
                        expect(page.locator("h1")).to_have_text(EXPECTED["roadmap.html"][index])
                        assert_no_horizontal_overflow(page,filename,lang)
                        navigation_checks += 1
                    elif filename == "services.html":
                        expect(page.locator("#directory-links li").first).to_be_visible()
                        assert page.locator("#directory-links a").first.get_attribute("href").startswith("https://")
                        assert ("public directory links" in page.locator("#directory-status").inner_text()) == (lang == "en")
                        page.locator("#directory-category").select_option("jobs")
                        expect(page.locator("#directory-links li")).to_have_count(1)
                    else:
                        expect(page.locator("#metrics dt").first).to_be_visible()
                        stamp = page.locator('#metrics div').filter(has=page.locator('dt', has_text=page.evaluate("HelpMapPublicContent.t('Last recorded import')"))).locator("dd")
                        expected_stamp = page.evaluate("""lang => new Intl.DateTimeFormat(lang, {
                            timeZone:"UTC", year:"numeric", month:"short", day:"numeric", hour:"numeric",
                            minute:"2-digit"
                        }).format(new Date("2027-01-01T14:08:00Z")) + " UTC" """, lang)
                        expect(stamp).to_have_text(expected_stamp)
                        assert "T14:" not in stamp.inner_text() and ".752828" not in stamp.inner_text()
                        assert_no_horizontal_overflow(page, filename, lang)
                        page.locator("#breakdown").select_option("source")
                        expect(page.locator("#rows th")).to_have_text("Official source unchanged")
                        page.locator("#breakdown").select_option("category")
                        assert page.locator("#rows th").inner_text() != "jobs"
                    checks += 1
            original_stamp = STATS["last_recorded_import"]
            for invalid_stamp in (None, "invalid", "2027-01-01T14:08:15"):
                STATS["last_recorded_import"] = invalid_stamp
                page.goto(base+"statistics.html")
                label = page.evaluate("HelpMapPublicContent.t('Last recorded import')")
                expect(page.locator('#metrics div').filter(has=page.locator('dt', has_text=label)).locator("dd")).to_have_text(page.evaluate("HelpMapPublicContent.t('Not recorded')"))
            STATS["last_recorded_import"] = original_stamp
            assert navigation_checks == 8, navigation_checks
            assert not errors, errors
            browser.close()
            print(f"{engine}: {checks}/16 locale/page checks passed incl. true navigation, form state, no refetch, dynamic summaries, exact source names.")
    finally:
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--engine", choices=("chromium", "webkit"), default="chromium")
    run(parser.parse_args().engine)

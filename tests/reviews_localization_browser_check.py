"""Actual hosted Chromium on isolated HelpMap shell; every review API request is mocked.

No real review is submitted, no live site accessed, no real names or data used.
"""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
from mobile_layout_check import start_local_app

HEADINGS={
 "en":("Community Reviews","Independent Professional Reviews"),
 "es":("Reseñas de la comunidad","Evaluaciones profesionales independientes"),
 "uk":("Відгуки громади","Незалежні професійні оцінки"),
 "ru":("Отзывы сообщества","Независимые профессиональные оценки"),
}
AUTHOR="Synthetic original author"
ORGANIZATION="Synthetic original organization"
REVIEW_TEXT="<img src=x onerror=alert(1)> original synthetic review"
DRAFT="Synthetic draft stays as typed"
SUBMISSION_STATUS={
 "en":"Too many reviews; try again later.",
 "es":"Demasiadas reseñas; inténtalo más tarde.",
 "uk":"Забагато відгуків; спробуйте пізніше.",
 "ru":"Слишком много отзывов; попробуйте позже.",
}

# These public-safe map categories were absent from the review form before R67.
# Test real browser option translations independently of the Node stub, with
# an empty mocked review list and no submission.
CATEGORY_LABELS = {
 "affordable-housing": ("Affordable housing / subsidies", "Vivienda asequible / subsidios", "Доступне житло / субсидії", "Льготное жильё / субсидии"),
 "free-clinics": ("Free & charitable clinics", "Clínicas gratuitas y benéficas", "Безоплатні та благодійні клініки", "Бесплатные и благотворительные клиники"),
 "medical-financial-assistance": ("Medical financial assistance", "Ayuda financiera médica", "Фінансова допомога на лікування", "Финансовая помощь на лечение"),
 "health-insurance-enrollment": ("Health insurance enrollment help", "Ayuda para inscribirse en seguro médico", "Допомога з оформленням медичного страхування", "Помощь с оформлением медицинской страховки"),
 "dental": ("Dental assistance", "Atención dental", "Стоматологічна допомога", "Стоматологическая помощь"),
 "veterans": ("Veterans assistance", "Ayuda para veteranos", "Допомога ветеранам", "Помощь ветеранам"),
 "benefits": ("Government grants & benefits", "Prestaciones y ayudas del gobierno", "Державні виплати й гранти", "Государственные пособия и гранты"),
}

def check_category_options(browser, base, profile, viewport):
    context=browser.new_context(viewport=viewport,locale="ru-RU",service_workers="block",has_touch=profile=="mobile")
    try:
        page=context.new_page(); requests=[]; external=[]; errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        def empty_review_feed(route):
            u=urlparse(route.request.url)
            if u.netloc!=urlparse(base).netloc:
                external.append(u.netloc);route.abort();return
            if u.path=="/api/v2/reviews":
                requests.append(route.request.method)
                if route.request.method!="GET":
                    route.fulfill(status=405,json={"detail":"Fixture is read-only"});return
                route.fulfill(json={"items":[]});return
            route.continue_()
        page.route("**/*",empty_review_feed)
        page.goto(base+"/community-reviews")
        expect(page.locator("#reviewHeading")).to_have_text(HEADINGS["en"][0])
        active=page.locator("nav span.hm-nav-community[aria-current=page]")
        expect(active).to_have_count(1)
        assert active.get_attribute("href") is None
        expect(page.locator("nav a.hm-nav-professional")).to_have_count(1)
        expect(page.locator("#more")).not_to_be_disabled()
        category=page.locator("#category")
        for lang_index,lang in enumerate(("en","es","uk","ru")):
            page.locator("#helpmapLanguage").select_option(lang)
            expect(active.locator("small")).to_have_text(("Current page","Página actual","Поточна сторінка","Текущая страница")[lang_index])
            before=(page.url,len(requests))
            active.click()
            assert (page.url,len(requests))==before
            for key,labels in CATEGORY_LABELS.items():
                option=category.locator(f'option[value="{key}"]')
                expect(option).to_have_count(1)
                expect(option).to_have_text(labels[lang_index])
                category.select_option(key)
                expect(category).to_have_value(key)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        for excluded in ("childcare","shelter","domestic-violence","mental-health","substance-use"):
            expect(category.locator(f'option[value="{excluded}"]')).to_have_count(0)
        page.locator("#helpmapLanguage").select_option("en")
        category.select_option("dental")
        expect(category).to_have_value("dental")
        expect(page.locator("#results article")).to_have_count(0)
        assert requests==["GET"] and not external and not errors,(requests,external,errors)
        screenshots=os.environ.get("HELPMAP_QA_SCREENSHOTS")
        if screenshots:
            folder=Path(screenshots);folder.mkdir(parents=True,exist_ok=True)
            category.evaluate("(el)=>el.scrollIntoView({block:'center'})")
            page.screenshot(path=folder/f"reviews-expanded-categories-{profile}-empty-fixture.png")
        print(f"PASS {profile}: seven category options, four translations, no protected options, one read and no submissions.")
    finally:
        context.close()

def main():
    os.environ.setdefault("ADMIN_TOKEN","synthetic-review-localization-only")
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        server,thread,base=start_local_app(Path(tmp)/"isolated.sqlite")
        try:
            browser=pw.chromium.launch()
            try:
                for profile,viewport in (("desktop",{"width":1440,"height":900}),("mobile",{"width":390,"height":844})):
                    check_category_options(browser,base,profile,viewport)
                    # New isolated context has no saved selection, even with Russian browser locale.
                    context=browser.new_context(viewport=viewport,locale="ru-RU",service_workers="block",has_touch=profile=="mobile")
                    page=context.new_page();errors=[];requests=[];posts=[];external=[]
                    page.on("pageerror",lambda exc:errors.append(str(exc)))
                    def route_request(route):
                        u=urlparse(route.request.url)
                        if u.netloc!=urlparse(base).netloc:
                            external.append(u.netloc);route.abort();return
                        if u.path=="/api/v2/reviews":
                            requests.append(route.request.method)
                            if route.request.method=="POST":
                                posts.append(route.request.post_data_json)
                                route.fulfill(status=429,json={"detail":"synthetic throttled response"});return
                            query=parse_qs(u.query);kind=query.get("kind",["community"])[0]
                            fixture={"id":1,"kind":kind,"name":AUTHOR,"text":REVIEW_TEXT,"category":"jobs",
                                "found":True,"received_help":False,"verification":{"identity":True}}
                            if kind=="expert":
                                fixture.update({"organization":ORGANIZATION,"independence":"independent","dimensions":{"security":4}})
                            if query.get("resource_id")==["17"]:
                                fixture["resource_id"]=17
                                route.fulfill(json={"items":[fixture,{"id":99,"kind":"community","resource_id":20,"text":"Unrelated organization fixture"}]});return
                            route.fulfill(json={"items":[fixture]});return
                        route.continue_()
                    page.route("**/*",route_request)

                    page.goto(base+"/community-reviews")
                    expect(page.locator("#reviewHeading")).to_have_text(HEADINGS["en"][0])
                    expect(page.locator("#results")).to_contain_text(REVIEW_TEXT)
                    assert page.evaluate("document.documentElement.lang")== "en"
                    # A direct review link from map cards retains the resource context.
                    page.goto(base+"/web/helpmap/reviews.html?kind=community&resource_id=17")
                    expect(page.locator("nav a.hm-nav-community")).to_have_count(1)
                    expect(page.locator("nav [aria-current=page]")).to_have_count(0)
                    expect(page.locator("#resourceContext")).to_contain_text("17")
                    expect(page.locator("#filter")).to_be_hidden()
                    expect(page.locator("#results")).to_contain_text("Resource: #17")
                    expect(page.locator("#results")).not_to_contain_text("Unrelated organization fixture")
                    expect(page.locator("#results")).to_contain_text(AUTHOR)
                    page.locator("#text").fill(DRAFT)
                    page.locator("#publicConsent").check()
                    page.locator("#identityConsent").check()
                    page.locator("#name").fill("Synthetic original name")
                    page.locator("#rating").select_option("4")
                    page.locator("#category").select_option("jobs")
                    page.locator("#found").select_option("true")
                    page.locator("#received").select_option("false")
                    expected_gets=requests.count("GET")
                    for lang in ("es","uk","ru","en"):
                        page.locator("#helpmapLanguage").select_option(lang)
                        expect(page.locator("#reviewHeading")).to_have_text(HEADINGS[lang][0])
                        expect(page.locator("#text")).to_have_value(DRAFT)
                        expect(page.locator("#name")).to_have_value("Synthetic original name")
                        expect(page.locator("#publicConsent")).to_be_checked()
                        expect(page.locator("#identityConsent")).to_be_checked()
                        expect(page.locator("#category")).to_have_value("jobs")
                        expect(page.locator("#rating")).to_have_value("4")
                        expect(page.locator("#results")).to_contain_text(REVIEW_TEXT)
                        expect(page.locator("#results")).to_contain_text(AUTHOR)
                        expect(page.locator("#results img")).to_have_count(0)
                        assert page.evaluate("document.documentElement.lang")==lang
                        assert page.evaluate("localStorage.getItem('helpmap.language')")==lang
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    assert requests.count("GET")==expected_gets
                    assert not posts
                    page.locator("#reviewForm button[type=submit]").click()
                    expect(page.locator("#submitStatus")).to_have_text(SUBMISSION_STATUS["en"])
                    first=posts[-1]
                    assert {k:v for k,v in first.items() if k!="submission_id"}=={
                        "kind":"community","text":DRAFT,"public_consent":True,"identity_consent":True,
                        "resource_id":17,"rating":4,"category":"jobs","found":True,"received_help":False,"name":"Synthetic original name"}
                    page.locator("#helpmapLanguage").select_option("es")
                    expect(page.locator("#submitStatus")).to_have_text(SUBMISSION_STATUS["es"])
                    page.locator("#reviewForm button[type=submit]").click()
                    expect(page.locator("#submitStatus")).to_have_text(SUBMISSION_STATUS["es"])
                    assert posts[-1]==first,"language switch does not alter moderation payload or retry UUID"

                    page.goto(base+"/professional-reviews")
                    expect(page.locator("nav span.hm-nav-professional[aria-current=page]")).to_have_count(1)
                    expect(page.locator("nav a.hm-nav-community")).to_have_count(1)
                    expect(page.locator("#reviewHeading")).to_have_text(HEADINGS["es"][1])
                    expect(page.locator("#expertFields")).to_be_visible()
                    expect(page.locator("#results")).to_contain_text(ORGANIZATION)
                    expect(page.locator("#publicConsent")).not_to_be_checked()
                    expect(page.locator("#identityConsent")).to_be_disabled()
                    expect(page.locator("#evidenceUseConsent")).not_to_be_checked()
                    page.locator("#evidenceUseConsent").check()
                    page.locator("#text").fill(DRAFT)
                    page.locator("#reviewDate").fill("2026-12-23")
                    page.locator("#projectVersion").fill("synthetic commit")
                    page.locator("#method").fill("synthetic evaluation method")
                    page.locator("#independence").select_option("independent")
                    page.locator("#d_security").select_option("4")
                    expected_gets=requests.count("GET")
                    for lang in ("uk","ru","en","es"):
                        page.locator("#helpmapLanguage").select_option(lang)
                        expect(page.locator("#reviewHeading")).to_have_text(HEADINGS[lang][1])
                        expect(page.locator("#evidenceUseConsent")).to_be_checked()
                        expect(page.locator("#publicConsent")).not_to_be_checked()
                        expect(page.locator("#identityConsent")).to_be_disabled()
                        expect(page.locator("#d_security")).to_have_value("4")
                        expect(page.locator("#results")).to_contain_text(ORGANIZATION)
                        expect(page.locator("#text")).to_have_value(DRAFT)
                    assert requests.count("GET")==expected_gets
                    page.locator(".canonical-copy summary").click()
                    expect(page.locator(".canonical-copy [lang=en]")).to_contain_text(
                      "This is optional and does not authorize public publication or file sharing.")
                    page.locator("#reviewForm button[type=submit]").click()
                    expect(page.locator("#submitStatus")).to_have_text(SUBMISSION_STATUS["es"])
                    assert {k:v for k,v in posts[-1].items() if k!="submission_id"}=={
                        "kind":"expert","text":DRAFT,"public_consent":False,"identity_consent":False,
                        "evidence_use_consent":True,"review_date":"2026-12-23","project_version":"synthetic commit",
                        "method":"synthetic evaluation method","independence":"independent","conflicts":"",
                        "shortcomings":"","recommendations":"","dimensions":{"security":4}}
                    assert len(posts)==3,posts
                    before_invalid=len(requests)
                    page.goto(base+"/web/helpmap/reviews.html?resource_id=private%40example.test")
                    expect(page.locator("#reviewForm")).to_be_hidden()
                    expect(page.locator("#resourceScopeNotice")).to_be_visible()
                    expect(page.locator("#results")).to_contain_text("Aún no se ha publicado ninguna reseña")
                    assert len(requests)==before_invalid and len(posts)==3
                    assert not errors,errors
                    assert not external,external
                    context.close()
                    print(f"PASS {profile}: all four languages and English default, persistent selection, unchanged authored text, separate consent and exact mocked payload.")
            finally: browser.close()
        finally:
            server.should_exit=True;thread.join(10)
if __name__=="__main__":main()

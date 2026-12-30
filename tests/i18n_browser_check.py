"""Exercise HelpMap language switching at the FastAPI entry point with isolated QA fixtures."""
import argparse
import os
from pathlib import Path
import tempfile
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app

COPY = {
    "en": ("Find Resources", "Food assistance", "U.S. ZIP code", "1 resource", "← Back to map"),
    "es": ("Buscar recursos", "Ayuda alimentaria", "Código postal de EE. UU.", "1 recurso", "← Volver al mapa"),
    "uk": ("Знайти допомогу", "Продуктова допомога", "Поштовий індекс США (ZIP)", "1 ресурс", "← Назад до карти"),
    "ru": ("Найти помощь", "Продовольственная помощь", "Почтовый индекс США (ZIP)", "1 ресурс", "← Назад к карте"),
}

RESULT_AREA = {
    "en": "ZIP 60074 · 10 mi",
    "es": "ZIP 60074 · 10 mi",
    "uk": "ZIP 60074 · 10 миль",
    "ru": "ZIP 60074 · 10 миль",
}

def assert_result_count(page, language):
    # Count/noun localization is independent from the new combined geography.
    expect(page.locator("#count")).to_have_text("1")
    expect(page.locator("#countNoun")).to_have_text(COPY[language][3].split(" ",1)[1])
    expect(page.locator("#areaLabel")).to_have_text(RESULT_AREA[language])
    expected=f"{COPY[language][3]} ({RESULT_AREA[language]})"
    expect(page.locator("#resultsLink")).to_have_text(expected)
    expect(page.locator("#resultsLink")).to_have_accessible_name(expected)


SUD_LABEL = {
    "en": "Substance use treatment", "es": "Tratamiento por consumo de sustancias",
    "uk": "Лікування розладів, пов’язаних із вживанням речовин",
    "ru": "Лечение расстройств, связанных с употреблением веществ",
}

NAV = {
    "en": ("Service directories", "Statistics"),
    "es": ("Directorios de servicios", "Estadísticas"),
    "uk": ("Довідники послуг", "Статистика"),
    "ru": ("Справочники услуг", "Статистика"),
}

ABOUT = {
    "en": ("About HelpMap", "without an account", "Favorites"),
    "es": ("Acerca de HelpMap", "sin una cuenta", "Favoritos"),
    "uk": ("Про HelpMap", "не потрібен обліковий запис", "Обране"),
    "ru": ("О HelpMap", "не нужен аккаунт", "Избранное"),
}

def assert_copy(page, language):
    find, food, label, _, _ = COPY[language]
    expect(page.locator("html")).to_have_attribute("lang", language)
    expect(page.locator("#findResources")).to_have_text(find)
    expect(page.locator("[data-type=food] .category-label")).to_have_text(food)
    labels = {
        "en": ("All categories", "All Resources", "Confirmed Free"),
        "es": ("Todas las categorías", "Todos los recursos", "Gratis confirmado"),
        "uk": ("Усі категорії", "Усі ресурси", "Підтверджено: безоплатно"),
        "ru": ("Все категории", "Все ресурсы", "Подтверждено: бесплатно"),
    }
    category_all, cost_all, cost_free = labels[language]
    note = {
        "en": "Cost not yet confirmed does not mean paid.",
        "es": "Un costo sin confirmar no significa que sea de pago.",
        "uk": "Непідтверджена вартість не означає, що послуга платна.",
        "ru": "Неподтверждённая стоимость не означает, что услуга платная.",
    }[language]
    expect(page.locator("#serviceFilterNote")).to_have_text(note)
    expect(page.locator('[data-service-cost="free"]')).to_have_attribute("aria-describedby","serviceFreeScope")
    scope = {
        "en": "Only listed services with confirmed free cost are included.",
        "es": "Solo se incluyen servicios cuya gratuidad está confirmada.",
        "uk": "Лише послуги, безоплатність яких підтверджено.",
        "ru": "Только услуги, бесплатность которых подтверждена.",
    }[language]
    expect(page.locator("#serviceFreeScope")).to_have_text(scope)
    assert page.locator(".hm-service-filter-chips button").evaluate_all("(buttons)=>buttons.length===2 && buttons.every(b=>b.scrollWidth<=b.clientWidth+1 && b.getBoundingClientRect().height>=44)")
    expect(page.locator('[data-type="all"] .category-label')).to_have_text(category_all)
    expect(page.locator('[data-service-cost="all"] [data-i18n="serviceFilterAll"]')).to_have_text(cost_all)
    expect(page.locator('[data-service-cost="free"] [data-i18n="serviceFilterFree"]')).to_have_text(cost_free)
    expect(page.locator("[data-type=food] .hm-category-count")).to_have_text("1")
    expect(page.locator("#search")).to_have_attribute("aria-label", label)
    expect(page.locator("#helpmapLanguage")).to_have_value(language)
    expect(page.locator("#languageName")).to_have_attribute("lang",language)
    expect(page.locator(f'[data-language-option="{language}"]')).to_have_attribute("aria-pressed","true")
    expect(page.locator(".category-btn[data-type=substance-use] .category-label")).to_have_text(SUD_LABEL[language])
    expect(page.locator("#footerStatistics")).to_have_text(NAV[language][1])

    about, mission, favorites = ABOUT[language]
    expect(page.locator("#aboutHelpMap")).to_have_text(about)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("chromium", "webkit"), default="chromium")
    parser.add_argument("--executable")
    parser.add_argument("--leaflet-cache", required=True, type=Path)
    parser.add_argument("--screenshots", type=Path)
    opts = parser.parse_args()
    if opts.screenshots:
        opts.screenshots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
        server, server_thread, base = start_local_app(Path(directory) / "i18n-fixture.db")
        try:
            launch = {"executable_path": opts.executable} if opts.executable else {}
            browser = getattr(pw, opts.engine).launch(**launch)
            config = {k: v for k, v in pw.devices["iPhone 14"].items() if k != "default_browser_type"}
            context = browser.new_context(**config, locale="en-US", reduced_motion="reduce")
            page = context.new_page()
            javascript_errors, searches = [], []
            page.on("pageerror", lambda exc: javascript_errors.append(str(exc)))
            page.on("request", lambda req: searches.append(req.url) if "/api/v2/resources/nearby?" in req.url else None)
            def cached_leaflet(route):
                filename = urlparse(route.request.url).path.rsplit("/", 1)[-1]
                local = opts.leaflet_cache / filename
                if local.is_file():
                    route.fulfill(path=local, content_type="text/css" if local.suffix == ".css" else "application/javascript", headers={"Access-Control-Allow-Origin":"*"})
                else:
                    route.abort()
            def zipcode(route):
                code = route.request.url.rsplit("/", 1)[-1]
                headers = {"Access-Control-Allow-Origin": "*"}
                if code != "60074":
                    route.fulfill(status=404, json={}, headers=headers)
                else:
                    route.fulfill(json={"places": [{"latitude": "42.115", "longitude": "-88.016"}]}, headers=headers)
            page.route("https://unpkg.com/**", cached_leaflet)
            page.route("https://api.zippopotam.us/us/**", zipcode)
            # Prevent external tile requests in deterministic fixture checks; the real map JS and API run.
            page.route("https://tiles.stadiamaps.com/**", lambda route: route.abort())
            page.goto(base + "/web/helpmap/index.html")
            assert_copy(page, "en")
            about = page.locator("#aboutHelpMap")
            expect(page.locator("#helpmapFavoritesLink")).to_have_count(0)
            expect(page.locator("#footerStatistics")).to_be_visible()
            expect(page.locator(".hm-coverage")).to_be_hidden()
            footer = page.locator("#helpmapFooter")
            y_before = footer.bounding_box()["y"]
            page.locator("#sidebarContent").evaluate("e => e.scrollTop = e.scrollHeight")
            assert abs(footer.bounding_box()["y"] - y_before) <= 1
            page.locator("#sidebarContent").evaluate("e => e.scrollTop = 0")
            about.focus()
            expect(about).to_be_focused()
            about.press("Enter")
            expect(page.locator("#helpmapFavoritesLink")).to_be_visible()
            for language in ("es","uk","ru","en"):
                page.locator("#helpmapLanguage").select_option(language)
                heading,mission,favorites=ABOUT[language]
                expect(page.locator("h1")).to_have_text(heading)
                expect(page.locator("[data-i18n=aboutHelpMapMission]")).to_contain_text(mission)
                expect(page.locator("#helpmapFavoritesLink")).to_have_text(favorites)
                expect(page.locator(".hm-related-pages a[href='/services']")).to_have_text(NAV[language][0])
                expect(page.locator("html")).to_have_attribute("lang",language)
            if opts.screenshots:
                page.screenshot(path=opts.screenshots / "chromium-iphone14-about-standalone.png", scale="css")
            page.locator("#aboutBack").focus()
            page.locator("#aboutBack").press("Enter")
            expect(page.locator("#aboutHelpMap")).to_be_visible()
            assert_copy(page,"en")
            if opts.screenshots:
                page.screenshot(path=opts.screenshots / "chromium-iphone14-about-map-return.png", scale="css")
            expect(page.locator("#resourceList")).to_contain_text("Choose a state")
            def choose_lang(language):
                page.locator("#languagePicker summary").click()
                page.locator(f'[data-language-option="{language}"]').click()
                expect(page.locator("#languagePicker")).not_to_have_attribute("open", "")
            # National flags must not render; each language retains its native name.
            page.locator("#languagePicker summary").focus()
            page.keyboard.press("Enter")
            expect(page.locator("#languagePicker .hm-language-options .hm-flag")).to_have_count(0)
            expect(page.locator("#languagePicker .hm-language-options button")).to_have_count(4)
            page.keyboard.press("Escape")
            expect(page.locator("#languagePicker summary")).to_be_focused()
            for language in ("es", "uk", "ru", "en"):
                choose_lang(language)
                assert_copy(page, language)
            if opts.screenshots:
                page.locator(".category-btn[data-type=substance-use]").scroll_into_view_if_needed()
                page.screenshot(path=opts.screenshots / "chromium-iphone14-substance-use-filter.png", animations="disabled", scale="css")
            assert not searches, "Changing language must not make a resource API request"
            page.locator("#zipSearchToggle").click()
            # Empty geography now selects nationwide; localize malformed ZIP errors.
            page.locator("#search").fill("6007")
            page.locator("#findResources").click()
            expect(page.locator("#searchHint")).to_contain_text("5-digit")
            choose_lang("es")
            expect(page.locator("#searchHint")).to_contain_text("5 dígitos")
            page.locator("[data-type=food]").click()
            page.locator("#search").fill("60074")
            page.locator("#findResources").click()
            expect(page.locator("#resourceList")).to_contain_text("Food QA Fixture")
            assert_result_count(page, "es")
            expect(page.locator("#searchHint")).to_contain_text("1 recurso")
            assert len(searches) == 1, searches
            for language in ("es", "uk", "ru", "en"):
                if language != "es":
                    choose_lang(language)
                assert_copy(page, language)
                assert_result_count(page, language)
                expect(page.locator(".resource-name")).to_have_text("Food QA Fixture")
                expect(page.locator("[data-type=food]")).to_have_attribute("aria-pressed", "true")
                if opts.screenshots:
                    page.locator(".sidebar").evaluate("(node) => { node.scrollTop = 0; }")
                    page.screenshot(path=opts.screenshots / f"{opts.engine}-iphone14-language-{language}-fixture.png",
                                    animations="disabled", scale="css")
            assert len(searches) == 1, "Switching languages re-sent the search"
            page.locator(".resource-item").click()
            expect(page.locator("#detailCard")).to_contain_text("Food QA Fixture")
            expect(page.locator(".detail-back")).to_have_text(COPY["en"][4])
            page.evaluate("HelpMapI18n.setLanguage('uk')")
            expect(page.locator(".detail-back")).to_have_text(COPY["uk"][4])
            expect(page.locator("#detailCard h2")).to_have_text("Food QA Fixture")
            page.keyboard.press("Escape")
            page.locator("#search").fill("00000")
            page.locator("#findResources").click()
            expect(page.locator("#searchHint")).to_contain_text("Поштовий індекс не знайдено")
            choose_lang("ru")
            expect(page.locator("#searchHint")).to_contain_text("Почтовый индекс не найден")
            page.reload()
            assert_copy(page, "ru")
            expect(page.locator("#resourceList")).to_contain_text("Выберите штат")
            assert not javascript_errors, javascript_errors
            # The category control still means every category when Free is selected.
            # Keep this at the end of the initial context so exact prior network
            # request counts and localization assertions stay intact.
            choose_lang("en")
            free_tab=page.locator('[data-service-cost="free"]')
            free_tab.scroll_into_view_if_needed()
            free_tab.click()
            expect(free_tab).to_have_attribute("aria-pressed","true")
            expect(page.locator('[data-service-cost="all"]')).to_have_attribute("aria-pressed","false")
            expect(page.locator('[data-type="all"] .category-label')).to_have_text("All categories")
            expect(page.locator('[data-service-cost="free"] [data-i18n="serviceFilterFree"]')).to_have_text("Confirmed Free")
            if opts.screenshots:
                page.locator("#serviceFilterHeading").evaluate("(e)=>e.scrollIntoView({block:'start'})")
                page.screenshot(path=opts.screenshots / f"{opts.engine}-iphone14-distinct-filter-labels-after.png",
                                animations="disabled",scale="css")
            assert not javascript_errors, javascript_errors
            context.close()
            context = browser.new_context(locale="es-MX")
            page = context.new_page()
            page.route("https://unpkg.com/**", cached_leaflet)
            page.route("https://tiles.stadiamaps.com/**", lambda route: route.abort())
            page.goto(base + "/web/helpmap/index.html")
            assert_copy(page, "en")
            # English initializes even on a Spanish-locale phone; explicit choice persists.
            page.locator("#languagePicker summary").click()
            page.locator('[data-language-option="es"]').click()
            page.reload()
            assert_copy(page, "es")
            context.close()
            browser.close()
            print(f"{opts.engine}: 4 languages, accessible labels, error/result retranslation, unchanged provider name, no API refetch, persistence, English default across browser locales passed")
        finally:
            server.should_exit=True
            server_thread.join(timeout=10)

if __name__ == "__main__":
    main()

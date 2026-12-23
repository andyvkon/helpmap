"""Targeted WCAG contrast and keyboard-focus spot checks, not a conformance audit."""
import argparse
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app


def rgb(css):
    values = [float(x) for x in re.findall(r"[\d.]+", css)]
    if len(values) == 3:
        values.append(1)
    if len(values) != 4:
        raise ValueError(css)
    return values


def over(css, backdrop):
    *colors, alpha = rgb(css)
    return [a * alpha + b * (1-alpha) for a, b in zip(colors, backdrop)]


def luminance(rgb_triplet):
    a = [v / 255 for v in rgb_triplet]
    b = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in a]
    return sum(w * v for w, v in zip((.2126, .7152, .0722), b))


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi+.05)/(lo+.05)


def style(locator, property_name, pseudo=None):
    return locator.evaluate("(e, [key, pseudo]) => getComputedStyle(e, pseudo).getPropertyValue(key)", [property_name, pseudo])


def run(args):
    args.evidence.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp) / "contrast.db")
        try:
            browser = pw.chromium.launch(executable_path=str(args.browser))
            for profile, viewport in (("iphone14", {"width": 390, "height": 844}),
                                      ("desktop", {"width": 1366, "height": 768})):
                device = dict(pw.devices["iPhone 14"]) if profile == "iphone14" else {}
                device.pop("default_browser_type", None)
                page = browser.new_page(**(device | {"viewport": viewport}), reduced_motion="reduce")
                def asset(route):
                    f = args.leaflet / urlparse(route.request.url).path.rsplit("/", 1)[-1]
                    route.fulfill(path=f, headers={"Access-Control-Allow-Origin":"*"}) if f.is_file() else route.abort()
                page.route("https://unpkg.com/**", asset)
                page.route("https://tiles.stadiamaps.com/**", lambda route: route.abort())
                page.route("https://api.zippopotam.us/us/**", lambda route: route.fulfill(
                    json={"places": [{"latitude": "42.104", "longitude": "-88.034"}]},
                    headers={"Access-Control-Allow-Origin": "*"}))
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(base + "/")
                # Conservative white substitution for uncontrolled light map detail.
                page.add_style_tag(content="#map {background:white!important}")
                field = page.locator("#search")
                sidebar = over(style(page.locator(".sidebar"), "background-color"), [255]*3)
                field_fill = over(style(field, "background-color"), sidebar)
                edge = over(style(field, "border-top-color"), field_fill)
                edge_ratio = min(contrast(edge, sidebar), contrast(edge, field_fill))
                placeholder = contrast(over(style(field, "color", "::placeholder"), field_fill), field_fill)
                page.keyboard.press("Tab")
                expect(page.locator("#skipToResults")).to_be_focused()
                page.keyboard.press("Enter")
                expect(page.locator("#resultsHeading")).to_be_focused()
                summary = page.locator("#advancedCategories summary")
                summary.focus()
                expect(summary).to_be_focused()
                assert summary.evaluate("e => e.matches(':focus-visible')")
                focus_width = style(summary, "outline-width")
                focus_bg = over(style(summary.locator(".."), "background-color"), sidebar)
                focus_ratio = contrast(over(style(summary, "outline-color"), focus_bg), focus_bg)
                page.screenshot(path=args.evidence/f"{profile}_{args.stage}_focus.png",scale="css")
                page.keyboard.press("Enter")
                expect(page.locator("#advancedCategories")).to_have_attribute("open", "")
                page.keyboard.press("Enter")
                field.fill("60074")
                page.locator("#findResources").click()
                expect(page.locator("#count")).to_have_text("7")
                page.locator(".resource-item").first.click()
                detail = page.locator("#detailCard")
                expect(detail).to_have_class(re.compile("active"))
                label = detail.locator(".detail-label").first
                detail_bg = over(style(detail, "background-color"), [255]*3)
                detail_ratio = contrast(over(style(label,"color"), detail_bg), detail_bg)
                page.screenshot(path=args.evidence/f"{profile}_{args.stage}_detail.png",scale="css")
                page.keyboard.press("Escape")
                expect(page.locator(".resource-item").first).to_be_focused()
                assert not errors, errors
                print(json.dumps({"profile":profile,"stage":args.stage,"search_boundary":round(edge_ratio,3),
                                  "search_placeholder":round(placeholder,3),"detail_label_on_light_map":round(detail_ratio,3),
                                  "summary_focus_px":focus_width,"summary_focus_contrast":round(focus_ratio,3),
                                  "skip_link_and_escape_return": True}),flush=True)
                if args.stage == "after":
                    assert min(placeholder, detail_ratio) >= 4.5
                    assert min(edge_ratio, focus_ratio) >= 3 and focus_width == "3px"
                page.close()
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--browser",type=Path,required=True)
    p.add_argument("--leaflet",type=Path,required=True)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--stage",choices=("before","after"),required=True)
    run(p.parse_args())

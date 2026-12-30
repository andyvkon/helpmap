"""Offline synthetic browser fixture (run via hosted Chromium/WebKit later)."""
import os,pathlib,argparse
from playwright.sync_api import sync_playwright,expect
ROOT=pathlib.Path(__file__).resolve().parents[1]/"web"
FEATURES=["favorite","share","google","apple","address","confirmed_hours"]
OUTCOMES=["Available","Fail","Protected","Unknown"]
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--engine",choices=("chromium","webkit"),default="chromium");ap.add_argument("--screenshot",type=pathlib.Path);args=ap.parse_args()
 rows=[]
 for i in range(1,61):
  private=i%10==0
  values=["Protected"]*6 if private else ["Fail" if i%3==0 else "Available","Available","Available","Available","Available","Unknown"]
  rows.append([None if private else i,"jobs" if i%2 else "legal","WITHHELD" if private else ("IL" if i%2 else "IN"),"draft",*values,*["POLICY_REASON"]*6])
 data={"schema_version":1,"revision":"a"*40,"sampled_utc":"2026-12-30T00:00:00Z","quick_check":"ok","mapped":len(rows),"columns":["public_resource_id","category","state","status",*FEATURES,*[x+"_reason" for x in FEATURES]],"counts":{f:{s:sum(r[i+4]==s for r in rows) for s in OUTCOMES} for i,f in enumerate(FEATURES)},"rows":rows}
 calls=[]
 with sync_playwright() as pw:
  browser=getattr(pw,args.engine).launch()
  ctx=browser.new_context(viewport={"width":390,"height":844},accept_downloads=True)
  def route(r):
   url=r.request.url
   if url=="https://staging.myhelpmap.com/api/v2/control-center/card-audit":
    assert r.request.method=="POST"
    calls.append(r.request.headers.get("x-helpmap-scoped-token"))
    return r.fulfill(json=data)
   if url.startswith("https://staging.myhelpmap.com/web/card-audit."):
    name=url.rsplit("/",1)[-1];return r.fulfill(path=ROOT/name)
   return r.abort()
  ctx.route("**/*",route);page=ctx.new_page();page.goto("https://staging.myhelpmap.com/web/card-audit.html")
  expect(page.locator("#result")).to_be_hidden()
  page.locator("#audit-token").fill("synthetic-owner-token")
  page.locator("#scan").click()
  expect(page.locator("#result")).to_be_visible();expect(page.locator("#audit-token")).to_have_value("")
  expect(page.locator("#shown")).to_have_text("60 of 60 mapped records")
  expect(page.locator("#rows tr")).to_have_count(50)
  page.locator("#next").click();expect(page.locator("#rows tr")).to_have_count(10);expect(page.locator("#next")).to_be_disabled()
  page.locator("#category").select_option("legal")
  expect(page.locator("#shown")).to_have_text("30 of 60 mapped records")
  page.locator("#feature").select_option("favorite");page.locator("#outcome").select_option("Fail")
  expect(page.locator("#rows tr .badge.Fail")).to_have_count(8)
  page.get_by_role("button",name="Resource ID").click()
  expect(page.locator("#rows tr").first.locator("td").first).to_have_text("6")
  page.get_by_role("button",name="Resource ID").click()
  expect(page.locator("#rows tr").first.locator("td").first).to_have_text("54")
  with page.expect_download() as downloaded:page.locator("#download").click()
  path=downloaded.value.path()
  text=path.read_text();assert "synthetic-owner-token" not in text and "POLICY_REASON" in text and len(text.splitlines())==9
  assert calls==["synthetic-owner-token"]
  assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
  if args.screenshot:args.screenshot.parent.mkdir(parents=True,exist_ok=True);page.screenshot(path=args.screenshot,scale="css",full_page=True)
  ctx.close();browser.close()
if __name__=="__main__":main()

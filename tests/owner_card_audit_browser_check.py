"""Offline synthetic browser fixture (run via hosted Chromium/WebKit later)."""
import os,pathlib,argparse,csv,io,copy
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect,Error
ROOT=pathlib.Path(__file__).resolve().parents[1]/"web"
FEATURES=["favorite","share","google","apple","address","confirmed_hours"]
OUTCOMES=["Available","Fail","Protected","Unknown"]
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--engine",choices=("chromium","webkit"),default="chromium");ap.add_argument("--screenshot",type=pathlib.Path);ap.add_argument("--executable-path");args=ap.parse_args()
 rows=[]
 for i in range(1,61):
  private=i%10==0
  values=["Protected"]*6 if private else ["Fail" if i%3==0 else "Available","Available","Available","Available","Available","Unknown"]
  reasons=["PROTECTED_OR_SENSITIVE"]*6 if private else ["PUBLIC_FAVORITE_POLICY_MISMATCH" if i%3==0 else "FAVORITE_POLICY_ALLOWED","PUBLIC_DETAIL_POLICY" if i==1 else "OFFICIAL_PROVIDER_POLICY","EXACT_PUBLIC_POLICY","EXACT_PUBLIC_POLICY","EXACT_PUBLIC_POLICY","NO_CONFIRMED_HOURS"]
  rows.append([None if private else i,"jobs" if i%2 else "legal","WITHHELD" if private else ("IL" if i%2 else "IN"),"published" if i==1 else "draft",*values,*reasons])
 data={"schema_version":1,"revision":"a"*40,"sampled_utc":"2026-12-30T00:00:00Z","quick_check":"ok","mapped":len(rows),"features":FEATURES,"columns":["public_resource_id","category","state","status",*FEATURES,*[x+"_reason" for x in FEATURES]],"counts":{f:{s:sum(r[i+4]==s for r in rows) for s in OUTCOMES} for i,f in enumerate(FEATURES)},"rows":rows}
 calls=[]; response_mode={"status":200,"delay":False}; pending=[]
 with sync_playwright() as pw:
  browser=getattr(pw,args.engine).launch(**({"executable_path":args.executable_path} if args.executable_path else {}))
  ctx=browser.new_context(viewport={"width":390,"height":844},accept_downloads=True)
  def route(r):
   url=r.request.url
   if url=="https://staging.myhelpmap.com/api/v2/control-center/card-audit":
    assert r.request.method=="POST"
    calls.append(r.request.headers.get("x-helpmap-scoped-token"))
    assert r.request.headers.get("referer") is None
    if response_mode["delay"]:
     pending.append(r);return
    if response_mode["status"]!=200:
     return r.fulfill(status=response_mode["status"],json={"detail":"SYNTHETIC_DENIED_RAW_SENTINEL"})
    return r.fulfill(json=data)
   if url.startswith("https://staging.myhelpmap.com/web/card-audit."):
    name=urlsplit(url).path.rsplit("/",1)[-1];return r.fulfill(path=ROOT/name)
   return r.abort()
  ctx.route("**/*",route);page=ctx.new_page();page.goto("https://staging.myhelpmap.com/web/card-audit.html")
  expect(page.locator("#result")).to_be_hidden()
  page.locator("#audit-token").fill("synthetic-owner-token")
  page.locator("#scan").click()
  expect(page.locator("#result")).to_be_visible();expect(page.locator("#audit-token")).to_have_value("")
  expect(page.locator("#shown")).to_have_text("60 of 60 mapped records")
  expect(page.locator("#rows tr")).to_have_count(50)
  expect(page.get_by_role("link",name="Open published resource 1 in a new tab")).to_have_attribute("href","/web/helpmap/resource.html?id=1")
  expect(page.locator("#rows a")).to_have_count(1)
  page.locator("#next").click();expect(page.locator("#rows tr")).to_have_count(10);expect(page.locator("#next")).to_be_disabled()
  page.locator("#category").select_option("legal")
  expect(page.locator("#shown")).to_have_text("30 of 60 mapped records")
  page.locator("#feature").select_option("favorite");page.locator("#outcome").select_option("Fail")
  expect(page.locator("#rows tr .badge.Fail")).to_have_count(8)
  page.locator("#reason").select_option("NO_CONFIRMED_HOURS")
  expect(page.locator("#rows tr")).to_have_count(0)
  page.locator("#reason").select_option("PUBLIC_FAVORITE_POLICY_MISMATCH")
  expect(page.locator("#rows tr .badge.Fail")).to_have_count(8)
  page.get_by_role("button",name="Resource ID").click()
  expect(page.locator("#rows tr").first.locator("td").first).to_have_text("6")
  page.get_by_role("button",name="Resource ID").click()
  expect(page.locator("#rows tr").first.locator("td").first).to_have_text("54")
  with page.expect_download() as downloaded:page.locator("#download").click()
  path=downloaded.value.path()
  text=path.read_text();assert "synthetic-owner-token" not in text and "PUBLIC_FAVORITE_POLICY_MISMATCH" in text and len(text.splitlines())==9
  reason=page.locator("#rows tr").first.get_by_role("button",name="Reasons")
  reason.click();expect(page.locator("#reason-dialog")).to_be_visible()
  expect(page.locator("#reason-list")).to_contain_text("Public favorite policy mismatch")
  page.locator("#reason-close").click();expect(page.locator("#reason-dialog")).to_be_hidden();expect(reason).to_be_focused()
  page.locator("#reason").select_option("")
  page.locator("#outcome").select_option("Protected")
  expect(page.locator("#rows tr")).to_have_count(6)
  expect(page.locator("#rows a")).to_have_count(0)
  # Withheld protected rows must not leak ID or state via the exported CSV.
  with page.expect_download() as protected_download:page.locator("#download").click()
  protected_text=protected_download.value.path().read_text()
  protected_rows=list(csv.DictReader(io.StringIO(protected_text)))
  assert len(protected_rows)==6 and all(r["public_resource_id"]=="" and r["state"]=="WITHHELD" and r["favorite"]=="Protected" for r in protected_rows)
  assert "synthetic-owner-token" not in protected_text
  page.locator("#issues").check();expect(page.locator("#outcome")).to_have_value("")
  page.locator("#review").select_option("published");expect(page.locator("#rows tr")).to_have_count(0)
  page.locator("#review").select_option("");page.locator("#issues").uncheck()
  assert calls==["synthetic-owner-token"]
  assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
  if args.screenshot:args.screenshot.parent.mkdir(parents=True,exist_ok=True);page.screenshot(path=args.screenshot,scale="css",full_page=True)
  page.locator("#clear").click();expect(page.locator("#result")).to_be_hidden();expect(page.locator("#rows tr")).to_have_count(0)
  expect(page.locator("#audit-token")).to_have_value("")
  original=copy.deepcopy(data)
  data["rows"][0][10]="SYNTHETIC_RAW_PROTECTED_FIELD"
  page.locator("#audit-token").fill("synthetic-owner-token");page.locator("#scan").click()
  expect(page.locator("#audit-status")).to_contain_text("safe format was not recognized")
  expect(page.locator("#result")).to_be_hidden()
  expect(page.locator("#rows tr")).to_have_count(0)
  assert calls==["synthetic-owner-token","synthetic-owner-token"]
  assert "SYNTHETIC_RAW_PROTECTED_FIELD" not in page.locator("body").inner_text()
  data.clear();data.update(original)
  def submit(value):
   page.locator("#audit-token").fill(value);page.locator("#scan").click();expect(page.locator("#audit-token")).to_have_value("")
  def no_snapshot():
   expect(page.locator("#result")).to_be_hidden();expect(page.locator("#rows tr")).to_have_count(0)
   expect(page.locator("#reason-list")).to_be_empty();expect(page.locator("#summary")).to_be_empty()
   assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
  # Successful owner scan followed by each authorization/cooldown failure.
  # Error-body sentinel must not appear (also no retained previous snapshot).
  for code in (401,403,429):
   response_mode["status"]=200;submit("synthetic-owner-token");expect(page.locator("#result")).to_be_visible()
   response_mode["status"]=code;submit("synthetic-denied-token");expect(page.locator("#scan")).to_be_enabled();no_snapshot()
   assert "SYNTHETIC_DENIED_RAW_SENTINEL" not in page.locator("body").inner_text()
   assert "synthetic-denied-token" not in page.locator("body").inner_text()
  # In-flight result after Clear is never allowed to reappear. This route
  # is deliberately held until after the user clears and aborts its fetch.
  response_mode.update(status=200,delay=True)
  with page.expect_request(lambda request:request.url.endswith("/api/v2/control-center/card-audit")):submit("synthetic-owner-token")
  for _ in range(100):
   if pending:break
   page.wait_for_timeout(10)
  assert len(pending)==1
  expect(page.locator("#clear")).to_be_enabled();page.locator("#clear").click();no_snapshot()
  try: pending.pop().fulfill(json=data)
  except Error: pass  # Browser may already have cancelled the synthetic request.
  expect(page.locator("#scan")).to_be_enabled();no_snapshot()
  response_mode["delay"]=False;submit("synthetic-owner-token");expect(page.locator("#result")).to_be_visible()
  page.evaluate("window.dispatchEvent(new Event('pagehide'))");no_snapshot()
  # No credential is transferred through URLs, browser storage or returned UI.
  assert page.url=="https://staging.myhelpmap.com/web/card-audit.html"
  assert set(calls)=={"synthetic-owner-token","synthetic-denied-token"}
  ctx.close();browser.close()
if __name__=="__main__":main()

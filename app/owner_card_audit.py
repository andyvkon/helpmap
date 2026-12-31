"""Owner-only Staging card policy audit. No record content/coordinates or DB writes.

Available = deterministic policy permits action, not real-device/browser QA.
Fail = current public proof but missing/invalid action, requires investigation.
Protected = deliberate visibility/identity/safety guard, not a bug.
Unknown = insufficient evidence or runtime-only data, never inferred as a pass.
"""
from __future__ import annotations
import collections, datetime, gzip, hashlib, json, pathlib, re, sqlite3, subprocess, threading, time, urllib.parse, unicodedata
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from app import db, staging_preview, staging_review_import
from app.nearby_resources import (
    DIRECTION_LOCATION_KINDS, SHAREABLE_CATEGORIES, FAVORITE_DRAFT_CATEGORIES,
    GUARDED_FAVORITE_CATEGORIES, LEGACY_EOIR_FAVORITE_SQL,
    guarded_direction_identity, public_legal_favorite_identity, confirmed_public_pads_elgin,
    _DIRECTION_PROTECTED,
)
from app.resource_categories import LABELS
from app.statistics import STATES_DC
from app.security import require_evidence_export_owner
from app.service_cost import service_cost

router=APIRouter()
OWNER_ORIGIN="https://staging.myhelpmap.com"
MIN_INTERVAL_SECONDS=30
LAST_STARTED=float("-inf")
MAX_ROWS=50_000
DEADLINE_SECONDS=35
BATCH=256
MAX_LEDGER_BYTES=262_144
MAX_LEDGER_ROWS=8
ROOT=pathlib.Path(__file__).resolve().parents[1]
MUTEX=threading.Lock()
A,F,P,U="Available","Fail","Protected","Unknown"
FEATURES=("favorite","share","google","apple","address","confirmed_hours")
PRIVATE_CATEGORIES={"shelter","domestic-violence","emergency-shelter"}
CLIENT_DRAFT_GUARDED={"childcare","benefits","disability","medical","free-clinics","medical-financial-assistance","health-insurance-enrollment","dental","veterans","transportation","legal"}
CLIENT_PROTECTED=re.compile(r"\b(?:confidential|undisclosed|withheld|safe house|domestic[- ]violence|shelter|battered|survivors?|private residence|home[- ]based|residential)\b",re.I)
PHONE=re.compile(r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}\b")
ADDRESS_NAME=re.compile(r"\b\d{1,6}\s+[^,]{1,45}\b(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way)\b",re.I)
CONTROL=re.compile(r"[<>\x00-\x1f]")
PROOF_STRINGS=("category","title","address","city","state","zip","source_name","source_url","source_record_id")
ADDRESS_BAD=re.compile(r"https?://|\bp\.?\s*o\.?\s*box\b",re.I)
HUD_SOURCE="HUD Multifamily Properties - Assisted"

def text(row,key):return str(row.get(key) or "").strip()
def lower_cat(row):return text(row,"category").lower()
def safe_id(row):return type(row.get("id")) is int and 1<=row["id"]<=2**53-1
def safe_url(value):
    try:
        if not isinstance(value,str) or not value.strip():return None
        v=value.strip()
        if re.search(r"[\x00-\x20]",v) or v.startswith("//") or (re.match(r"^[a-z][a-z0-9+.-]*:",v,re.I) and not re.match(r"^https?://",v,re.I)):return None
        u=urllib.parse.urlsplit(v if re.match(r"^https?://",v,re.I) else "https://"+v)
        if not u.hostname or u.scheme not in ("http","https") or u.username or u.password:return None
        _=u.port
        return u
    except ValueError:return None

def provider_share(row):
    try:
        if not re.match(r"^https://",text(row,"source_url"),re.I):return False
        u=safe_url(row.get("source_url"))
        if not u or u.scheme!="https" or u.port not in (None,443):return False
        host=u.hostname or ""
        return bool(re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+",host,re.I) and re.search("[a-z]",host.split(".")[-1],re.I)
                    and not re.search(r"(?:^|\.)(?:localhost|local|internal|invalid|test|example)$|(?:^|\.)myhelpmap\.com$",host,re.I))
    except ValueError:return False

def public_pads(row):
    return lower_cat(row)=="emergency-shelter" and confirmed_public_pads_elgin(row)

def private_like(row):
    return bool((lower_cat(row) in PRIVATE_CATEGORIES or CLIENT_PROTECTED.search(text(row,"title")+" "+text(row,"address"))) and not public_pads(row))

def proof_strings(row):
    return safe_id(row) and all(isinstance(row.get(k),str) and row[k].strip() for k in PROOF_STRINGS)

def navigation_shape(row):
    street,city,state,zipcode=(text(row,k) for k in ("address","city","state","zip"))
    city_valid=bool(city and len(city)<=80 and unicodedata.category(city[0]).startswith("L") and all(unicodedata.category(ch)[0] in ("L","M") or ch in " .'-" for ch in city))
    return bool(state.upper() in STATES_DC and re.fullmatch(r"[0-9]{5}(?:-[0-9]{4})?",zipcode) and
        re.match(r"^[0-9]{1,8}[a-z]?(?:-[0-9]{1,8}[a-z]?)?\s+\S",street,re.I) and len(street)<=200 and city_valid and
        not re.search(r"[\x00-\x1f\x7f<>@]",street) and not ADDRESS_BAD.search(street))

def legal_title_allowed(row):
    name=text(row,"title")
    return bool(0<len(name)<=150 and not re.search(r"[<>\x00-\x1f@]",name) and not PHONE.search(name) and not ADDRESS_NAME.search(name))

def favorite_backend(row,guarded,legacy_eoir):
    """Mirror shared favorites-map SQL and postfilter in same snapshot."""
    cat=lower_cat(row)
    if not safe_id(row) or not text(row,"title") or not text(row,"address"):return False
    if row["status"]=="published":return cat in SHAREABLE_CATEGORIES
    if row["status"]!="draft":return False
    if cat not in (FAVORITE_DRAFT_CATEGORIES|GUARDED_FAVORITE_CATEGORIES) and not legacy_eoir and cat!="disability":return False
    if cat in GUARDED_FAVORITE_CATEGORIES:
        guarded_fav=(cat!="legal" or public_legal_favorite_identity(row)) and guarded
        if not guarded_fav and not (cat=="legal" and legacy_eoir):return False
    return cat!="legal" or legal_title_allowed(row)

def favorite_client(row,nav,guarded,legacy_eoir):
    """Conservative deterministic client gate; no DOM/browser assertion."""
    cat=lower_cat(row).replace("_","-");draft=row["status"]=="draft"
    name=text(row,"title")
    source=text(row,"source_name");url=text(row,"source_url");sid=str(row.get("source_record_id") or "")
    eoir=(cat=="legal" and source in {"U.S. DOJ EOIR Recognized Organizations Roster","U.S. DOJ Executive Office for Immigration Review"} and
        re.fullmatch(r"https://www\.justice\.gov/eoir/media/1398081/dl\?inline(?:=|#page=[0-9]{1,4})",url) and
        re.fullmatch(r"(?:office|eoir):[0-9a-f]{24}",sid) and not re.search(r"\b(?:confidential|safe house|domestic violence|shelter|battered|survivors?)\b",name,re.I))
    strict_office=bool(draft and nav and guarded and (cat!="legal" or public_legal_favorite_identity(row)))
    shelter=bool(strict_office and public_pads(row))
    office=shelter or strict_office and cat in CLIENT_DRAFT_GUARDED
    if not safe_id(row) or not cat or row.get("status") not in ("draft","published") or (draft and cat not in FAVORITE_DRAFT_CATEGORIES and not eoir and not office):return False
    if cat=="shelter" or "domestic-violence" in cat or "shelter" in cat and not shelter:return False
    if not name or len(name.encode("utf-16-le",errors="surrogatepass"))//2>(150 if cat=="legal" else 512) or CONTROL.search(name):return False
    if len(name.encode("utf-16-le",errors="surrogatepass"))//2>150 and CLIENT_PROTECTED.search(name):return False
    if draft and cat=="legal" and CLIENT_PROTECTED.search(name) and not eoir:return False
    addr=text(row,"address")
    if len(addr)>3 and addr.lower() in name.lower():
        city=text(row,"city");u=safe_url(row.get("source_url"))
        official=bool(u and u.scheme=="https" and u.port in (None,443) and u.hostname in {"www.dhs.state.il.us","dhs.state.il.us","dhs.illinois.gov","www.dhs.illinois.gov"})
        label="Illinois DHS SNAP application office — "+city
        if not (draft and cat=="snap" and text(row,"state").upper()=="IL" and source=="Illinois Department of Human Services" and official and re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,59}",city) and name.lower()==(label+" ("+addr+")").lower()):return False
        name=label
    return not ((draft or len(name.encode("utf-16-le",errors="surrogatepass"))//2>150) and ("@" in name or PHONE.search(name) or ADDRESS_NAME.search(name)))

def ledger_explicitly_protected(ledger):
    """Inspect only actual joined source flags; never emit raw ledger content."""
    for item in ledger:
        try:
            raw=json.loads(item["raw_data"])
            if isinstance(raw,dict) and any(raw.get(k) for k in ("confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address")):
                return True
        except (TypeError,ValueError,KeyError):
            continue
    return False

def evaluate(row,guarded,legacy_eoir,ledger_unknown=False,ledger_protected=False):
    cat=lower_cat(row);draft=row["status"]=="draft";private=private_like(row) or ledger_protected
    published_public=not draft and cat in SHAREABLE_CATEGORIES and safe_id(row) and bool(text(row,"address"))
    direction_ok=bool(draft and guarded and 18<=row["lat"]<=72 and -180<=row["lng"]<=-60)
    exact=direction_ok and proof_strings(row)
    public=bool((published_public or exact) and not private and not ledger_unknown)
    hud=draft and cat=="affordable-housing" and text(row,"source_name")==HUD_SOURCE
    nav=public and navigation_shape(row)
    if private:
        nav_state=P;nav_reason="PROTECTED_OR_SENSITIVE"
    elif hud and not exact:
        nav_state=U;nav_reason="HUD_RUNTIME_LOOKUP_REQUIRED"
    elif nav:
        nav_state=A;nav_reason="EXACT_PUBLIC_POLICY"
    elif public:
        nav_state=F;nav_reason="PUBLIC_ADDRESS_FORMAT"
    elif ledger_unknown:
        nav_state=U;nav_reason="LEDGER_BOUND_OR_UNAVAILABLE"
    else:
        nav_state=P;nav_reason="PUBLIC_DIRECTION_PROOF_REQUIRED"
    backend=favorite_backend(row,guarded,legacy_eoir)
    client=favorite_client(row,nav,guarded,legacy_eoir)
    if private:favorite=P;fav_reason="PROTECTED_OR_SENSITIVE"
    elif ledger_unknown:favorite=U;fav_reason="LEDGER_BOUND_OR_UNAVAILABLE"
    elif backend and client:favorite=A;fav_reason="FAVORITE_POLICY_ALLOWED"
    elif public:favorite=F;fav_reason="PUBLIC_FAVORITE_POLICY_MISMATCH"
    elif backend!=client:favorite=U;fav_reason="FAVORITE_UNPROVEN_CLIENT_SERVER"
    else:favorite=P;fav_reason="PUBLIC_FAVORITE_PROOF_REQUIRED"
    if private:share=P;share_reason="PROTECTED_OR_SENSITIVE"
    elif ledger_unknown:share=U;share_reason="LEDGER_BOUND_OR_UNAVAILABLE"
    elif published_public:share=A;share_reason="PUBLIC_DETAIL_POLICY"
    elif nav and provider_share(row):share=A;share_reason="OFFICIAL_PROVIDER_POLICY"
    elif public:share=F;share_reason="PUBLIC_PROVIDER_OR_ADDRESS_INVALID"
    elif hud or ledger_unknown:share=U;share_reason=nav_reason
    else:share=P;share_reason="PUBLIC_DIRECTION_PROOF_REQUIRED"
    # Current resource APIs return text working_hours, but never the verified
    # structured operating_hours contract. Raw/weekly text is NOT confirmed.
    hours=P if private else U
    hours_reason="PROTECTED_OR_SENSITIVE" if private else "REPORTED_ONLY_NOT_CONFIRMED" if text(row,"working_hours") else "NO_CONFIRMED_HOURS"
    values=(favorite,share,nav_state,nav_state,nav_state,hours)
    reasons=(fav_reason,share_reason,nav_reason,nav_reason,nav_reason,hours_reason)
    # No raw fields. Expose a numeric identifier only for currently proven
    # public identity and valid public address; otherwise withhold row ID.
    state=text(row,"state").upper()
    state=state if state in STATES_DC and not private else "WITHHELD" if private else "UNKNOWN"
    category=cat if cat in LABELS else "OTHER"
    return [row["id"] if public and navigation_shape(row) else None,category,state,row["status"],*values,*reasons],backend,direction_ok

def revision():
    try:
        p=subprocess.run(["git","-c","safe.directory="+str(ROOT),"-C",str(ROOT),"rev-parse","HEAD"],capture_output=True,text=True,timeout=3,env={"PATH":"/usr/bin:/bin"})
        result=p.stdout.strip()
        if p.returncode or not re.fullmatch("[0-9a-f]{40}",result):raise ValueError()
        return result
    except (OSError,ValueError,subprocess.SubprocessError):raise HTTPException(503,"Audit revision unavailable") from None

def input_hashes():
    return tuple(hashlib.sha256((staging_preview.DATA/name).read_bytes()).hexdigest() for name in ("approved_draft_fingerprints.txt","withdrawn_draft_fingerprints.txt"))

LEGAL_FAMILIES=("EOIR_RECOGNIZED_NONPROFIT_ROSTER","LSC_PUBLIC_LEGAL_AID_DIRECTORY","REGIONAL_LEGAL_AID","OTHER_OR_UNKNOWN")
LEGAL_COSTS=("free","paid","copay","unknown")
LEGAL_STATUSES=("draft","published")
REGIONAL_LEGAL_SOURCES=frozenset({
    ("Legal Aid of West Virginia","https://legalaidwv.org/about-us/our-locations/"),
    ("Nevada Legal Services","https://nevadalegalservices.org/contact/"),
    ("Legal Aid Center of Southern Nevada","https://www.lacsn.org/what-we-do/direct-representation/immigration"),
})
def legal_family(row):
    """Exact source family only; not a claim of current provider fee or affiliation."""
    name,url=text(row,"source_name"),text(row,"source_url")
    if name in {"U.S. DOJ EOIR Recognized Organizations Roster","U.S. DOJ Executive Office for Immigration Review"} and re.fullmatch(r"https://www\.justice\.gov/eoir/media/1398081/dl\?inline(?:=|#page=[0-9]{1,4})?",url):
        return LEGAL_FAMILIES[0]
    if name=="Legal Services Corporation" and url=="https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json":
        return LEGAL_FAMILIES[1]
    if (name,url) in REGIONAL_LEGAL_SOURCES:return LEGAL_FAMILIES[2]
    return LEGAL_FAMILIES[3]

def scan(*,include_legal_summary=False):
    staging_review_import.staging_only()
    head=revision();before_files=input_hashes()
    approve=set((staging_preview.DATA/"approved_draft_fingerprints.txt").read_text().splitlines())
    deadline=time.monotonic()+DEADLINE_SECONDS
    uri=staging_review_import.STAGING_DB.resolve().as_uri()+"?mode=ro"
    conn=sqlite3.connect(uri,uri=True,timeout=3)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA query_only=ON");conn.execute("PRAGMA temp_store=MEMORY")
    conn.set_progress_handler(lambda: int(time.monotonic()>deadline),20_000)
    try:
        conn.execute("BEGIN")
        if conn.execute("PRAGMA quick_check(1)").fetchone()[0]!="ok":raise HTTPException(503,"Audit database quick check failed")
        guard=staging_preview.scope(conn)
        # Same visibility and mapped predicate as statistics, including every
        # mapped state/territory; canonical Free validation uses US/DC universe.
        where=f"{guard} AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180 AND (lat<>0 OR lng<>0)"
        total=conn.execute("SELECT COUNT(*) FROM grants WHERE "+where).fetchone()[0]
        if total>MAX_ROWS:raise HTTPException(503,"Audit population exceeds configured safe limit")
        fields="id,title,category,status,address,city,state,zip,lat,lng,source_name,source_url,source_record_id,working_hours"
        sql=f"""WITH visible AS MATERIALIZED(SELECT {fields}, CASE WHEN {LEGACY_EOIR_FAVORITE_SQL} THEN 1 ELSE 0 END legacy_eoir FROM grants WHERE {where})
            SELECT g.*,s.resource_id AS ledger_id,
              CASE WHEN length(s.raw_data)<={MAX_LEDGER_BYTES} THEN s.raw_data END AS raw_data
            FROM visible g LEFT JOIN resource_source_records s ON s.resource_id=g.id AND s.source_name=g.source_name
              AND s.source_record_id=g.source_record_id AND s.needs_review=1 ORDER BY g.id"""
        result=[];summaries={key:collections.Counter() for key in FEATURES}
        backend_counts=collections.Counter()
        free_counts=collections.Counter()
        legal_counts=collections.Counter()
        ledger_bound_count=0
        explicitly_protected_count=0
        cur=conn.execute(sql)
        row=None;ledger=[];ledger_unknown=False;current_id=None
        def finish(row,ledger,ledger_unknown):
            nonlocal result,ledger_bound_count,explicitly_protected_count
            if time.monotonic()>deadline:raise HTTPException(503,"Audit time limit exceeded")
            if not row:return
            # Exact shared current guard, with prejoined rows/approved file.
            # A bounded malformed/oversized ledger must not use an alternate
            # permissive path or masquerade as successful proof.
            if ledger_unknown:ledger_bound_count+=1
            guarded=bool(row["status"]=="draft" and not ledger_unknown and guarded_direction_identity(conn,row,ledger_rows=ledger,approved_fingerprints=approve))
            protected=ledger_explicitly_protected(ledger)
            if protected:explicitly_protected_count+=1
            item,backend,direction=evaluate(row,guarded,bool(row["legacy_eoir"]),ledger_unknown,protected)
            result.append(item)
            for key,value in zip(FEATURES,item[4:10]):summaries[key][value]+=1
            title=text(row,"title")
            backend_counts["title_over_150_codepoints"]+=len(title)>150
            backend_counts["title_over_150_utf16"]+=len(title.encode("utf-16-le",errors="surrogatepass"))//2>150
            backend_counts["title_over_512_utf16"]+=len(title.encode("utf-16-le",errors="surrogatepass"))//2>512
            backend_counts["rows"]+=1;backend_counts["backend_favorites_map_allowed"]+=bool(backend)
            backend_counts["backend_directions_200"]+=bool(direction);backend_counts["backend_directions_404"]+=bool(row["status"]=="draft" and not direction);backend_counts["published_rows"]+=bool(row["status"]=="published")
            cost=service_cost(*(row[k] for k in ("category","title","state","source_name","source_url","source_record_id")))
            if include_legal_summary and lower_cat(row)=="legal":
                # Fixed enums only. No name/title/URL, record identity, or raw ledger.
                if cost not in LEGAL_COSTS or row["status"] not in LEGAL_STATUSES:
                    raise HTTPException(503,"Legal summary contract mismatch")
                legal_counts[(legal_family(row),row["status"],cost)]+=1
            if text(row,"state").upper() in STATES_DC and cost=="free":
                free_counts["rows"]+=1;free_counts["backend_favorites_map_allowed"]+=bool(backend)
                free_counts["backend_directions_200"]+=bool(direction);free_counts["backend_directions_404"]+=bool(row["status"]=="draft" and not direction);free_counts["published_rows"]+=bool(row["status"]=="published")
        while batch:=cur.fetchmany(BATCH):
            for value in batch:
                rid=value["id"]
                if current_id!=rid:
                    finish(row,ledger,ledger_unknown)
                    current_id=rid;row={k:value[k] for k in value.keys() if k not in ("ledger_id","raw_data")}
                    ledger=[];ledger_unknown=False
                if value["ledger_id"] is not None:
                    if value["raw_data"] is None or len(ledger)>=MAX_LEDGER_ROWS:ledger_unknown=True
                    else:ledger.append({"raw_data":value["raw_data"]})
        finish(row,ledger,ledger_unknown)
        if len(result)!=total:raise HTTPException(503,"Audit population reconciliation failed")
        if revision()!=head or input_hashes()!=before_files:raise HTTPException(503,"Audit code or scope changed during scan")
        snapshot={"schema_version":1,"revision":head,"sampled_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "basis":"Read-only snapshot; deterministic policy assessment, not browser DOM or external navigation verification",
                "quick_check":"ok","mapped":total,"features":list(FEATURES),"counts":{k:{s:v.get(s,0) for s in (A,F,P,U)} for k,v in summaries.items()},
                "backend_crosscheck":dict(backend_counts),"free_backend_crosscheck":dict(free_counts),"ledger_bound_unknown_rows":ledger_bound_count,"explicitly_protected_ledger_rows":explicitly_protected_count,"rows":result,
                "columns":["public_resource_id","category","state","status",*FEATURES,*[k+"_reason" for k in FEATURES]]}
        if include_legal_summary:
            snapshot["legal_summary"]=[{"family":f,"status":s,"cost":c,"count":legal_counts[(f,s,c)]}
                for f in LEGAL_FAMILIES for s in LEGAL_STATUSES for c in LEGAL_COSTS]
        return snapshot
    except sqlite3.Error:raise HTTPException(503,"Audit snapshot unavailable") from None
    finally:conn.close()

@router.post("/v2/control-center/card-audit",dependencies=[Depends(require_evidence_export_owner)])
def owner_card_audit(request:Request,response:Response):
    global LAST_STARTED
    response.headers["Cache-Control"]="no-store";response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Vary"]="Accept-Encoding"
    staging_review_import.staging_only()
    # Origin is a browser CSRF boundary, not an authentication credential.
    # Only this Staging owner page can request a scan, not cross-site embeds.
    if request.headers.getlist("origin") != [OWNER_ORIGIN] or request.headers.getlist("sec-fetch-site") not in ([],["same-origin"]):
        raise HTTPException(403,"Same-origin Staging audit request required")
    if not MUTEX.acquire(blocking=False):raise HTTPException(429,"An owner audit is already running",headers={"Retry-After":"30"})
    try:
        now=time.monotonic()
        if now-LAST_STARTED<MIN_INTERVAL_SECONDS:
            raise HTTPException(429,"Audit cooldown active",headers={"Retry-After":str(max(1,int(MIN_INTERVAL_SECONDS-(now-LAST_STARTED))+1))})
        LAST_STARTED=now
        result=scan()
        # Owner browser pays for one full compact snapshot, then all filtering
        # and pagination are local. Compress only negotiated response; no disk.
        accepts_gzip=any(x.split(";",1)[0].strip().lower()=="gzip" and
                         not re.search(r";\s*q=0(?:\.0*)?(?:\s*;|\s*$)",x,re.I)
                         for x in request.headers.get("accept-encoding","").split(","))
        if accepts_gzip:
            payload=gzip.compress(json.dumps(result,separators=(",",":")).encode(),compresslevel=1)
            return Response(payload,media_type="application/json",headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer","Vary":"Accept-Encoding","Content-Encoding":"gzip"})
        return result
    finally:MUTEX.release()

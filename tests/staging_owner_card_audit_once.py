"""One-shot aggregate-only owner-card policy scan in existing Staging deploy context.

No owner/admin credential is read, no public HTTP route is invoked, no raw row is
written/logged. The same audited read-only snapshot function is called directly.
"""
import collections,hashlib,importlib.abc,importlib.util,json,os,pathlib,pwd,re,resource,secrets,subprocess,sys,time
APP=pathlib.Path("/srv/helpmap-staging/app")
DATA=pathlib.Path("/srv/helpmap-staging/data/data.db")
SCRIPT="tests/staging_owner_card_audit_once.py"
LIMIT_AS=384*1024*1024
MAX_MAPPED=50_000
FEATURES=("favorite","share","google","apple","address","confirmed_hours")
OUTCOMES=("Available","Fail","Protected","Unknown")
BACKEND_FIELDS=("rows","backend_favorites_map_allowed","backend_directions_200","backend_directions_404","published_rows")
TRACKED=(SCRIPT,"app/__init__.py","app/owner_card_audit.py","app/nearby_resources.py","app/staging_preview.py",
         "app/staging_review_import.py","app/db.py","app/security.py","app/service_cost.py",
         "app/resource_categories.py","app/statistics.py","app/staging_approved_feeds.py",
         "app/historical_public_intake_directions.py")
GIT_ENV={"PATH":"/usr/bin:/bin","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_OPTIONAL_LOCKS":"0"}
class AuditError(Exception):
    def __init__(self,code):self.code=code

def require(test,code="AUDIT_CONTRACT"):
    if not test:raise AuditError(code)

def git(*args):
    result=subprocess.run(["/usr/bin/git","-c","safe.directory="+str(APP),"-C",str(APP),*args],capture_output=True,timeout=5,env=GIT_ENV,check=False)
    require(result.returncode==0,"GIT_REVISION_UNAVAILABLE")
    return result.stdout

def current_revision():
    sha=git("rev-parse","HEAD").decode("ascii").strip()
    require(re.fullmatch("[a-f0-9]{40}",sha) is not None,"GIT_REVISION_UNAVAILABLE")
    return sha

def verify_context(expected):
    require(re.fullmatch("[a-f0-9]{40}",expected) is not None,"BAD_EXPECTED_REVISION")
    require(os.geteuid()!=0 and pwd.getpwuid(os.geteuid()).pw_name=="helpmap-deploy","NOT_STAGING_DEPLOY_USER")
    require(pathlib.Path.cwd().resolve()==APP and APP.resolve()==APP and pathlib.Path(__file__).resolve()==APP/SCRIPT,"NOT_EXACT_STAGING_PATH")
    require((APP/".git").is_dir() and not (APP/".git").is_symlink() and git("rev-parse","--absolute-git-dir").decode().strip()==str(APP/".git"),"NOT_EXACT_STAGING_REPOSITORY")
    venv=APP/".venv"
    require(venv.is_dir() and not venv.is_symlink() and venv.resolve()==venv and (venv/"bin").is_dir() and (venv/"bin").resolve()==venv/"bin" and pathlib.Path(sys.prefix).resolve()==venv and sys.prefix!=sys.base_prefix and pathlib.Path(sys.executable).parent==venv/"bin","NOT_STAGING_VENV")
    require(sys.flags.isolated and sys.dont_write_bytecode,"INTERPRETER_NOT_ISOLATED")
    require(DATA.is_file() and not DATA.is_symlink() and DATA.resolve()==DATA and (APP/"data/data.db").is_symlink() and (APP/"data/data.db").resolve()==DATA,"STAGING_DB_PATH_MISMATCH")
    require(current_revision()==expected,"REVISION_CHANGED")
    return verify_tracked(expected)

def verify_tracked(expected):
    # Only fixed reviewed code files, no .env/credentials, no external git ops.
    raw=git("ls-tree","-z",expected,"--",*TRACKED)
    entries={}
    for line in raw.split(b"\0"):
        if not line:continue
        left,path=line.split(b"\t",1);mode,kind,sha=left.decode("ascii").split()
        path=path.decode("ascii")
        require(path in TRACKED and mode in ("100644","100755") and kind=="blob" and re.fullmatch("[a-f0-9]{40}",sha) is not None and path not in entries,"TRACKED_CODE_CONTRACT")
        entries[path]=sha
    require(set(entries)==set(TRACKED),"TRACKED_CODE_MISSING")
    source_bytes={}
    for path,expected_blob in entries.items():
        file=APP/path
        require(file.resolve()==file and file.is_file() and file.stat().st_size<=2_000_000,"TRACKED_CODE_PATH_MISMATCH")
        data=file.read_bytes()
        blob=hashlib.sha1(b"blob "+str(len(data)).encode("ascii")+b"\0"+data,usedforsecurity=False).hexdigest()
        require(blob==expected_blob,"TRACKED_CODE_MISMATCH")
        if path.startswith("app/"):source_bytes[path]=data
    return source_bytes

class PinnedAppLoader(importlib.abc.MetaPathFinder,importlib.abc.Loader):
    """Compile the verified in-memory app bytes; never trust stale app pycache."""
    def __init__(self,sources):self.sources=sources
    @staticmethod
    def relative(name):
        return "app/__init__.py" if name=="app" else name.replace(".","/")+".py"
    def find_spec(self,fullname,path=None,target=None):
        if fullname!="app" and not fullname.startswith("app."):return None
        rel=self.relative(fullname)
        require(rel in self.sources,"UNREVIEWED_APP_IMPORT")
        return importlib.util.spec_from_file_location(fullname,APP/rel,loader=self,submodule_search_locations=[str(APP/"app")] if fullname=="app" else None)
    def create_module(self,spec):return None
    def exec_module(self,module):
        rel=self.relative(module.__name__)
        exec(compile(self.sources[rel],str(APP/rel),"exec"),module.__dict__)

def n(value,max_value=MAX_MAPPED):
    require(type(value) is int and 0<=value<=max_value)
    return value

def backend_counts(value,expected_rows=None):
    # Empty mapping is valid only for zero count (e.g. no Free rows).
    require(isinstance(value,dict) and set(value)<=set(BACKEND_FIELDS))
    total=n(value.get("rows",0))
    if total:require(set(value)==set(BACKEND_FIELDS))
    out={key:n(value.get(key,0),total) for key in BACKEND_FIELDS}
    if expected_rows is not None:require(total==expected_rows)
    require(out["backend_directions_200"]+out["backend_directions_404"]+out["published_rows"]==total)
    return out

def aggregate(snapshot,expected):
    require(re.fullmatch("[a-f0-9]{40}",expected) is not None)
    require(isinstance(snapshot,dict) and snapshot.get("schema_version")==1 and snapshot.get("revision")==expected and snapshot.get("quick_check")=="ok")
    mapped=n(snapshot.get("mapped"))
    require(isinstance(snapshot.get("rows"),list) and len(snapshot["rows"])==mapped)
    values=snapshot.get("counts")
    require(isinstance(values,dict) and set(values)==set(FEATURES))
    output={}
    for feature in FEATURES:
        counts=values[feature]
        require(isinstance(counts,dict) and set(counts)==set(OUTCOMES))
        output[feature]={key:n(counts[key],mapped) for key in OUTCOMES}
        require(sum(output[feature].values())==mapped)
    backend=backend_counts(snapshot.get("backend_crosscheck"),mapped)
    free=backend_counts(snapshot.get("free_backend_crosscheck"))
    require(free["rows"]<=mapped and all(free[key]<=backend[key] for key in BACKEND_FIELDS))
    bound=n(snapshot.get("ledger_bound_unknown_rows"),mapped)
    protected=n(snapshot.get("explicitly_protected_ledger_rows"),mapped)
    require(all(protected<=output[f]["Protected"] for f in FEATURES))
    # All aggregate labels are constants; never copy row bodies, source values,
    # arbitrary exception strings, paths, IDs, sample timestamps, or metadata.
    return {"status":"COMPLETE_AGGREGATE_ONLY","revision":expected,"mapped":mapped,
            "quick_check":"ok","policy_basis":"DETERMINISTIC_POLICY_NOT_DOM_NOT_ACTUAL_USER_BROWSER",
            "counts":output,"backend_crosscheck":backend,"free_backend_crosscheck":free,
            "ledger_bound_unknown_rows":bound,"explicitly_protected_ledger_rows":protected,
            "backend_counters_complete":bound==0,"owner_rows_emitted":False}

# Fixed enums from app/owner_card_audit.py and canonical resource_categories.
# Do not copy state, ID, source names, or arbitrary reason labels from rows.
CATEGORIES=frozenset("""food shelter medical free-clinics medical-financial-assistance health-insurance-enrollment legal jobs clothing wic emergency-shelter affordable-housing rental-assistance mental-health substance-use dental refugee childcare snap utility transportation education financial tax-preparation veterans disability domestic-violence benefits OTHER""".split())
REASON_CONTRACT={
    "favorite":{
        "Available":{"FAVORITE_POLICY_ALLOWED"},
        "Fail":{"PUBLIC_FAVORITE_POLICY_MISMATCH"},
        "Protected":{"PROTECTED_OR_SENSITIVE","PUBLIC_FAVORITE_PROOF_REQUIRED"},
        "Unknown":{"LEDGER_BOUND_OR_UNAVAILABLE","FAVORITE_UNPROVEN_CLIENT_SERVER"}},
    "share":{
        "Available":{"PUBLIC_DETAIL_POLICY","OFFICIAL_PROVIDER_POLICY"},
        "Fail":{"PUBLIC_PROVIDER_OR_ADDRESS_INVALID"},
        "Protected":{"PROTECTED_OR_SENSITIVE","PUBLIC_DIRECTION_PROOF_REQUIRED"},
        "Unknown":{"LEDGER_BOUND_OR_UNAVAILABLE","HUD_RUNTIME_LOOKUP_REQUIRED"}},
    "navigation":{
        "Available":{"EXACT_PUBLIC_POLICY"},
        "Fail":{"PUBLIC_ADDRESS_FORMAT"},
        "Protected":{"PROTECTED_OR_SENSITIVE","PUBLIC_DIRECTION_PROOF_REQUIRED"},
        "Unknown":{"LEDGER_BOUND_OR_UNAVAILABLE","HUD_RUNTIME_LOOKUP_REQUIRED"}},
    "confirmed_hours":{
        "Available":set(),"Fail":set(),"Protected":{"PROTECTED_OR_SENSITIVE"},
        "Unknown":{"REPORTED_ONLY_NOT_CONFIRMED","NO_CONFIRMED_HOURS"}},
}
def policy_reasons(snapshot,summary):
    """Aggregate exact existing deterministic reason codes; no row or ID output.

    Google/Apple/address use identical predicates, so aggregate once and reconcile
    all three. Category-level counts are limited to Fail/Unknown for actionable
    categories; no state, confidential/protected category, or source grouping.
    Small category cells are combined (threshold five) to avoid singling out
    rare resources. Totals retain all rows.
    """
    selected=(("favorite",4,10),("share",5,11),("navigation",6,12),("confirmed_hours",9,15))
    all_reasons={key:collections.Counter() for key,_,_ in selected}
    grouped=collections.Counter()
    for row in snapshot["rows"]:
        require(type(row) is list and len(row)==16,"REASON_ROW_SHAPE")
        cat,status=row[1],row[3]
        require(type(cat) is str and cat in CATEGORIES and status in ("draft","published"),"REASON_ROW_CONTRACT")
        require(row[6]==row[7]==row[8] and row[12]==row[13]==row[14],"NAV_REASON_MISMATCH")
        for key,vi,ri in selected:
            outcome,reason=row[vi],row[ri]
            require(type(outcome) is str and outcome in OUTCOMES and type(reason) is str and reason in REASON_CONTRACT[key][outcome],"REASON_ENUM_CONTRACT")
            all_reasons[key][(outcome,reason)]+=1
            # Do not group Protected rows, nor repeat huge hours-only category
            # distribution (global confirmed-hours reason split is enough).
            if outcome in ("Fail","Unknown") and key!="confirmed_hours":
                grouped[(key,outcome,reason,status,cat)]+=1
    for key,_,_ in selected:
        comparable=("google","apple","address") if key=="navigation" else (key,)
        for feature in comparable:
            for outcome in OUTCOMES:
                require(sum(v for (o,_),v in all_reasons[key].items() if o==outcome)==summary["counts"][feature][outcome],"REASON_COUNT_MISMATCH")
    categories=collections.Counter()
    for (key,outcome,reason,status,cat),count in grouped.items():
        categories[(key,outcome,reason,status,cat if count>=5 else "SMALL_CELLS")]+=count
    # Output bounded despite malicious rows. No arbitrary keys, all validated.
    require(len(categories)<=400,"REASON_OUTPUT_BOUND")
    return {"schema":1,"basis":"EXISTING_POLICY_REASON_CODES_NOT_DOM",
        "reasons":{k:[{"outcome":o,"reason":r,"count":v} for (o,r),v in sorted(c.items())] for k,c in all_reasons.items()},
        "actionable_categories":[{"feature":k,"outcome":o,"reason":r,"status":s,"category":cat,"count":v} for (k,o,r,s,cat),v in sorted(categories.items())],
        "navigation_features":["google","apple","address"],"small_category_threshold":5,
        "source_or_state_or_ids_emitted":False}

LEGAL_FAMILIES=("EOIR_RECOGNIZED_NONPROFIT_ROSTER","LSC_PUBLIC_LEGAL_AID_DIRECTORY","REGIONAL_LEGAL_AID","OTHER_OR_UNKNOWN")
LEGAL_COSTS=("free","paid","copay","unknown")
LEGAL_STATUSES=("draft","published")
def legal_breakdown(snapshot):
    """Validate fixed 4 x 2 x 4 source-family/status/cost aggregate, never raw."""
    rows=snapshot.get("legal_summary")
    require(type(rows) is list and len(rows)==32,"LEGAL_SUMMARY_CONTRACT")
    mapped=n(snapshot.get("mapped"))
    received={}
    for cell in rows:
        require(type(cell) is dict and set(cell)=={"family","status","cost","count"},"LEGAL_SUMMARY_CONTRACT")
        f,s,c=cell["family"],cell["status"],cell["cost"]
        require(type(f) is str and f in LEGAL_FAMILIES and type(s) is str and s in LEGAL_STATUSES and type(c) is str and c in LEGAL_COSTS,"LEGAL_SUMMARY_ENUM")
        require((f,s,c) not in received,"LEGAL_SUMMARY_DUPLICATE")
        received[(f,s,c)]=n(cell["count"],mapped)
    total=sum(received.values())
    require(total==sum(r[1]=="legal" for r in snapshot["rows"]),"LEGAL_SUMMARY_RECONCILIATION")
    return {"mapped_legal":total,
            "by_family_status_cost":[{"family":f,"status":s,"cost":c,"count":received[(f,s,c)]} for f in LEGAL_FAMILIES for s in LEGAL_STATUSES for c in LEGAL_COSTS],
            "cost_basis":"CURRENT_EXACT_SERVICE_COST_POLICY_NOT_INDEPENDENT_FEE_VERIFICATION",
            "commercial_only":{"assessment":"NOT_SUPPORTED_BY_CURRENT_STRUCTURED_SCHEMA","proven_count":None},
            "unknown_is_not_commercial":True,"raw_identifiers_emitted":False}

def apply_limits():
    soft,hard=resource.getrlimit(resource.RLIMIT_AS)
    cap=LIMIT_AS if hard==resource.RLIM_INFINITY else min(hard,LIMIT_AS)
    if soft!=resource.RLIM_INFINITY:cap=min(cap,soft)
    resource.setrlimit(resource.RLIMIT_AS,(cap,hard))
    # Existing shell timeout is authoritative; no background processes.

def main():
    require(len(sys.argv)==4 and sys.argv[1:3]==["--staging-check-only","--expected-head"],"BAD_ARGUMENTS")
    expected=sys.argv[3];sources=verify_context(expected)
    apply_limits()
    # app.security requires a value at import. Generate a throwaway process-
    # local value, never read/reuse actual owner token or service environment.
    os.environ["ADMIN_TOKEN"]=secrets.token_urlsafe(48)
    require(not any(k=="app" or k.startswith("app.") for k in sys.modules),"UNEXPECTED_APP_PREIMPORT")
    sys.meta_path.insert(0,PinnedAppLoader(sources))
    from app import owner_card_audit
    start=time.monotonic()
    snapshot=owner_card_audit.scan(include_legal_summary=True)
    summary=aggregate(snapshot,expected)
    summary["policy_reasons"]=policy_reasons(snapshot,summary)
    summary["legal_breakdown"]=legal_breakdown(snapshot)
    del snapshot
    require(current_revision()==expected,"REVISION_CHANGED")
    verify_tracked(expected)
    summary["elapsed_ms"]=round((time.monotonic()-start)*1000)
    summary["process_max_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(summary,separators=(",",":")))
if __name__=="__main__":
    try:main()
    except AuditError as e:
        print(json.dumps({"status":"INCOMPLETE","reason":e.code,"owner_rows_emitted":False},separators=(",",":")));sys.exit(2)
    except (Exception,MemoryError):
        # No exception trace, provider detail, filesystem or token in CI logs.
        print('{"status":"INCOMPLETE","reason":"READ_ONLY_SCAN_UNAVAILABLE","owner_rows_emitted":false}');sys.exit(2)

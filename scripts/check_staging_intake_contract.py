#!/usr/bin/env python3
"""Compare staging intake contract to source ASTs, without importing/executing them."""
import argparse
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read_tree(path):
    return ast.parse(Path(path).read_text(encoding="utf-8"))

def assigned(tree, name):
    nodes = [n.value for n in tree.body if isinstance(n, ast.Assign)
             and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
             and n.targets[0].id == name]
    if len(nodes) != 1:
        raise ValueError(f"missing or ambiguous {name} declaration")
    return nodes[0]

def literal(tree, name):
    return ast.literal_eval(assigned(tree, name))

def function(tree, name):
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(nodes) != 1:
        raise ValueError(f"missing or ambiguous {name} function")
    return nodes[0]

def guard_rejects(fn, expression, rejection):
    """Require both target condition and explicit rejection (not merely comments)."""
    wanted = ast.dump(ast.parse(expression, mode="eval").body)
    reject = ast.dump(ast.parse(rejection).body[0])
    return any(isinstance(n, ast.If) and ast.dump(n.test) == wanted
               and any(ast.dump(statement) == reject for statement in n.body)
               for n in ast.walk(fn))

def api_medical(fn):
    nodes = [n.value for n in ast.walk(fn) if isinstance(n, ast.Assign)
             and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
             and n.targets[0].id == "medical_kinds"]
    if len(nodes) != 1:
        raise ValueError("missing/ambiguous API medical kind mapping")
    return ast.literal_eval(nodes[0])

def worker_categories(tree, medical):
    """Recognize only the known literal/frozenset/union declarations, no eval."""
    categories = None
    for n in tree.body:
        if not isinstance(n, ast.Assign) or len(n.targets) != 1 or not isinstance(n.targets[0],ast.Name) or n.targets[0].id != "CATEGORIES":
            continue
        v = n.value
        if categories is None:
            if not (isinstance(v, ast.Call) and isinstance(v.func, ast.Name)
                    and v.func.id == "frozenset" and len(v.args) == 1 and not v.keywords):
                raise ValueError("unrecognized worker CATEGORIES initializer")
            arg = v.args[0]
            if not (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute)
                    and arg.func.attr == "split" and not arg.args and not arg.keywords
                    and isinstance(arg.func.value, ast.Constant) and isinstance(arg.func.value.value,str)):
                raise ValueError("unrecognized worker literal category list")
            values = arg.func.value.value.split()
            if len(values) != len(set(values)):
                raise ValueError("duplicate worker category")
            categories = set(values)
        else:
            if ast.dump(v) != ast.dump(ast.parse("CATEGORIES.union(MEDICAL_KINDS)",mode="eval").body):
                raise ValueError("unrecognized worker category update")
            categories.update(medical)
    if categories is None:
        raise ValueError("missing worker CATEGORIES")
    return categories

def check(manifest, app_dir, worker=None):
    c = json.loads(Path(manifest).read_text(encoding="utf-8"))
    errors=[]
    def expect(ok,msg):
        if not ok: errors.append(msg)
    if c["contract_version"] != 1 or c["scope"] != "staging-only":
        raise ValueError("unsupported contract version/scope")
    if c["queue_optional_hours_enabled"] is not False:
        raise ValueError("v1 explicitly disables worker optional hours")
    api=read_tree(Path(app_dir)/"staging_review_import.py")
    tax=read_tree(Path(app_dir)/"resource_categories.py")
    labels=literal(tax,"LABELS")
    protected=set(c["api_protected_categories"])
    expected=set(c["queue_categories"])
    medical=c["medical_public_kinds"]
    expect(len(expected)==len(c["queue_categories"]),"duplicate contract category")
    expect(expected <= set(labels)-protected,"contract includes unsupported or protected API category")
    expect((set(labels)-protected)-expected==set(c["api_queue_exclusions"]),"unreviewed API taxonomy/queue exclusion drift")
    expect(len(c["queue_fields"])==len(set(c["queue_fields"])),"duplicate contract field")
    expect(list(literal(api,"FIELDS"))==c["queue_fields"],"API base CSV header drift")
    expect(literal(api,"PENDING")==c["pending_status"],"API pending status drift")
    expect(set(literal(api,"REQUIRED"))<=set(c["queue_fields"]),"API requires header missing from worker")
    fn=function(api,"validate")
    expect(api_medical(fn)==medical,"API medical kind mapping drift")
    expect(guard_rejects(fn,'r["preview_review"] != PENDING','return "hold or unapproved review status"'),"API pending rejection guard drift")
    expect(set(medical)<=expected,"API medical category not enabled by contract")
    expect(guard_rejects(fn, 'r["category"] not in LABELS or r["category"] in {"domestic-violence", "shelter"}',
                        'return "unsupported or protected category"') and protected=={"domestic-violence","shelter"},
           "API protected category guard drift")
    expect(guard_rejects(fn, 'r["category"] in medical_kinds and r["location_kind"] != medical_kinds[r["category"]]',
                        'return "public medical access location not established"'),"API medical kind rejection guard drift")
    expect(guard_rejects(fn, 'r["category"] == "emergency-shelter" and r["location_kind"] != "public_shelter_intake"',
                        'return "public intake not established"'),"API public shelter guard drift")
    optional=[]
    if any(isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="HOURS_FIELDS" for t in n.targets) for n in api.body):
        optional=list(literal(api,"HOURS_FIELDS"))
        expect(optional==c["optional_hours_fields"],"API optional hours header drift")
    expect(not set(c["queue_fields"]) & set(c["optional_hours_fields"]),"optional hours accidentally in queue base header")
    status="API base only; queue hours disabled" if not optional else "API optional hours declared; queue hours disabled"
    report={"contract_version":1,"scope":"staging-only","hours_status":status,"queue_checked":worker is not None,
            "queue_category_count":len(expected),"api_queue_exclusions":sorted((set(labels)-protected)-expected)}
    if worker is not None:
        w=read_tree(worker)
        expect(list(literal(w,"FIELDS"))==c["queue_fields"],"worker CSV header drift (including unsupported optional hours)")
        expect(literal(w,"PENDING")==c["pending_status"],"worker pending status drift")
        try: wm=literal(w,"MEDICAL_KINDS")
        except ValueError: wm={}
        cats=worker_categories(w,wm)
        expect(cats==expected,"worker category mismatch: missing="+str(sorted(expected-cats))+" extra="+str(sorted(cats-expected)))
        expect(wm==medical,"worker medical kind mapping drift")
        wf=function(w,"parse")
        expect(guard_rejects(wf, "row['category'] not in CATEGORIES", "raise Stop('Category not permitted in P0 queue')"),"worker category rejection guard drift")
        expect(guard_rejects(wf, "row['category'] in MEDICAL_KINDS and row['location_kind'] != MEDICAL_KINDS[row['category']]",
                             "raise Stop('Public medical subtype scope not established')"),"worker medical kind rejection guard drift")
        expect(guard_rejects(wf, "row['preview_review'] != PENDING","raise Stop('Only previously qualified pending-review records permitted')"),"worker pending rejection guard drift")
        for cat,kind in c["queue_other_public_kinds"].items():
            msg={"snap":"SNAP office scope not established","emergency-shelter":"Public shelter intake not established"}[cat]
            expect(guard_rejects(wf, f"row['category']=={cat!r} and row['location_kind']!={kind!r}",f"raise Stop({msg!r})"),f"worker {cat} public kind guard drift")
        expect(c["queue_other_public_kinds"]=={"snap":"public_snap_application_office","emergency-shelter":"public_shelter_intake"},"additional public kind guard policy drift")
    report["errors"]=errors
    report["status"]="mismatch" if errors else ("source_contract_match" if worker is not None else "app_contract_match_queue_unverified")
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest",type=Path,default=ROOT/"docs/staging_intake_contract_v1.json")
    ap.add_argument("--app-dir",type=Path,default=ROOT/"app")
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--worker-source",type=Path,help="local reviewed source snapshot only, never a remote URL")
    g.add_argument("--app-only",action="store_true",help="CI declaration check only; does not verify installed queue")
    args=ap.parse_args()
    try:
        result=check(args.manifest,args.app_dir,args.worker_source)
    except (OSError,KeyError,TypeError,ValueError,SyntaxError) as e:
        result={"status":"mismatch","errors":[str(e)],"queue_checked":False}
    print(json.dumps(result,sort_keys=True))
    return 1 if result["errors"] else 0

if __name__=="__main__":
    sys.exit(main())

"""Project only documented public program and property-phone facts for pinned HelpMap HUD resources.
Usage: python build_hud_program_profiles.py SOURCE.json PINNED_DIR OUTPUT_DIR [PHONE_SOURCE.json]
SOURCE.json is the HUD ArcGIS layer's selected attributes, downloaded 2026-12-20.
No service credentials, personal contact info, live DB writes or inferred availability.
"""
import csv, gzip, json, sys, collections, re
from pathlib import Path
def norm(s):return re.sub(r"[^A-Z0-9]","",str(s or "").upper())
def main(source,pinned,output,phones=None):
    raw=json.loads(source.read_text())
    phone_byid={}
    if phones:
        items=json.loads(phones.read_text())
        for q in items:
            key=(q.get('OBJECTID'),str(q.get('PROPERTY_ID')))
            if key in phone_byid:raise ValueError('Duplicate telephone source identity')
            digits=re.sub(r'\D','',str(q.get('PROPERTY_ON_SITE_PHONE_NUMBER') or ''))
            phone_byid[key]=digits if re.fullmatch(r'[2-9]\d{2}[2-9]\d{6}',digits) else None
    byid=collections.defaultdict(list)
    for r in raw:byid[str(r.get("PROPERTY_ID"))].append(r)
    shards=[{} for _ in range(10)]
    report=collections.Counter()
    scanned=set()
    for file in sorted(pinned.glob("hud_mf_assisted_20261220_batch_*.csv.gz")):
        with gzip.open(file,"rt",encoding="utf-8",newline="") as f:
            for p in csv.DictReader(f):
                k=p["source_record_id"]
                assert p["category"]=="affordable-housing" and p["source_name"]=="HUD Multifamily Properties - Assisted"
                assert k not in scanned and re.fullmatch(r"\d{9}",k)
                scanned.add(k);report["pinned"]+=1
                matches=byid.get(k,[])
                if len(matches)!=1:report["missing_or_duplicate"]+=1;continue
                r=matches[0]
                if (p["state"]!=r["STD_ST"] or p["zip"]!=r["STD_ZIP5"] or
                    norm(p["address"])!=norm(r["STD_ADDR"]) or norm(p["title"])!=norm(r["PROPERTY_NAME_TEXT"])):
                    report["identity_mismatch"]+=1;continue
                bit=0
                flags=(
                    (1,("IS_SEC8_IND","IS_SEC8_202_IND","IS_SEC8_FMHA_515_IND")),
                    (2,("IS_PRAC_202_IND","IS_PAC_202_IND","IS_SEC8_202_IND")),
                    (4,("IS_PRAC_811_IND","IS_PAC_811_IND","IS_811_PRA_DEMO_IND")),
                    (8,("IS_SEC8_FMHA_515_IND",)),
                )
                for val,fields in flags:
                    if any(r.get(f)=="Y" for f in fields):bit|=val
                active=int(r.get("HAS_ACTIVE_ASSISTANCE_IND")=="Y")
                group={"Elderly":"elderly","Disabled":"disabled","Family":"family"}.get(r.get("CLIENT_GROUP_TYPE"),"other")
                assisted=r.get("TOTAL_ASSISTED_UNIT_COUNT")
                if not isinstance(assisted,int) or assisted<0:assisted=None
                phone=phone_byid.get((r['OBJECTID'],k))
                if phone:report['property_phone_listed']+=1
                shards[int(k[-1])][k]=[p["state"],p["zip"],norm(p["address"]),bit,group,active,assisted,phone]
                report["matched"]+=1
                if active:report["active_flag"]+=1
                if active and bit:report["named_program"]+=1
                if active and bit&1:report["section_8"]+=1
                if active and bit&2:report["section_202"]+=1
                if active and bit&4:report["section_811"]+=1
                if active and bit&8:report["section_515_with_section_8"]+=1
                if group!="other":report["listed_group"]+=1
    if report["pinned"]!=10202:raise ValueError("Unexpected pinned housing count: "+str(report["pinned"]))
    output.mkdir(parents=True,exist_ok=True)
    for i,shard in enumerate(shards):
        (output/f"hud-{i}.json").write_text(json.dumps(shard,separators=(",",":"),sort_keys=True)+"\n")
    print(json.dumps(report,indent=2))
    return report
if __name__=="__main__":main(*map(Path,sys.argv[1:]))

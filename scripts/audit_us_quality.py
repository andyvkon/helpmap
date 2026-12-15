#!/usr/bin/env python3
"""Read-only audit of staged HelpMap data; reports are written as new files only."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata
from urllib import error, request
from urllib.parse import urlsplit

STATES = frozenset("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split())
EXPECTED = tuple("title category address city state zip lat lng phone url source_name source_url source_record_id source_updated retrieved summary working_hours review_status input_file input_row".split())
REQUIRED = frozenset("title category state review_status source_name source_url source_record_id".split())
OPTIONAL_ENRICHMENT = ("organization_id", "organization_name", "availability_checked_at", "website_checked_at", "eligibility", "geocode_quality")
APPROVED_URLS = (
    "https://data.hrsa.gov/topics/health-centers/",
    "https://www.epa.gov/sustainable-management-food/excess-food-opportunities-map",
    "https://www.fns.usda.gov/wic",
    "https://dressforsuccess.org/network-member-list/",
    "https://www.hud.gov/findshelter",
)
SCOPE_NOTE = "Completeness means a nonblank staged value, not correctness or provider verification."

def value(row, field):
    return str(row.get(field) or "").strip()

def normalize_title(text):
    # An intentionally conservative normalized-title proxy; site titles neither resolve parent entities nor distinguish identical legal names.
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())

def finite(text):
    try:
        number = float(text)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None

def location_quality(row):
    lat, lng = value(row, "lat"), value(row, "lng")
    if not lat and not lng:
        return "missing"
    if not lat or not lng:
        return "incomplete"
    y,x = finite(lat),finite(lng)
    if y is None or x is None or not -90 <= y <= 90 or not -180 <= x <= 180 or (y,x) == (0,0):
        return "invalid"
    return "valid_range_only"

def phone_quality(raw):
    # Accept common US/NANP format and extensions; do not imply a connected or provider-owned number.
    if not raw:
        return "missing"
    phone = re.sub(r"(?:\s*[xX]\s*|\s*#\s*|\s*ext(?:ension)?\.?\s*)[0-9]+\s*$", "", raw, flags=re.I)
    if not re.fullmatch(r"[0-9+().\s-]+", phone):
        return "invalid_nanp_format"
    number = re.sub(r"[^0-9]", "", phone)
    if len(number) == 11 and number.startswith("1"):
        number = number[1:]
    if not re.fullmatch(r"[2-9][0-9]{2}[2-9][0-9]{6}",number) or len(set(number)) < 2:
        return "invalid_nanp_format"
    return "valid_nanp_format_only"

def url_quality(raw):
    if not raw:
        return "missing"
    try:
        p = urlsplit(raw)
        if (p.scheme not in {"http","https"} or not p.hostname or p.username or p.password or
                re.search(r"\s",raw) or "." not in p.hostname):
            return "invalid_http_format"
        if p.port is not None and not 1 <= p.port <= 65535:
            return "invalid_http_format"
        return "valid_http_format_only"
    except ValueError:
        return "invalid_http_format"

class Group:
    def __init__(self):
        self.count=0
        self.complete=Counter()
        self.coordinates=Counter()
        self.phone=Counter()
        self.urls=Counter()
        self.source_dates=Counter()
        self.retrieval_dates=Counter()
        self.title_proxy=set()
    def add(self,row):
        self.count+=1
        self.complete.update(field for field in EXPECTED if value(row,field))
        self.coordinates[location_quality(row)]+=1
        self.phone[phone_quality(value(row,"phone"))]+=1
        self.urls[url_quality(value(row,"url"))]+=1
        if value(row,"source_updated"):
            self.source_dates[value(row,"source_updated")]+=1
        if value(row,"retrieved"):
            self.retrieval_dates[value(row,"retrieved")]+=1
        if norm := normalize_title(value(row,"title")):
            self.title_proxy.add(norm)
    def finish(self):
        return dict(rows=self.count,distinct_normalized_titles_proxy=len(self.title_proxy),
                    field_completeness={field: dict(present=self.complete[field],missing=self.count-self.complete[field],
                      percent=round(100*self.complete[field]/self.count,2) if self.count else None) for field in EXPECTED},
                    coordinate_quality=dict(sorted(self.coordinates.items())),
                    phone_quality=dict(sorted(self.phone.items())),
                    provider_url_format=dict(sorted(self.urls.items())),
                    source_updated_values=dict(sorted(self.source_dates.items())),
                    retrieved_values=dict(sorted(self.retrieval_dates.items())))

def sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src,"sha256").hexdigest()

def coverage_compare(rollup, counts, expected):
    differences = []
    expected_pairs = set(rollup)
    for cat, statuses in expected.get("categories",{}).items():
        for status, entry in statuses.items():
            expected_pairs.add((cat,status))
            actual = rollup.get((cat,status),Counter())
            missing = sorted(STATES-actual.keys())
            jurisdiction_expected = {k:v for k,v in entry.get("by_jurisdiction",{}).items() if v}
            for field, actual_value, wanted in (
                ("count",sum(actual.values()),entry.get("count",0)),
                ("by_jurisdiction",dict(actual),jurisdiction_expected),
                ("states_inc_dc_covered",len(STATES & actual.keys()),entry.get("states_inc_dc_covered")),
                ("missing_states_inc_dc",missing,entry.get("missing_states_inc_dc")),
            ):
                if actual_value != wanted:
                    differences.append(dict(category=cat,status=status,field=field,csv=actual_value,coverage=wanted))
    for cat,status in sorted(set(rollup)-{(c,s) for c, statuses in expected.get("categories",{}).items() for s in statuses}):
        differences.append(dict(category=cat,status=status,field="missing_coverage_category_status"))
    expected_counts={k:v for k,v in expected.get("counts",{}).items() if v}
    if dict(counts)!=expected_counts:
        differences.append(dict(field="status_totals",csv=dict(counts),coverage=expected_counts))
    return differences, expected_pairs

def audit(csv_path, coverage_path):
    fingerprints = dict(staging_csv=dict(name=csv_path.name,sha256=sha(csv_path)),
                        coverage_json=dict(name=coverage_path.name,sha256=sha(coverage_path)))
    totals=Group()
    cat_groups,source_groups,status_groups = defaultdict(Group),defaultdict(Group),defaultdict(Group)
    rollup=defaultdict(Counter)
    counts=Counter()
    organization_ids=set()
    organization_names=set()
    organization_ids_present=organization_names_present=0
    with csv_path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        columns=set(reader.fieldnames or ())
        duplicate_headers=sorted(k for k,n in Counter(reader.fieldnames or ()).items() if n>1)
        for row in reader:
            cat=value(row,"category") or "UNSPECIFIED"
            source=value(row,"source_name") or "UNSPECIFIED"
            status=value(row,"review_status") or "UNSPECIFIED"
            state=value(row,"state").upper() or "UNSPECIFIED"
            for grp in (totals,cat_groups[cat],source_groups[source],status_groups[status]):
                grp.add(row)
            counts[status]+=1
            rollup[(cat,status)][state]+=1
            if org_id:=value(row,"organization_id"):
                organization_ids_present+=1
                organization_ids.add((source,org_id))
            if org_name:=normalize_title(value(row,"organization_name") or value(row,"operator_name")):
                organization_names_present+=1
                organization_names.add(org_name)
    coverage=json.loads(coverage_path.read_text(encoding="utf-8-sig"))
    differences,pairs=coverage_compare(rollup,counts,coverage)
    chart=[]
    by_jurisdiction=[]
    for cat,status in sorted(pairs):
        data=rollup.get((cat,status),Counter())
        chart.append(dict(category=cat,status=status,candidates=sum(data.values()),
                          states_plus_dc_covered=len(STATES & data.keys()),states_plus_dc_denominator=len(STATES),
                          missing_states_plus_dc=sorted(STATES-data.keys()),
                          other_jurisdictions=sorted(data.keys()-STATES-{"UNSPECIFIED"})))
        for state in sorted(STATES | data.keys()):
            by_jurisdiction.append(dict(category=cat,status=status,jurisdiction=state,candidates=data[state]))
    return dict(
        generated_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),inputs=fingerprints,
        completeness_note=SCOPE_NOTE,mode="read_only_draft_audit",
        schema=dict(missing_required_columns=sorted(REQUIRED-columns),missing_expected_columns=sorted(set(EXPECTED)-columns),
                    duplicate_headers=duplicate_headers,missing_optional_enrichment_columns=sorted(set(OPTIONAL_ENRICHMENT)-columns)),
        organization_metric=dict(
            confirmed_distinct_legal_organizations=None,
            normalized_resource_titles_proxy=len(totals.title_proxy),
            attributed_operator_or_org_name_rows=organization_names_present,
            normalized_attributed_operator_or_org_names=len(organization_names) if organization_names_present else None,
            source_namespaced_org_id_rows=organization_ids_present,
            source_namespaced_org_ids=len(organization_ids) if organization_ids_present else None,
            definition="Unicode NFKC, case folding, punctuation replaced with separators, spaces collapsed. Not an organization count: one organization can have multiple titles; different programs or branches can share a title."),
        overall=totals.finish(),
        by_category={k:v.finish() for k,v in sorted(cat_groups.items())},
        by_source={k:v.finish() for k,v in sorted(source_groups.items())},
        by_review_status={k:v.finish() for k,v in sorted(status_groups.items())},
        coverage_reconciliation=dict(matches=not differences,differences=differences),
        coverage_chart=dict(category_status=chart,category_status_jurisdiction=by_jurisdiction),
        link_checks=dict(mode="not_requested",results=[]),
    )

class IgnoreRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def check_approved_links():
    # Fixed source paths only, one HEAD each, no candidate URL reads, no redirects or retries.
    client=request.build_opener(IgnoreRedirect())
    results=[]
    for url in APPROVED_URLS:
        try:
            with client.open(request.Request(url,method="HEAD",headers={"User-Agent":"HelpMap source-availability audit/1.0"}),timeout=5) as response:
                status=response.status
        except error.HTTPError as exc:
            status=exc.code
        except (OSError,error.URLError):
            status=None
        results.append(dict(url=url,http_status=status,
                            interpretation="endpoint_responded" if status is not None else "check_unavailable"))
    return dict(mode="fixed_curated_urls_head_only",results=results,
                note="At most five official-source HEAD requests, no redirects or retry. HTTP status is not verification of provider, services, hours, suitability, or address. No user-supplied URLs are fetched.")

def write_report(result, path):
    # Exclusive creation prevents overwrite of inputs, existing reports and symlinks.
    with path.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
        f.write("\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",type=Path,required=True)
    p.add_argument("--coverage",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--check-approved-links",action="store_true")
    args=p.parse_args()
    result=audit(args.csv,args.coverage)
    if args.check_approved_links:
        result["link_checks"]=check_approved_links()
    write_report(result,args.output)
    print(f"{result['overall']['rows']:,} staged rows; {result['organization_metric']['normalized_resource_titles_proxy']:,} normalized title strings (proxy); coverage reconciliation {'matches' if result['coverage_reconciliation']['matches'] else 'does not match'}.")
if __name__=="__main__":
    main()

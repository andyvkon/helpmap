"""Build public, approved non-map directory metadata; never pick arbitrary draft rows."""
import csv
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.resource_categories import LABELS

ROOT = Path(__file__).resolve().parents[1]
# These are public landing pages, not imported or provider-level contact databases.
PROGRAMS = [
    ("food", "USDA National Hunger Hotline and local food help", "https://www.fns.usda.gov/national-hunger-hotline"),
    ("shelter", "HUD Find Shelter and local resources", "https://www.hud.gov/findshelter"),
    ("medical", "HRSA Find a Health Center", "https://findahealthcenter.hrsa.gov/"),
    ("legal", "Legal Services Corporation: find civil legal help", "https://www.lsc.gov/about-lsc/what-legal-aid/i-need-legal-help"),
    ("jobs", "CareerOneStop American Job Center Finder", "https://www.careeronestop.org/LocalHelp/AmericanJobCenters/american-job-centers.aspx"),
    ("clothing", "United Way: find your local 211", "https://211.org/about-us/your-local-211"),
    ("wic", "USDA WIC state program contacts", "https://www.fna.usda.gov/wic/program-contacts"),
    ("mental-health", "SAMHSA treatment locator", "https://findtreatment.gov/"),
    ("dental", "National Institute of Dental and Craniofacial Research: finding low-cost dental care", "https://www.nidcr.nih.gov/health-info/finding-dental-care"),
    ("veterans", "Department of Veterans Affairs location finder", "https://www.va.gov/find-locations/"),
    ("disability", "Administration for Community Living: DIAL", "https://dial.acl.gov/"),
    ("childcare", "ChildCare.gov: resources by state or territory", "https://childcare.gov/state-resources"),
    ("snap", "USDA state SNAP directory", "https://www.fna.usda.gov/snap/state-directory"),
    ("utility", "HHS LIHEAP local contacts and help", "https://www.acf.hhs.gov/ocs/programs/liheap"),
    ("transportation", "National Aging and Disability Transportation Center", "https://www.nadtc.org/"),
]


def build():
    records = [dict(category=k, title=t, url=u) for k,t,u in PROGRAMS]
    source = ROOT / "data/local/national_service_referrals.csv"
    with source.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            assert row["status"] == "referral_only"
            records.append({key: row[key] for key in ("category", "title", "url")})
    for record in records:
        url = urlsplit(record["url"])
        assert record["category"] in LABELS
        assert url.scheme == "https" and url.hostname and not url.username and not url.password
    assert set(LABELS) <= {r["category"] for r in records}
    return {"categories": LABELS, "directories": records}


if __name__ == "__main__":
    target = ROOT / "web/helpmap/data/directories.json"
    target.write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

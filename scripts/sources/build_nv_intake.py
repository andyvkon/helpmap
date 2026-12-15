"""Turn a small, manually reviewed Nevada intake cohort into private staging input."""
import argparse
import csv
import math
from pathlib import Path

DSS = "https://www.dss.nv.gov"
APPLY = DSS + "/programs/energy/apply-for-assistance/"
SOURCES = {
    "eap-office-north": (DSS + "/contact/eap-office-north/", APPLY, "utility"),
    "eap-office-south": (DSS + "/contact/eap-office-south/", APPLY, "utility"),
    "north": (DSS + "/contact/energy-assistance-intake-sites-n/", APPLY, "utility"),
    "south": (DSS + "/contact/energy-assistance-intake-sites-s/", APPLY, "utility"),
    "nls": ("https://nevadalegalservices.org/contact/", "https://nevadalegalservices.org/contact/", "legal"),
    "lacsn": ("https://www.lacsn.org/what-we-do/direct-representation/immigration",
              "https://www.lacsn.org/what-we-do/direct-representation/immigration", "legal"),
}
CONFLICTING_LOCATION_IDS = {"lyon-fernley", "churchill"}
NOTES = {
    "program-office": "State Energy Assistance Program office listed for application drop-off.",
    "county-intake": "Listed by Nevada as an Energy Assistance Program intake partner.",
    "call-first": "Contact the provider about intake and eligibility. Representation is not guaranteed.",
    "appointment-only": "In-person intake is by appointment. Use the provider's Reno line or online intake.",
}
FIELDS = ("title", "category", "address", "city", "state", "zip", "phone", "lat", "lng",
          "organization_name", "service_name", "source_name", "source_url", "source_record_id",
          "last_checked", "application_url", "summary", "source_status", "location_kind")


def coordinates(reply, postal):
    if len(reply) < 6 or reply[2:4] != ["Match", "Exact"] or not reply[4].endswith(", NV, " + postal):
        return "", ""
    try:
        lng, lat = map(float, reply[5].split(","))
    except ValueError:
        return "", ""
    if not all(map(math.isfinite, (lng, lat))) or not (-121 < lng < -113 and 35 <= lat <= 42.1):
        return "", ""
    return str(lat), str(lng)


def build(facts, matches, out, checked):
    with matches.open(newline="", encoding="utf-8") as stream:
        replies = {r[0]: r for r in csv.reader(stream) if r}
    with facts.open(newline="", encoding="utf-8") as stream, out.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS)
        writer.writeheader()
        seen = set()
        for r in csv.DictReader(stream, delimiter="\t"):
            source, apply, category = SOURCES[r["source"]]
            key = r["id"]
            if not key or key in seen or category != r["category"]:
                raise ValueError("Repeated/empty stable ID, or unsupported source/category")
            seen.add(key)
            conflict = key in CONFLICTING_LOCATION_IDS
            lat, lng = ("", "") if conflict else coordinates(replies.get(key, ()), r["zip"])
            note = NOTES[r["intake"]] + " Call before visiting for current hours and availability."
            if conflict:
                note = "State and county pages disagree on the physical intake address. Use the public phone to confirm where to apply."
            if lat:
                note += " Location uses an approximate Census street-range match."
            service = ("Energy Assistance Program (EAP)" if category == "utility" else
                       "Immigration legal intake" if r["source"] == "lacsn" else "Civil legal aid intake")
            writer.writerow(dict(title=r["name"], category=category,
                                 address="" if conflict else " ".join(filter(None, (r["address"], r["unit"]))),
                                 city=r["city"], state="NV", zip=r["zip"], phone=r["phone"],
                                 lat=lat, lng=lng, organization_name=r["organization"],
                                 service_name=service, source_name=("Nevada Division of Social Services — EAP"
                                 if category == "utility" else r["organization"]),
                                 source_url=source, source_record_id=key, last_checked=checked,
                                 application_url=apply, summary=note,
                                 source_status="address_conflict_referral_only" if conflict else
                                 "provider_page_reviewed_publication_pending",
                                 location_kind="referral_only" if conflict else ""))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("facts", "matches", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--checked", required=True)
    a = p.parse_args()
    build(a.facts, a.matches, a.output, a.checked)

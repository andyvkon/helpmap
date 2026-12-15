"""Create a conservative portable research input set, not a publication grant."""
import argparse
import csv
import json
from pathlib import Path
import shutil

HOLDS = {
    "ca_cdph_wic_vendors.csv": "CDPH publisher terms unresolved; keep out of portable data.",
    "nevada_wic_provider_facts_hold.csv": "Hold individual Nevada WIC facts pending a rights decision.",
    "food_epa.csv": "EPA's layer includes Hunger Free America material; dataset-level reuse is not established.",
    "jobs_illinois_worknet.csv": "Illinois workNet restrictions: provide the official directory link, not copied entries.",
    "wic_washington_referrals.csv": "Use state website link; workbook-level terms unresolved.",
    "wic_florida.csv": "Exact source item has no verified dataset reuse license; hold row-level export.",
    "wic_maryland.csv": "Exact source item has no verified dataset reuse license; hold row-level export.",
    "wic_illinois.csv": "State-specific bulk reuse not established; keep program referral link.",
    "wic_chicago.csv": "Legacy, operationally unconfirmed material; keep out of portable review data.",
    "helpmap_clothing_us_candidates.csv": "Use manually checked regional sources only; affiliate directory is excluded.",
}
INCLUDED = {
    "va_priority_facilities.csv",
    "il_liheap_provider_review.csv",
    "nv_public_intake_review.csv",
    "tx_utility_intake_review.csv",
    "ca_utility_intake_review.csv",
    "ca_dhcs_nonresidential_review.csv",
    "education_workforce_operator_review.csv",
    "tx_wic_operator_review.csv",
    "nv_disability_operator_review.csv",
    "tx_vr_operator_review.csv",
    "de_wy_gap_operator_review.csv",
    "ssa_field_office_review.csv",
    "il_cunningham_rent_review.csv",
    "weak_state_food_dental_review.csv",
    "ca_dor_operator_review.csv",
    "cook_county_food_provider_review.csv",
    "tx_food_pantry_operator_review.csv",
    "usda_snap_priority_grocery.csv", "cook_county_dental_provider_reviewed.csv",
    "public_university_dental_provider_reviewed.csv",
    "cms_mental_health.csv", "federal_benefit_referrals.csv", "federal_care_referrals.csv", "fta_ntd_referrals.csv",
    "head_start_acf.csv", "helpmap_clothing_regional_provider_reviewed.csv", "helpmap_medical_hrsa_candidates.csv",
    "hud_assisted_rental.csv", "hud_housing_assistance.csv", "jobs_job_corps.csv",
    "legal_eoir_offices.csv", "legal_lsc_referrals.csv", "legal_wv_offices.csv", "liheap_referrals.csv",
    "national_service_referrals.csv", "northwest_il_provider_pages.csv", "snap_fna_referrals.csv",
    "us_clothing_referral.csv", "wic_new_york.csv", "wic_usda_state_referrals.csv",
}


def build(source: Path, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise ValueError("Supply an empty output directory; never carry over a previously held CSV")
    manifest = {"purpose":"Private project review, not authorization to publish",
                "included":[], "held":[], "unlisted":[]}
    for input_file in sorted(source.glob("*.csv")):
        name = input_file.name
        if name in INCLUDED:
            shutil.copy2(input_file,dest/name)
            manifest["included"].append(name)
        elif name in HOLDS:
            with input_file.open(encoding="utf-8-sig",newline="") as stream:
                rows = sum(1 for _ in csv.DictReader(stream))
            manifest["held"].append({"file":name,"rows_excluded":rows,"reason":HOLDS[name]})
        else:
            manifest["unlisted"].append(name)
    return manifest


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("portable_dir",type=Path)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args()
    result=build(a.source,a.portable_dir)
    a.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"{len(result['included'])} source files included; {len(result['held'])} explicit holds; {len(result['unlisted'])} unlisted source files excluded")

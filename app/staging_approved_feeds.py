"""Pinned public-facts feeds; closed Staging drafts only."""
import gzip
import hashlib
import logging
from dataclasses import dataclass

from app import db, staging_review_import as intake
from app.staging_preview import DATA


@dataclass(frozen=True)
class Feed:
    file: str
    sha256: str
    rows: int
    source_name: str
    source_url: str
    category: str
    kind: str
    checked: str


FEEDS = (
    Feed("nyc_dcp_20261220_food_projection.csv",
         "baeced42e79ed945584ecd06268e4891cee191326105b18d25a416f5b0deb5cb",
         175, "NYC Planning Facilities Database", "https://data.cityofnewyork.us/d/ji82-xba5",
         "food", "public_food_distribution", "2026-12-20"),
    Feed("nyc_dycd_20261220_esol_projection.csv",
         "8ea6ff055e1fa21beeb685385d9b382fc629341f47e3bb04dd0f7d4f04ad5d58",
         89, "NYC DYCD Program Sites",
         "https://data.cityofnewyork.us/Social-Services/DYCD-Program-Sites/ebkm-iyma",
         "education", "public_adult_education_site", "2026-12-20"),
    Feed("pa_careerlink_20261220_workforce_projection.csv",
         "97b4f3619ef5613cf33d0dfb89ce352e2845959d78285260cc3cd97242e284cf",
         22, "Pennsylvania DLI CareerLink Locations", "https://data.pa.gov/d/6p38-7dgx",
         "jobs", "public_workforce_center", "2026-12-20"),
    Feed('doj_eoir_20261220_legal_geoscreened.csv.gz',
         'be09926e447ee2db62d15a1c7f8f155747108db22604e257fad1feb3ca346797',
         636, 'U.S. DOJ EOIR Recognized Organizations Roster',
         'https://www.justice.gov/eoir/media/1398081/dl?inline=',
         'legal', 'public_nonprofit_immigration_legal_office', '2026-12-20'),
    Feed('hud_mf_assisted_20261220_batch_01.csv.gz',
         '497b0f5a371f949470f54098ab1d937c9476abccf84477dace0b6aadbfbd0093',
         2000, 'HUD Multifamily Properties - Assisted',
         'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',
         'affordable-housing', 'hud_project_based_assisted_rental_property', '2026-12-20'),
    Feed('hud_mf_assisted_20261220_batch_02.csv.gz',
         '9438af7938b0f6a49aa4d98133ba67016e0b7193bde1fcdcb3db094b29f5106d',
         2000, 'HUD Multifamily Properties - Assisted',
         'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',
         'affordable-housing', 'hud_project_based_assisted_rental_property', '2026-12-20'),
    Feed('hud_mf_assisted_20261220_batch_03.csv.gz',
         '2f64a90c40a388fc72b2edde3212c423e1a02d99d427fb1eb0561281a349e79a',
         2000, 'HUD Multifamily Properties - Assisted',
         'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',
         'affordable-housing', 'hud_project_based_assisted_rental_property', '2026-12-20'),
    Feed('hud_mf_assisted_20261220_batch_04.csv.gz',
         '04180245580e4cdcd8b3bd12a0a945d82f1edf6a08567bc854d1621f4693234e',
         2000, 'HUD Multifamily Properties - Assisted',
         'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',
         'affordable-housing', 'hud_project_based_assisted_rental_property', '2026-12-20'),
    Feed('hud_mf_assisted_20261220_batch_05.csv.gz',
         '35eff1a668a9d6c158c0053c050fc288a2ea5447842e54290d279b4c39a18bd7',
         2000, 'HUD Multifamily Properties - Assisted',
         'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',
         'affordable-housing', 'hud_project_based_assisted_rental_property', '2026-12-20'),
    Feed('hud_mf_assisted_20261220_batch_06.csv.gz',
         'a6e81050419e66aa6e431e2e6f803589975201cf8e668b87e940d652e11769d0',
         202, 'HUD Multifamily Properties - Assisted',
         'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',
         'affordable-housing', 'hud_project_based_assisted_rental_property', '2026-12-20'),
    Feed("seattle_hsd_20261220_food_projection.csv",
         "b932d7682d4a04d4434c6f88b3c3f2e5a24c96d5cd22a26a6f4de5be9040c7bc",
         68, intake.SEATTLE_SOURCE, intake.SEATTLE_URL,
         "food", "public_food_distribution", "2026-12-20"),
    Feed("job_corps_20261220_workforce_projection.csv",
         "fe79888d80fe03985da263a882acaea12b883e3e36d1f155ca2384144eafd497",
         38, "U.S. Department of Labor / Job Corps", "https://www.jobcorps.gov/api/location-search?query_type=get_all",
         "jobs", "public_youth_workforce_training_campus", "2026-12-20"),
    Feed("sba_il_20261220_small_business_counseling.csv",
         "768f44829e42cb3de317f22f9ac490568055875bf55b328cf5f9b85a6e091a52",
         4, "U.S. SBA Illinois District Resource Partners",
         "https://legacy.sba.gov/local-assistance/district?district=30",
         "jobs", "public_small_business_advising_office", "2026-12-20"),
    Feed("sba_il_20261220_small_business_counseling_02.csv",
         "0ab26a0f9c6697f2c25f26ea0a5e5766528f3514e8ca6954aadfa6db2994320f",
         4, "U.S. SBA Illinois District Resource Partners",
         "https://legacy.sba.gov/local-assistance/district?district=30",
         "jobs", "public_small_business_advising_office", "2026-12-20"),
    Feed("sba_tx_20261220_small_business_counseling.csv",
         "1a0462822e8bb87371dcd77bbb80c7fd40cdeace053587923ec535322962b280",
         7, "U.S. SBA Dallas / Fort Worth District Resource Partners",
         "https://legacy.sba.gov/local-assistance/district?district=33",
         "jobs", "public_small_business_advising_office", "2026-12-20"),
    Feed("sba_nv_20261220_small_business_counseling.csv",
         "b807b64ff33a16743bca1cebf6125c50928adc9e778f846588d210d6a86652aa",
         6, "U.S. SBA Nevada District Resource Partners",
         "https://legacy.sba.gov/local-assistance/district?district=52",
         "jobs", "public_small_business_advising_office", "2026-12-20"),
    Feed("nyc_aging_20261220_legal_referrals.csv",
         "ed2bc76ed9ed5482343eb7923246e3e7144c22d9193107253b721adfa36af371",
         2, "NYC Aging Contracted Providers", "https://data.cityofnewyork.us/d/cqc8-am9x",
         "legal", "public_older_adult_legal_referral", "2026-12-20"),
    Feed("nyc_dycd_20261220_youth_workforce.csv",
         "de7e87cbf234e99c70b54ca7aa99842531d56c8eab4ad60cd6b9393b53f29451", 2,
         "NYC DYCD Program Sites", "https://data.cityofnewyork.us/d/ebkm-iyma",
         "jobs", "public_youth_workforce_referral", "2026-12-20"),
    Feed("nyc_dycd_20261220_workforce_referrals_02.csv",
         "ce2bc2fc558b236636628172577d81e92536ba16f556002a637bc1b4417c6ad7", 2,
         "NYC DYCD Program Sites", "https://data.cityofnewyork.us/d/ebkm-iyma",
         "jobs", "public_workforce_center", "2026-12-20"),
    Feed("doj_eoir_20261220_pro_bono_referrals_il_nv.csv",
         "a1aa8999dda6950777a3a0c41ff8fc9ad938dfa9cc63ade3d519629f8dc8cc98", 2,
         "U.S. DOJ EOIR Pro Bono Legal Service Providers", "https://www.justice.gov/eoir/list-pro-bono-legal-service-providers",
         "legal", "public_pro_bono_referral", "2026-12-20"),
    Feed('master_20261220_ssa_field_offices.csv.gz',
         '23e3c55b25e6cc3fe11262808128ea46c28b7449c7db53443d6345a01d5b735d', 893,
         'Social Security Administration', 'https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html',
         'benefits', 'public_social_security_field_office', '2026-12-15'),
    Feed('master_20261220_ny_wic_permanent.csv.gz',
         '2017a93bde7d872e2cfb8799d5b202b7cb7ac85b1c76c63e179fd11fe838bb37', 191,
         'New York State Department of Health', 'https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx',
         'wic', 'public_permanent_wic_clinic', '2026-12-20'),
    Feed('master_20261220_ca_vocational_rehab.csv',
         '2a5188641275881fe4b33f2260a0bb103616fefb242dc33c21bb6d023eb567eb', 64,
         'California Department of Rehabilitation', 'https://www.dor.ca.gov/Home/ContactUs',
         'disability', 'public_vocational_rehabilitation_office', '2026-12-15'),
    Feed('master_20261220_wy_workforce.csv',
         '6a5feb62febf8f6c7ca9ec7e8be99c6d6e8d6756e4c0677b677befb61db2f600', 14,
         'Wyoming Department of Workforce Services', 'https://dws.wyo.gov/dws-division/workforce-centers-and-program-operations/contact/',
         'jobs', 'public_workforce_center', '2026-12-15'),
    Feed('master_20261220_vt_workforce.csv',
         'b472a4f35cc2b3adbeb9e26c042602af3f48920fd7f7779b952f9c30df2c1eb8', 9,
         'Vermont Department of Labor', 'https://labor.vermont.gov/workforce-development/job-centers',
         'jobs', 'public_workforce_center', '2026-12-15'),
    Feed('master_20261220_tx_gulf_workforce.csv',
         '863fe39d87c57dbbb6efc1917df3f0c9e27fb020a170c1e6e5fe9c226467e450', 13,
         'Workforce Solutions Gulf Coast', 'https://www.wrksolutions.com/find-a-career-office',
         'jobs', 'public_workforce_center', '2026-12-16'),
    Feed('master_20261220_nv_workforce.csv',
         'f99b5e6a91b5cce7769b537220a5a78afc2782904a4f770e4a5a9067e0e15870', 8,
         'Nevadaworks', 'https://nevadaworks.com/career-seekers/',
         'jobs', 'public_workforce_center', '2026-12-16'),
    Feed('master_20261220_nd_liheap.csv',
         '835e9dae69efbeba47bf67525dbdc6eb8c8840c393f25c72c5e60d128f446645', 10,
         'North Dakota Health and Human Services', 'https://www.hhs.nd.gov/applyforhelp/liheap',
         'utility', 'public_energy_assistance_intake', '2026-12-16'),
    Feed('ohs_20261220_school_sites_01.csv.gz',
         '0152102110ece51f1f1a1678d77726add1a27ed82772066a06cb32e9a9429d2c', 1258,
         'HHS Office of Head Start — Service Location Dataset', 'https://headstart.gov/about-us/article/head-start-service-location-datasets',
         'childcare', 'public_school_head_start_service_location', '2026-12-20'),
    Feed('doj_eoir_20261220_pro_bono_referrals_ca.csv',
         '134e3d3fd4c8f9d11eb26ffd5d2f5582e459e9d6f931b86b005d89c526dabebc', 2,
         'U.S. DOJ EOIR Pro Bono Legal Service Providers', 'https://www.justice.gov/eoir/list-pro-bono-legal-service-providers',
         "legal", 'public_pro_bono_referral', '2026-12-20'),
    Feed('capk_20261220_year_round_vita.csv',
         '14681581da0d481b531fd602c0791da75b4c1123586450311a9bc46387afccca', 1,
         'Community Action Partnership of Kern', 'https://www.capk.org/programs/locations-hours/',
         "tax-preparation", 'public_year_round_vita_appointment_site', '2026-12-20'),
    Feed('cadcom_20261220_year_round_vita.csv',
         '93d80b5e61dc04046c302def2a0461bf2868b5fc6158397650ff72f6dd8bc72e', 1,
         'Montgomery County Community Action Development Commission', 'https://www.cadcom.org/vita',
         "tax-preparation", 'public_year_round_vita_appointment_site', '2026-12-20'),
    Feed('ma_bcnc_20261220_esol.csv',
         '4e5f59614aa9d5d0b40f597668d0d2a4d1fa07694e082e0313da02b59aa350d3', 2,
         'Boston Chinatown Neighborhood Center',
         'https://bcnc.net/find-a-program/adult-education/english-for-college-and-career-readiness/',
         "education", 'public_adult_education_site', '2026-12-20'),
    Feed('ma_blue_hills_20261220_esol.csv',
         '191a790c91d5d8efbb1f8abf00437e2182e539f1ba1b650baaf99622fbf8666f', 1,
         'Blue Hills Adult Education',
         'https://adulted.bluehills.org/english-for-speakers-of-other-languages/',
         "education", 'public_adult_education_site', '2026-12-20'),
    Feed('ma_aaca_20261220_esol.csv',
         'aa391356f80d53970d46764be490497eb36c8bfc8976b6c08db23c0bdfb95973', 1,
         'Asian American Civic Association',
         'https://www.aaca-boston.org/next-step',
         "education", 'public_adult_education_site', '2026-12-20'),
)


def read_feed(feed):
    # A pinned artifact can use gzip to avoid storing repeated strings in Git.
    # Cap expanded size before hashing/decoding; use the same cap as CSV intake.
    path = DATA / feed.file
    limit = 2_000_000
    if path.stat().st_size > limit:
        raise RuntimeError("Staging feed exceeds size limit")
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise RuntimeError("Staging feed exceeds expanded size limit")
    if hashlib.sha256(raw).hexdigest() != feed.sha256:
        raise RuntimeError("Staging feed checksum mismatch")
    txt = raw.decode("utf-8")
    rows = [r for _, r in intake.parse_csv(txt)]
    if len(rows) != feed.rows or len({r["source_record_id"] for r in rows}) != feed.rows:
        raise RuntimeError("Staging feed row count or identity mismatch")
    if any((r["source_name"], r["source_url"], r["category"], r["location_kind"],
            r["last_checked"], r["preview_review"], r["phone"]) !=
           (feed.source_name, feed.source_url, feed.category, feed.kind, feed.checked,
            intake.PENDING, "") or intake.validate(r) for r in rows):
        raise RuntimeError("Unexpected staging feed provenance or row type")
    return txt


def import_approved_feeds():
    if db.DB_PATH.resolve() != intake.STAGING_DB:
        return
    intake.staging_only()
    log = logging.getLogger("uvicorn.error")
    payloads = [(feed, read_feed(feed)) for feed in FEEDS]
    for feed, text in payloads:
        plan = intake.preview(intake.Intake(csv_text=text))
        result = intake.apply(intake.Intake(csv_text=text, preview_digest=plan["preview_digest"]))
        log.info("Staging approved feed %s: rows=%d inserted=%d duplicate=%d held=%d",
                 feed.file, result["rows"], result["inserted"], result["duplicate"], result["held"])

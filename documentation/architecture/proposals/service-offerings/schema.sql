-- Proposal only. Do not apply to live data. Explicit review gate required.
CREATE TABLE IF NOT EXISTS hm_organization (
  organization_id INTEGER PRIMARY KEY,
  display_name TEXT NOT NULL,
  identity_state TEXT NOT NULL DEFAULT 'legacy_unresolved' CHECK(identity_state IN ('legacy_unresolved','reviewed','held'))
);
CREATE TABLE IF NOT EXISTS hm_location (
  location_id INTEGER PRIMARY KEY,
  organization_id INTEGER NOT NULL REFERENCES hm_organization(organization_id),
  anchor_grant_id INTEGER NOT NULL UNIQUE REFERENCES grants(id),
  label TEXT NOT NULL,
  address TEXT, city TEXT, state TEXT, zip TEXT, county_geoid TEXT,
  lat REAL, lng REAL,
  identity_state TEXT NOT NULL DEFAULT 'legacy_unresolved' CHECK(identity_state IN ('legacy_unresolved','reviewed','held')),
  public_safety TEXT NOT NULL DEFAULT 'unknown' CHECK(public_safety IN ('unknown','reviewed_public','protected','administrative_only')),
  location_evidence_url TEXT, location_checked_date TEXT, location_review_note TEXT,
  CHECK(public_safety!='reviewed_public' OR (identity_state='reviewed' AND location_evidence_url IS NOT NULL AND location_evidence_url LIKE 'https://%' AND location_review_note IS NOT NULL AND length(location_review_note)>0 AND location_checked_date IS NOT NULL AND date(location_checked_date) IS NOT NULL AND date(location_checked_date)=location_checked_date))
);
CREATE TABLE IF NOT EXISTS hm_offering (
  offering_id INTEGER PRIMARY KEY,
  location_id INTEGER NOT NULL REFERENCES hm_location(location_id),
  service_category TEXT NOT NULL,
  program_name TEXT,
  cost_model TEXT NOT NULL DEFAULT 'unknown' CHECK(cost_model IN ('free_if_eligible','sliding_scale','subsidized','paid','unknown')),
  cost_notes TEXT, eligibility_notes TEXT, official_program_url TEXT,
  cost_evidence_basis TEXT NOT NULL DEFAULT 'not_confirmed' CHECK(cost_evidence_basis IN ('not_confirmed','explicit_no_charge','sliding_policy','subsidy_policy','ordinary_fee')),
  source_url TEXT, cost_evidence_url TEXT, checked_date TEXT,
  review_status TEXT NOT NULL DEFAULT 'pending_review' CHECK(review_status IN ('pending_review','verified','hold','withdrawn')),
  availability TEXT NOT NULL DEFAULT 'unknown' CHECK(availability IN ('unknown','available','seasonal','waitlist','temporarily_closed','closed')),
  service_kind TEXT NOT NULL DEFAULT 'unknown' CHECK(service_kind IN ('unknown','direct','referral','administrative_only')),
  review_note TEXT,
  CHECK(review_status!='verified' OR (source_url IS NOT NULL AND source_url LIKE 'https://%' AND checked_date IS NOT NULL AND date(checked_date) IS NOT NULL AND date(checked_date)=checked_date AND review_note IS NOT NULL AND length(review_note)>0 AND service_kind IN ('direct','referral','administrative_only'))),
  CHECK((cost_model='unknown' AND cost_evidence_basis='not_confirmed') OR (cost_model='free_if_eligible' AND cost_evidence_basis='explicit_no_charge' AND eligibility_notes IS NOT NULL AND length(eligibility_notes)>0) OR (cost_model='sliding_scale' AND cost_evidence_basis='sliding_policy') OR (cost_model='subsidized' AND cost_evidence_basis='subsidy_policy') OR (cost_model='paid' AND cost_evidence_basis='ordinary_fee')),
  CHECK(cost_model='unknown' OR (review_status IN ('verified','hold','withdrawn') AND checked_date IS NOT NULL AND date(checked_date) IS NOT NULL AND date(checked_date)=checked_date AND cost_evidence_url IS NOT NULL AND cost_evidence_url LIKE 'https://%' AND cost_notes IS NOT NULL AND length(cost_notes)>0)),
  UNIQUE(location_id,offering_id)
);
-- One legacy grant is accounted for exactly once; multiple legacy rows may be linked to a
-- single reviewed physical location only through separately reviewed linkage, never fuzzy merge.
CREATE TABLE IF NOT EXISTS hm_legacy_grant_link (
  grant_id INTEGER PRIMARY KEY REFERENCES grants(id),
  organization_id INTEGER NOT NULL REFERENCES hm_organization(organization_id),
  location_id INTEGER NOT NULL REFERENCES hm_location(location_id),
  offering_id INTEGER NOT NULL UNIQUE REFERENCES hm_offering(offering_id),
  original_visibility TEXT NOT NULL CHECK(original_visibility IN ('draft','published')),
  original_category TEXT NOT NULL,
  original_source_name TEXT,
  original_source_url TEXT,
  original_source_record_id TEXT,
  original_verification_date TEXT
);
-- Reviewed offering provenance can refer to more than one original grant.
-- Each offering's access proof is explicit; a location's visibility alone cannot expose
-- a draft offering. Historical raw_data remains in resource_source_records.
CREATE TABLE IF NOT EXISTS hm_offering_provenance (
  offering_id INTEGER NOT NULL REFERENCES hm_offering(offering_id),
  grant_id INTEGER NOT NULL REFERENCES grants(id),
  source_record_id INTEGER REFERENCES resource_source_records(id),
  evidence_url TEXT,
  checked_date TEXT,
  evidence_grant_title TEXT, evidence_grant_category TEXT, evidence_grant_source_name TEXT,
  evidence_grant_source_url TEXT, evidence_grant_source_record_id TEXT,
  evidence_grant_address TEXT, evidence_grant_city TEXT, evidence_grant_state TEXT, evidence_grant_zip TEXT,
  evidence_grant_lat REAL, evidence_grant_lng REAL,
  PRIMARY KEY(offering_id,grant_id)
);
CREATE INDEX IF NOT EXISTS hm_offerings_location ON hm_offering(location_id);
CREATE INDEX IF NOT EXISTS hm_offerings_filter ON hm_offering(service_category,cost_model,review_status);
CREATE INDEX IF NOT EXISTS hm_loc_state ON hm_location(state);
-- Candidate PUBLIC projection only: explicitly reviewed site and offering, not paid,
-- not administrative-only, not protected or ambiguous housing legacy category.
-- No draft access is provided by this proposal, including staging. Existing legacy route
-- remains untouched. A future staging adapter requires the guarded fingerprint/ledger scope.
CREATE VIEW IF NOT EXISTS hm_reviewed_public_offerings AS
SELECT o.offering_id,o.location_id,l.organization_id,l.label,l.address,l.city,
       upper(trim(l.state)) AS state,l.zip,l.county_geoid,l.lat,l.lng,
       o.service_category,o.program_name,o.cost_model,o.cost_notes,o.eligibility_notes,
       o.official_program_url,o.source_url,o.cost_evidence_url,o.cost_evidence_basis,o.checked_date,
       o.review_status,o.availability,o.service_kind
FROM hm_offering o JOIN hm_location l ON l.location_id=o.location_id
JOIN hm_organization org ON org.organization_id=l.organization_id
JOIN grants anchor ON anchor.id=l.anchor_grant_id
WHERE l.identity_state='reviewed' AND l.public_safety='reviewed_public' AND org.identity_state='reviewed'
 AND l.location_evidence_url LIKE 'https://%' AND l.location_checked_date IS NOT NULL AND date(l.location_checked_date)=l.location_checked_date AND length(l.location_review_note)>0
 AND l.lat BETWEEN -90 AND 90 AND l.lng BETWEEN -180 AND 180 AND NOT (l.lat=0 AND l.lng=0)
 AND anchor.status='published'
 AND anchor.address IS l.address AND anchor.city IS l.city AND anchor.state IS l.state AND anchor.zip IS l.zip
 AND anchor.lat IS l.lat AND anchor.lng IS l.lng
 AND lower(trim(anchor.category)) NOT LIKE '%domestic%violence%'
 AND lower(trim(anchor.category)) NOT LIKE '%protected%'
 AND lower(trim(anchor.category)) NOT IN ('shelter','housing','domestic_violence')
 AND o.review_status='verified' AND o.service_kind IN ('direct','referral')
 AND o.source_url LIKE 'https://%' AND o.checked_date IS NOT NULL AND date(o.checked_date)=o.checked_date AND length(o.review_note)>0
 AND (o.cost_model='unknown' OR (o.cost_evidence_url LIKE 'https://%' AND length(o.cost_notes)>0))
 AND (o.cost_model!='free_if_eligible' OR (o.cost_evidence_basis='explicit_no_charge' AND length(o.eligibility_notes)>0))
 AND o.availability NOT IN ('temporarily_closed','closed') AND o.cost_model!='paid'
 AND o.service_category IN ('food','medical','legal','jobs','clothing','wic','emergency-shelter','affordable-housing','rental-assistance','mental-health','substance-use','dental','refugee','childcare','snap','utility','transportation','education','financial','tax-preparation','veterans','disability','benefits')
 AND EXISTS(SELECT 1 FROM hm_offering_provenance p JOIN grants g ON g.id=p.grant_id
   WHERE p.offering_id=o.offering_id AND g.status='published'
   AND lower(trim(g.category)) NOT LIKE '%domestic%violence%'
   AND lower(trim(g.category)) NOT LIKE '%protected%'
   AND lower(trim(g.category)) NOT IN ('shelter','housing','domestic_violence')
   AND p.evidence_url LIKE 'https://%' AND p.checked_date IS NOT NULL AND date(p.checked_date)=p.checked_date
   AND p.evidence_grant_title IS g.title AND p.evidence_grant_category IS g.category
   AND p.evidence_grant_source_name IS g.source_name AND p.evidence_grant_source_url IS g.source_url
   AND p.evidence_grant_source_record_id IS g.source_record_id AND p.evidence_grant_address IS g.address
   AND p.evidence_grant_city IS g.city AND p.evidence_grant_state IS g.state AND p.evidence_grant_zip IS g.zip
   AND p.evidence_grant_lat IS g.lat AND p.evidence_grant_lng IS g.lng
   AND (p.source_record_id IS NULL OR EXISTS(SELECT 1 FROM resource_source_records s WHERE s.id=p.source_record_id AND s.resource_id=g.id)))
 AND NOT EXISTS(SELECT 1 FROM hm_offering_provenance p JOIN grants g ON g.id=p.grant_id
   WHERE p.offering_id=o.offering_id AND (g.status!='published'
   OR lower(trim(g.category)) LIKE '%domestic%violence%'
   OR lower(trim(g.category)) LIKE '%protected%'
   OR lower(trim(g.category)) IN ('shelter','housing','domestic_violence')
   OR p.evidence_grant_title IS NOT g.title OR p.evidence_grant_category IS NOT g.category
   OR p.evidence_grant_source_name IS NOT g.source_name OR p.evidence_grant_source_url IS NOT g.source_url
   OR p.evidence_grant_source_record_id IS NOT g.source_record_id OR p.evidence_grant_address IS NOT g.address
   OR p.evidence_grant_city IS NOT g.city OR p.evidence_grant_state IS NOT g.state OR p.evidence_grant_zip IS NOT g.zip
   OR p.evidence_grant_lat IS NOT g.lat OR p.evidence_grant_lng IS NOT g.lng));

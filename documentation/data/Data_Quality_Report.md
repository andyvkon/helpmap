# Data quality report

Snapshot recorded 2026-12-14 21:44:01 CST; head at report generation: `baa787e`.

## Stage and verification status

- 50,758 coordinate-qualified draft-intake rows
- 50,752 actual isolated database drafts after 6 duplicates
- 2,381 address/freshness review rows and 3,013 referral-only rows
- Source retrieval date is not provider verification. An official source, a valid URL, and a map coordinate are each independent signals.
- Protected or confidential addresses are not included in point staging. Do not attempt to geocode confidential service destinations.
- Unique legal organizations cannot be counted reliably from the current inputs. Use only title proxies or explicit provider organization keys where a source supports them.
- Conservative spatial assignment identified 2,977 portable-review Census county equivalents; unknown and border-near cases remain unset. See County_Assignment_Method.md.
- Some facility coordinates are address-range approximations. ZIP centroids are not used as building pins in the curated housing source.

## Coverage and completeness

See geographic table above in Geographic_Coverage.md and the machine-readable us_quality_audit.json. The audit distinguishes field presence, format, type and verification; compare by source before release. A short official-source link audit does not establish that individual providers answer calls, operate now, or have funding.

Several secondary fields, including hours, operator identity and eligibility, remain sparse. Do not enable Open Now or treat coverage as capacity or demonstrated use. Review terms and live details before public launch.

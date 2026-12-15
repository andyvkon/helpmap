# Session 19: Cook County food assistance

- Actual backup start (UTC): 20261215T084937Z.
- Purpose: close a genuine coverage gap in emergency groceries around the original pilot area, without reclassifying SNAP retailers or copying a commercial directory.
- Sources: primary operator pages from [Wheeling Township](https://wheelingtownship.com/food-pantry), [Elk Grove Township](https://elkgrovetownship.com/social-services/food-pantry/), [Hanover Township](https://www.hanover-township.org/departments/human-services/food-pantry), [Township of Schaumburg](https://schaumburgtownship.org/services/food-pantry/), [Maine Township](https://files.mainetown.com/departments/food_pantry/index.php), [Self-Help Closet & Pantry](https://www.selfhelppantry.org/), and [Faith Feeds](https://faithfeedsfp.org/get-food/). Public facts were rewritten in original text from the operators; neither provider images nor third-party directory exports were copied. No operator contact or blanket licensing approval.
- Coverage: six new point candidates and one address-review-only record. Exact Census street, city, ZIP and county agreement is required for a point, not rooftop verification. Maine Township's published address was not matched by Census and remains off-map. Geocoded Palatine Township was already present and was not added again. SNAP retailers were not counted in this category.
- Access distinctions: appointment vs. walk-in, donations vs. client services, township eligibility and limited visits. Faith Feeds lists two service-area descriptions; contact required when uncertain. The Des Plaines holiday notice is carried as text, not a promise of availability.
- Reproduction: run Python module scripts.sources.build_cook_food_intake with the facts TSV and Census CSV under documentation/data/inputs, a new CSV output, and --checked 2026-12-15. Stage via scripts.stage_us_resources. Nothing writes to the production database.
- Review UI: the private Cook County queue now shows source-listed hours and eligibility, with a neutral fallback when missing.
- Data results: Illinois gains six map candidates (4,292 → 4,298). National staging: 71,172 review rows, 65,757 map candidates, 3,022 off-map referrals, and 2,393 address reviews. Default gate withheld all 71,172. No public or verified-count increase.
- Remaining: confirm actual intake and coverage, update seasonal/holiday exceptions, and resolve the Maine Township road match from an authoritative alternate source. No timetable or general availability is guaranteed.
- AI-assisted implementation: Andrii prioritized high-quality Illinois data and the assistant compiled, implemented, and tested this cohort.

## QA evidence

- Existing Palatine coordinates exactly reproduce the Census street-range response; assign Cook County to that same record, without a duplicate intake row.
- Application tests: 52 passed. Sources: 38 passed, 1 conditional skip.
- After six dataset-wide duplicates were rejected, full isolated import created 65,751 draft rows; reimport inserted none.
- Local Chromium 1280×840 and 390×844: seven food cards display eligibility, unresolved Maine Township never appears, and there is no horizontal overflow. See cook_food_1280.png and cook_food_390.png in the evidence folder. This does not represent a physical device test.
- Commit hashes are available in the accompanying Git history.

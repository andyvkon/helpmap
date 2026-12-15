# HelpMap development roadmap

## Implemented locally in the overnight branch

Draft source staging, bounded map search, mobile drawer fix, source provenance and review queue, protected aggregate statistics, quality audit, local performance evidence and a repeatable test suite. See the dated individual reports and actual Git history.

## Next: controlled data pilot

1. Approve source reuse and retention by source. Start with a narrowly verified Cook County cohort rather than bulk-publication.
2. Confirm current contact/eligibility/hours across representative locations. Integrate stable organization identities and expand the optional conservative Census GEOID coverage.
3. Validate the mobile drawer on physical iOS and Android hardware, check real VoiceOver/TalkBack workflows and commission an independent accessibility review before any compliance claim.
4. Set production OS and dependency patch cadence, restricted administrative identity, HTTPS/observability, storage tests, backups and recovery rehearsal. Do not schedule production updates before approval.
5. Expand true location coverage for sources still referral-only; track freshness and source reliability as well as geography.
6. Add anonymized outcome measurement only after a privacy review; distinguish resource coverage, app usage and actual people helped.


### Housing data release boundary

HUD public housing authorities and counseling offices are housing-assistance leads, not overnight beds. The portable review rebuild places them in Affordable housing and keeps their service type. The emergency shelter category has a directory referral and no vetted point inventory in this review snapshot. Prioritize public, up-to-date intake referrals; do not scrape protected residential addresses or imply availability.

### Priority-state intake checkpoint

The priority expansion for IL, TX, NV and CA adds SNAP grocery redemption, individually reviewed dental sites, and VA health care points in draft form. All four states were previously present; the change is greater listing density and two additional service categories with points plus veterans coverage, not coverage of four new states. See `Priority_State_Storefront_Expansion.md`, the session notes, and the verified aggregate JSON in the review kit. All agency approvals, direct public contacts, physical-device acceptance and live data checks remain separate release steps.

### Illinois utility intake pilot

Session 13 replaces a national bulk-data shortcut with individually reviewed application leads in Cook and DuPage counties: seven approximate Census matches and four public addresses awaiting geocode resolution. Keep this cohort private until operational and reuse checks pass. Next, reconcile direction and number discrepancies directly with municipal GIS or the provider; do not infer a pin from a matching street name alone.

### Keyboard and contrast follow-up

The search field boundary, advanced-category keyboard focus and detail labels now meet the measured spot-check contrast thresholds. Preserve this regression test. Before public rollout, review real map imagery, viewport zoom, OS forced colors and VoiceOver/TalkBack in person.

### Nevada utility and legal intake pilot

Session 15 adds 13 privately staged service points and two phone-only referrals where authorities disagree about addresses. Never display a geocoded point simply because the address is valid: it may be a stale intake location. Confirm program-at-address before launch.

### Texas utility intake and current-availability check

Session 16 established a Dallas / Travis County core of three private points and three current no-map referral routes. Three programs with paused intake were left out; four addresses await coordinate reconciliation. Before public release, reconfirm funding and appointments at each site, including any reopening notice.

### California energy assistance routes

Session 17 stages eight locations with source-specific intake context and four non-map referrals. Add independent operator confirmation and a freshness schedule before publishing. Do not portray application drop-off as staffed application processing.

### Cook County pilot review queue

Session 18 adds a read-only export for 14 first-pass candidates in six service categories. Review source reuse rights and operator-level availability independently. Do not use the shortlist as approval or publish it as a new directory.

### Cook County grocery access

Session 19 separates real pantry access from SNAP retail and donation hours. Keep seven independently sourced new contacts private (six mapped drafts, one unresolved). Reconcile Maine Township through an authoritative location source and confirm operator eligibility and holiday access before publication.

### Texas food pantry intake and large-source next steps

Session 20 adds three operator-listed food pantries in Dallas and Austin, retaining one address-conflict case as phone-only. Next advance the scarce categories using official state and federal datasets. The California DHCS register is a distinct substance-use cohort, not general mental health; filter out residential or otherwise restricted locations and check program-code definitions before staging. Keep protected shelter locations off the public map.

### Nonresidential substance use treatment

Session 21 introduces the separate translated filter and privately stages California DHCS certified NON programs only. Continue with verified public operator intake, freshness checks, and other state or federal sources. Do not merge into general mental health, label residences, or infer free care from certification.

### Public learner and job-seeker intake

Session 22 adds nine Chicago adult education locations and two San Antonio job centers. Keep training-program listings distinct from public intake points and verify exact source-level reuse before importing bulk files. Continue with local operator cohorts where a national authorization is unavailable.

## Session 23: Texas WIC clinic pilot

Added 13 source-linked fixed WIC enrollment clinic candidates in three Texas counties. Kept eight unresolved addresses off-map, excluded mobile and closed sites, and did not count store vendors as clinics. See the Session 23 report for evidence and limitations.

## Session 24: Nevada disability employment intake

Added the first two disability-service map candidates, both state vocational rehabilitation district offices. Entry points explicitly link to the state application and accommodation instructions. An additional map category does not mean nationwide coverage within that category.

## Session 25: California state rehabilitation offices

64 general vocational rehabilitation office candidates passed address and county checks across 36 California counties. 12 disputed addresses were held without pins. The intake card links to the current state instructions, not an unavailable application portal.

## Session 26: independent delivery rehearsal

Clean standalone unpack and startup passed without GitHub or an inherited database. Use Overnight_Reconciliation.md for the consolidated before/after and current category counts.

## Session 27: Texas vocational rehabilitation district pilot
Added six exact-matched service leads in four Alamo-region counties. Three unresolved addresses stayed off-map. Intake links identify the Texas program, not the California or Nevada equivalents.

## Session 28: final two-engine mobile regression

40/40 controlled browser cases passed. The original screenshots and raw logs accompany the handoff; schedule separate real iOS and Android acceptance on controlled staging before launch.

## Session 29: dietary access and rent intake gaps

Prioritize states without public pantry points and the smallest jurisdiction totals, with separate metrics for real intake, provider directory, and address exceptions. Use the IDHS Homeless Prevention list to confirm applicant-facing locations with current providers; keep the Supportive Housing program separate. Extend Delaware intake by verifying each remaining center and use NYC HRA partner leads after a source-use decision.

## Session 30: compare every state and category to 100

Use coverage_100_by_state.csv to report gaps. Prioritize adding one genuine applicant-facing location to a zero cell, then scale with sanctioned reusable directories. SSA supplies broad public Social Security office coverage only; the thresholds use independent counts, never nationwide totals.

## Session 31: food and dental intake in low-count states

Six grocery sites and five dental sites cleared exact address and county checks across five states; five exceptions remain off map. Finley uses SMS-only appointment intake and must never display that number in a call button. Keep improving sparse categories, using the per-state matrix as a measure rather than gross volume.

## Session 32: adult education and rent intake in five low-count states

29 adult education sites and three Vermont General Assistance intake offices cleared the exact geocode and county check. Ten addresses remain review-only. Expand with official program and distinct in-person intake evidence; label each education campus by its own confirmed class offerings.

## Session 33: extend state rental-help office coverage

Delaware and Vermont yielded 15 additional public office candidates, with three Vermont addresses held without pins. The closed Milford Annex was excluded; Smyrna's current address is recorded. Expand only with program-level evidence and individual public intake locations.

## Session 34: Wyoming priority and first public emergency shelter candidate

Six Wyoming points cleared the geographic checks including the first national draft candidate classified as public emergency shelter intake. Eight other records were held for geography or seasonal schedules. Never add confidential shelter locations. Prioritize additional current public shelter intake and sanctioned local food and education sources.

## Session 35: public emergency shelter and pantry expansion

Six public-intake shelter points in Wyoming, North Dakota and Vermont. Two new pantry sites and the corrected Laramie pantry join the draft map. Preserve intake-versus-overnight distinctions, hold conflicting addresses, and never include confidential shelters.

## Session 36: priority zero categories and service taxonomy

Refugee support, transportation and financial assistance now have initial draft pins in Illinois. Domestic violence gets a statewide hotline without a pin; discard withheld source addresses even in other categories. Prioritize American Job Centers, then launch Free Tax Preparation with explicit season dates and an IRS locator fallback. Keep food and clothing independently searchable; avoid organization-only grants in the resident directory.

## Session 37: workforce and free tax preparation

25 new workforce intake sites cleared the current address checks in WY, ND and IL. Continue with sanctioned statewide or federal workforce directory exports. Free tax preparation now falls back to the official IRS locator; five Illinois locations are listed for upcoming 2027 review, not active map points. Activate only after reconfirming season, public intake and address.

## Session 38: workforce intake in Vermont and Delaware

Added official state listings for 11 Vermont and four Delaware public job centers to the private draft. Keep state directory address checks, distinguish public in-person support from temporary job fairs and administrative-only sites, and label approximate street-range coordinates. Prioritize other states with no job-help pins before deepening existing coverage.

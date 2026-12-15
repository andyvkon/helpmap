# Session 15 — Nevada Public Intake

- Session: December 15, 2026, Chicago time; source review, snapshot and verification during the 00:47 wake.
- Objective: improve scarce direct utility and legal assistance coverage rather than add more retail records.
- Sources: [Nevada EAP offices](https://www.dss.nv.gov/contact/eap-office-north/), [northern sites](https://www.dss.nv.gov/contact/energy-assistance-intake-sites-n/), [southern sites](https://www.dss.nv.gov/contact/energy-assistance-intake-sites-s/), the state's current EAP application instructions, [Nevada Legal Services](https://nevadalegalservices.org/contact/), [Legal Aid Center of Southern Nevada](https://www.lacsn.org/what-we-do/direct-representation/immigration), and linked county pages.
- Implementation: normalized 18 individually assessed factual records. Postal and Census street-range matches, independently checked with Census county polygons, produced 13 point candidates in seven Nevada county-equivalents (nine utility and four legal). Three non-exact or missing results went to address review. Two contacts have conflicting county/state locations; the adapter discards the address and any exact-match coordinates, retaining the public phone and program link only. Pahrump excluded; no closed Yerington legal office, administrative headquarters, or protected addresses.
- Before / after: Nevada 650 → 663 point candidates. All-source staging: 71,143 private reviews, including 65,740 point candidates, 3,015 referrals and 2,388 rows awaiting address verification. No new published rows.
- Verification: 48 application tests and 32 source tests passed, one skipped. Default gate denies unapproved records. Source fields, exact Census replies, reachability caveats and the actual QA table screenshot are included.
- Modified files: scripts/sources/build_nv_intake.py and test_build_nv_intake.py, private staging allow-list, source register, roadmap and reference inputs. Local Git identifier in matching history entry.
- Limitations: publication permission, appointment status, applications in progress, funding and eligibility were not confirmed. No claims about legal representation or immigration outcomes. Next: confirm addresses with program and host before permitting a public pilot.
- AI-assisted development disclosure: Andrii Volivach set project objectives and state priorities; curation, code and verification were implemented with AI assistance.

Disposable SQLite: 65,734 draft rows after six duplicate rejections; zero inserted on repeat. Default gate blocked all 71,143. Production untouched.

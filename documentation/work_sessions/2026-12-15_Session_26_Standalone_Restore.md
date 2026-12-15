# Session 26 | Clean restore from the delivery archive

- Backup: 2026-12-15 12:17:58 UTC. Preserved the prior ZIP reference, exact-base bundle and standalone tar.
- Objective: prove that GitHub push access and an existing database are not required to start the review build.
- Extracted the Session 25 source tar into an empty Git-free directory. Created a separate Python 3.12 venv, installed both requirements files and started Uvicorn on loopback. The map, referral and statistics pages answered HTTP 200. Anonymous review statistics answered HTTP 401; authorized review answered HTTP 200. Fresh database showed zero public rows as intended. Secret values are excluded from evidence.
- QA: 52 application, 49 source and six county tests passed; one optional source test skipped. Isolated import rehearsed against the included dataset; no production database or deployment.
- Deliverables: consolidated chronology-ready comparison, full category reconciliation and screenshot of the actual clean-start dashboard. Linux cloud only, not a Windows or physical device test.
- AI disclosure: priorities and constraints set by Andrii; implementation and verification by the assistant.

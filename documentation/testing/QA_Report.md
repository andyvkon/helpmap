# HelpMap QA report

## Scope and isolation

Testing used the actual local FastAPI app backed by disposable SQLite databases. Browser engines were controlled by Playwright. Browser fixtures were clearly synthetic; source-integration tests separately imported actual draft candidate records. No tests operated on the live site or production data. The hosted GitHub Actions workflow was prepared but not run on GitHub.

## Recorded checks

- Python suite snapshot (Dec 15, 2026 UTC): 33 passed, 0 failed, 0 skipped. Includes endpoint, draft/public visibility, stale source review, coordinate/dateline, contacts, protected location withholding, status/index, secure admin behavior and refresh rollback tests. The forced adapter errors in two retry test iterations are expected test fixtures, not failed cases.
- Source unit tests at the same checkpoint: 18 passed, 0 failed, 0 skipped. Check subsequent run logs for additional sources.
- Initial paired accessibility matrix: 14/14 profiles Chromium and 14/14 WebKit, including ten requested sizes and four landscape views. Localization integration required a case-specific adjustment for the English ZIP label; targeted combined checks isolate this from layout.
- Automated accessibility: 34 axe runs, zero detected violations for the tested states. Manual contrast was flagged incomplete in some regions. This is not a WCAG conformance statement.
- Physical iPhones, Android, VoiceOver/TalkBack, real software keyboard and real safe-area transitions: not tested.

The delivery archive is the authoritative source for exact timings, versions, screenshots, and the last integrated retest status. Passwords, tokens and user data are absent from screenshots.

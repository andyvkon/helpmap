# Session 28 | Final mobile verification

- Backup started: 2026-12-15T13:18:27Z (UTC). The Session 27 standalone source and Git bundle were retained.
- Goal: repeat the ten requested device-size profiles in portrait/landscape (20 per engine) against the handoff application. Only QA documentation changed after the source under test.
- Result: Chromium 20/20 and WebKit 20/20. iPhone 14 portrait and landscape passed; Chromium exercised a browser-level touch swipe and WebKit used keyboard End for scrolling because its WebKit touch-swipe interface is unavailable. Both used emulated touch taps where applicable and exercised reachable category controls.
- Automated scenarios include ZIP search, result filtering over seven controlled test categories, card opening, focus return, Escape, local map controls, empty-state links and selected error/reflow paths. Maps used cached Leaflet with controlled stubs; screenshots are actual local UI screenshots, with synthetic QA fixtures not counted as real resources.
- Evidence: 50 original PNGs, engine logs and the JSON pass matrix under evidence. No physical device, native iOS keyboard/safe-area behavior, hardware pinch, Safari on iOS, imagery, or broadband/cellular performance tested. This pass does not certify WCAG compliance.
- No data changes or deployment. Aggregate data and the 108-unit-test pass count remain as reported in Session 27. Browser cases are counted separately.
- AI disclosure: Andrii specified the device acceptance requirements; testing and report preparation were AI-assisted.

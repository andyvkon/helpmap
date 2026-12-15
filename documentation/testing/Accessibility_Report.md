# HelpMap accessibility and responsive test report

Session: December 15, 2026 UTC (evening of December 14 in Central time).

**Result:** Chromium 14/14 viewport profiles; WebKit 14/14.
**Automated accessibility:** 34 distinct axe-core 4.10.3 scans, 0 detected violations across the recorded scans.
**Manual follow-up from axe:** color-contrast. This is not a WCAG compliance certification.

## What changed

- The search panel is one scroll area. Category controls and resource results remain reachable on short screens.
- The resource list comes before the map in keyboard order. A focus-visible skip link jumps directly to the results heading.
- Search is a labeled form. The seven category filters expose their selected state. Search progress is announced through a status element.
- Resource details receive keyboard focus, close with Escape or Back, and return focus to the original record. Closed cards are inactive.
- Controls have clearly visible focus styling; touch zoom targets are at least 44 px in the checked mobile profiles. The app honors a reduced-motion preference in CSS and map movement.

## Browser evidence

| Profile | CSS size | Chromium | WebKit |
|---|---:|---|---|
| iPhone SE | 375 × 667 | Pass | Pass |
| iPhone 14 | 390 × 844 | Pass | Pass |
| iPhone 14 Pro Max | 430 × 932 | Pass | Pass |
| Android phone | 360 × 800 | Pass | Pass |
| Large Android phone | 412 × 915 | Pass | Pass |
| iPad | 768 × 1024 | Pass | Pass |
| Large tablet | 1024 × 1366 | Pass | Pass |
| Laptop | 1366 × 768 | Pass | Pass |
| Desktop | 1920 × 1080 | Pass | Pass |
| Large desktop | 2560 × 1440 | Pass | Pass |
| iPhone SE landscape | 667 × 375 | Pass | Pass |
| iPhone 14 landscape | 844 × 390 | Pass | Pass |
| Android landscape | 800 × 360 | Pass | Pass |
| iPad landscape | 1024 × 768 | Pass | Pass |

Each passing profile tested all seven filters with an isolated FastAPI instance and a temporary SQLite database. The temporary database contained seven explicitly synthetic published records, plus one draft that must not appear. The existing ZIP lookup was stubbed at the browser boundary; the nearby search API itself was real. No full resource dataset was requested on initial load.

Each profile also checked clipped/page-wide overflow, placement of the location control, visible keyboard skip focus, keyboard and pointer/touch category activation, resource details, Escape, return focus, and closed-card inactivity. Short Chrome touch profiles used browser-level swipe input. WebKit touch taps were exercised; its Playwright WebKit mode lacks the needed swipe API, so short WebKit panels were scrolled with a real keyboard End input instead. Screenshots are unretouched, actual browser captures. The deterministic accessibility matrix intentionally disables external base-map tiles.

A separate iPhone 14 emulation checked visible zoom controls, zoom by tap and keyboard, at least 44 px hit areas, and simulated location recenter in both engines. Chromium also passed a browser two-finger pinch (map zoom 13 to 15). The desktop reflow stress case used a 960 × 540 CSS viewport and explicitly enlarged controls/text to 20 px as an approximation of zoom; it was not native browser UI zoom.

The original defect was reproduced at 390 × 844: 745 px of drawer contents in a 403 px area with overflow hidden. The last category extended to viewport Y=1125, while the original drawer ended at Y=834. In the new browser checks the panel scrolls and all categories can be reached without panning the map.

This review used Chromium and WPE WebKit emulation, not a physical handset or Apple Safari. Physical safe-area behavior, the iOS software keyboard, VoiceOver/TalkBack, OS text settings, and real location-permission prompts still need device checks. Synthetic fixtures are not actual aid providers, and these tests do not verify live resource availability or the production deployment.

## Included evidence

- In each required viewport: named Chromium and WebKit PNGs for passed profiles.
- iPhone 14 before/after, focus, drawer scroll, source-backed fixture details, and missing-results directories.
- Real Git diff excerpts and browser diagnostic logs. Third-party tiles were not a dependency for the assertions.

## Backup checkpoints

- 20261215T032435Z before-accessibility-edit: frontend and test snapshots with SHA-256 manifests.
- 20261215T032630Z before-expanded-browser-tests: frontend and test snapshots with SHA-256 manifests.
- 20261215T032707Z before-contrast-and-matrix: frontend and test snapshots with SHA-256 manifests.
- 20261215T032805Z before-zoom-and-geolocation-qa: frontend and test snapshots with SHA-256 manifests.
- 20261215T032831Z before-backend-regression: frontend and test snapshots with SHA-256 manifests.
- 20261215T033035Z before-locale-test-compatibility: frontend and test snapshots with SHA-256 manifests.

## Session 14 targeted contrast and keyboard spot check

The measured ZIP input boundary improved from 1.36:1 to 4.29:1 at iPhone 14 size. Resource detail text labels improved from 4.20:1 to 7.21:1 against a deliberately bright map backdrop. Native category summary focus changed from 1 px / 1.32:1 to 3 px / 11.17:1. A desktop-size Chromium run independently exercised the same states. The real local UI confirmed skip-link and Escape focus transfer. See Session 14 for assumptions, procedure and screenshot evidence. This does not establish WCAG conformance.

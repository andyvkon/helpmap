# Mobile and cross-device regression

The original 390×844 iPhone 14 emulation reproduced a drawer with hidden overflow, an unreachable end of the category list and no usable panel scroll. The revised drawer makes controls and results reachable, keeps the map behind it, and supports narrow/tall and short/wide layouts.

The Playwright regression loads the actual local FastAPI entry point with an isolated SQLite database and fixtures. Compare archived WebKit and Chromium baseline/after captures and structured browser logs. Device profiles are emulated. Exact iOS chrome transitions, VoiceOver and physical on-screen keyboard behavior require device acceptance testing. Published demonstration data is not loaded from production during these runs.

## Final handoff recheck (Session 28)

Chromium and WebKit each passed all 20 profiles on the final application code (40 browser cases total). The iPhone 14 simulated portrait and landscape checks passed with Chromium touch scrolling, WebKit keyboard scrolling, and touch taps for supported controls. Physical iOS checks remain pending. The evidence directory holds the original screenshots and exact engine logs.

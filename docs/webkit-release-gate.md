# WebKit staged QA

Add an independent parallel WebKit (Playwright 1.62.0) job using exactly the
same integrity-pinned Leaflet, MarkerCluster and axe-core files as Chromium.
It exercises the existing multi-viewport mobile layout and geographic map-area
regressions in WebKit, captures genuine isolated synthetic screenshots, and
becomes an additional Staging deployment prerequisite. No production release
action or policy change. The tests deliberately substitute browser events where
Playwright WebKit has no Chromium CDP, so this is WebKit engine emulation, not
actual physical iPhone/Safari hardware, real touch or VoiceOver acceptance.
All existing Chromium and Python gates remain unchanged.

# Public review localization (EN / ES / UK / RU)

The Community and Independent Professional Reviews interfaces now use the shared,
existing HelpMap language preference `helpmap.language`, initially English even when
the browser has a different locale. Fixed labels, headings, filter options, expert
dimensions, state messages, and verification descriptors are translated. Authored
review content and submitted names, organizations, credentials, methods, and URLs
are kept as supplied and rendered with text nodes. No additional user data is collected.

Publication consent, identity publication consent, and independent private
evidence-use consent remain separate, opt-in controls; no language switch changes
their state. The original English privacy and consent wording is available in an
English-marked expandable section alongside the translations. Translation text is
intended to aid understanding, not replace independent legal review of consent wording.
The review API keys, enum values, and retry UUID behavior are unchanged. A language
switch rerenders locally from the already-loaded responses, without refetching reviews
or discarding typed form data.

## Reproducible checks

At repository root:

```bash
node --check web/helpmap/reviews.js
node --check web/helpmap/i18n.js
node tests/reviews_localization_unit.cjs
python -m py_compile tests/reviews_localization_browser_check.py
# On CI with actual Playwright Chromium installed:
python tests/reviews_localization_browser_check.py
```

The Node harness runs the actual shared i18n and review scripts with isolated synthetic
DOM and intercepted network mocks. The hosted Chromium test exercises both public routes
on mobile and desktop, all four languages and persistence, resource-specific review links,
original content with an XSS-like marker rendered as text, fixed controls and consent
semantics, and exact synthetic payload/retry UUID comparison. It mocks every GET and POST
to the reviews API and aborts external requests: no real review is submitted. Existing
security and accessibility gates remain unchanged. Browser and screen-reader acceptance
requires actual hosted results; syntax/Node alone is not a full browser test.

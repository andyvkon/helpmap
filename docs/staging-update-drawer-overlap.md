# Staging Updates control respects the compact search drawer

Owner requested that the staging Updates button disappear like map zoom controls
as the Apple Maps-style search sheet expands. On compact layouts the button
is layered beneath the sheet and a ResizeObserver checks physical intersection
during size changes/drag animation. Covered buttons are invisible and do not
accept input. The deliberately opened update history remains visible until the
sheet covers its top, then returns when uncovered; its expanded/collapsed session
preference and release data are not changed. If focus was inside a newly covered
element, it moves to the existing green drawer toggle. Desktop behavior, green
button's two-state action, swipe and map attribution are unchanged.

Hosted fixture uses actual history widget/stylesheet with compact drawer geometry:
tests peek, intermediate drag height, full/half/peek, hidden focus transfer,
open history restoration, and public-host isolation. Existing full map Chromium
swipe tests also remain. Local JavaScript/Python syntax and geometry checks are
not a physical iPhone or live authenticated acceptance claim.

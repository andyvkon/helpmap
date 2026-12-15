# Favorites on this device (restricted pilot)

From a published public map result, explicit saving is available only for federally listed Job Corps centers. The guard checks category, the Job Corps official directory as source, a recognized public center title and a center subdomain of jobcorps.gov. Exact URL paths, fragments and query parameters are discarded. General shelter, medical, legal and other sensitive resources are not eligible for this first pass. The public map does not expose this feature for draft or admin rows.

Save writes only the public name and official website, never a search, ZIP, location, contact notes, account or timestamp. Browsing and opening details do not write to storage. No request is sent to sync favorites. As with other local browser data, anyone sharing the browser profile can see them. Both the addressable favorites page and map detail control explain this. Remove an item or select Clear all favorites; updates propagate to other open tabs in the same profile. The storage cap is 40.

Favorites can be opened from the links near the map footer. The favorites page and its static files were not added to the offline worker allowlist. Working offline or installing on a physical device is not part of this pilot. The map and saved entries do not claim current hours or eligibility.

Browser verification with a synthetic, isolated dataset:

```sh
python tests/favorites_browser_check.py --leaflet-cache /path/to/pinned-leaflet-assets --screenshot /tmp/helpmap-favorites.png
```

The screenshot depicts a test fixture and never contacts its provider URL.

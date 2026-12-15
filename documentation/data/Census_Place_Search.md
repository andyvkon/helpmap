# City and state search

HelpMap defaults to ZIP search. “Search by city and state” is a separate option; “Search this area” still requires an explicit action after panning the map.

City search uses the 2026 U.S. Census [National Places Gazetteer](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html), with 32,363 representative points across the 50 states, District of Columbia, and Puerto Rico. These are the Census-provided point coordinates, not city boundaries, city centers calculated by HelpMap, or resource locations. The search radius can include resources across municipal or state boundaries. Not every postal or informal place name appears as a Census place. If the state has more than one place with the same name, HelpMap asks for a ZIP or map search instead of guessing.

Each state partition contains only official geographic place names and public representative points. HelpMap loads it only after form submission. The city text is matched in the browser and is not sent to a geocoding company or stored. The nearby endpoint receives the public point coordinates, selected distance, and categories. ZIP search retains the original geocoder. Browser memory caches public place partitions for the current page; the service worker does not cache searches or location data.

To reproduce the reference files, obtain [the original Census ZIP](https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_place_national.zip), then run:

    python scripts/sources/build_census_place_index.py 2026_Gaz_place_national.zip web/helpmap/data/census-places

The builder checks SHA-256, record counts, and coordinate bounds. Review sources, schema, and state/name lookups before switching vintages.

# HUD assisted rental property staging

This is an affordable-rental discovery dataset, not emergency or overnight shelter. Nothing was added to a live database or published. HUD’s contract status is an administrative record, not building vacancy, waitlist status, individual eligibility, rent, or application availability. For those questions users should check the property and the [HUD Resource Locator](https://resources.hud.gov/app/MainMenu/HrlMainMenuView.html).

## Source and reproducibility

- [HUD Multifamily Assistance & Section 8 Database](https://www.hud.gov/hud-partners/multifamily-assist-section8-database): two official sheets dated 2026-12-01, joined on the HUD property ID. Kept properties with positive source assisted units and an Active contract with effective/expiration dates covering the snapshot. This is intentionally a subset of all forms of HUD-assisted housing, not a list of every LIHTC, voucher, or public housing development.
- [HUD official Multifamily Properties – Assisted geospatial layer](https://catalog.data.gov/dataset/multifamily-properties-assisted-national-geospatial-data-asset-ngda). ArcGIS layer metadata includes mixed vintage labels across service/feature descriptions. The separate `geo_layer_updated` field identifies the layer edit date, not a new site visit or a source refresh confirmation. Points must match the fresh property's normalized street, state, and ZIP. If older coordinate records materially disagree, the fresh address stays unmapped. HUD precision is preserved as metadata. Only the interpolated rooftop code contributes coordinates to the map; ZIP+4 centroid records retain an address and geocode precision label but no map coordinates. An interpolated rooftop is still not guaranteed to match a precise entrance or building.
- Property name/address and on-site public property phone only. Owner/manager names, contact details, internal records, and demographic fields are not included. Excluded hospitals, nursing homes, assisted living, board-and-care, and apparent group homes or sensitive address types; not a guarantee that all review is complete.

```sh
python -m pip install openpyxl
python collect_hud_housing.py --date 2026-12-01 --output staging
python test_hud_housing.py
```

The workbook links are rolling; the parser checks workbook metadata against the requested snapshot date and stops on mismatch rather than silently using later data. For the saved December files, add `--raw raw`. Keep raw inputs and recovery backups out of report/repository delivery. Only share the normalized CSV, source notes, checks, and evidence. Source use terms are published by the HUD public ArcGIS item; HUD disclaims warranty and responsibility for mistakes. No providers were contacted.

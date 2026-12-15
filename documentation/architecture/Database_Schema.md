# SQLite schema and operational notes

| Area | Tables / records | Role |
|---|---|---|
| Resource table | `grants` | Legacy table name for a displayable resource. Includes title, category, location, summary, contact and source fields, `draft` / `published` status, verification-date marker and import timestamp. |
| Provenance | `resource_source_records` | Unique source-name / source-record-ID pair, normalized source snapshot, optional review flag, and resource ID. |
| Refresh review | Review/staging tables in the refresh script | Source-ID fingerprints and change events. No published rows are altered by a refresh preview or queue apply. |
| Statistics | Derived SQL aggregates | Public data counts published records; administrative scope includes draft totals without row-level details. |

```mermaid
erDiagram
  GRANTS ||--o{ RESOURCE_SOURCE_RECORDS : "has source observations"
  GRANTS {
    integer id PK
    text title
    text category
    text status
    real lat
    real lng
    text source_record_id
  }
  RESOURCE_SOURCE_RECORDS {
    integer id PK
    integer resource_id FK
    text source_name
    text source_record_id
    text raw_data
    integer needs_review
  }
```

The new `(status, lat)` index narrows nearby queries before exact great-circle filtering. Existing indexes continue to serve status and source lookup. County GEOIDs are optional approximate enrichments from Census polygons. Reliable organization IDs, translated eligibility and reliable standardized schedules are not guaranteed by current sources. A repeated import is idempotent for matching records. Cross-source co-location is not proof of an organization duplicate.

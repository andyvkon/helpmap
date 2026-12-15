# Data flow and quality gates

```mermaid
flowchart TD
  A[Source URL and retrieval timestamp] --> B[Download source snapshot]
  B --> C[Normalize schema and determine category]
  C --> D[Address, provenance and coordinate checks]
  D -->|valid point| E[Draft map candidate]
  D -->|missing geocode or stale/temporary| F[Manual address review]
  D -->|service area, program page or hotline| G[Non-map referral]
  E --> H[Repeatable SQLite draft intake]
  H --> I[Privileged moderation and provider verification]
  I -. explicit human-approved publication .-> J[Public search]
  B --> K[Refresh comparison with prior keys and fingerprints]
  K --> L[New, changed, disappeared, reappeared review queue]
```

Source snapshots and derived counts are distinct artifacts. A withdrawn feed item opens a review event; it never directly closes a service. Screenshots from local QA and generated audit charts are identified by their distinct evidence captions.

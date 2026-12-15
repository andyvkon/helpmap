# Offline pre-publication gate
Use this check before considering any HelpMap staged physical point for a manual release. It reads the exact staged `resource_review.csv` and two separate, locally maintained decision ledgers. It is a **read-only preflight**: no network, provider contacts, database access, row exports, or publication. Running it without both approvals denies every record. A green local report is not permission to publish and is not itself proof of a license or provider confirmation.

## Review sequence
1. A reviewer records a time-bounded **source reuse decision** for the exact staging input filename, publisher name and source URL (without only the fragment). Review the rights for public row redistribution, not mere dataset access. No wildcards or missing expiry. Add separate source approval entries if a file carries multiple exact source URLs. Public agency terms, dataset-specific terms and third-party contributions must be distinguished; use the project distribution gate's held sources as examples, not automatic approvals.
2. An authorized human checks the **specific row**, its physical public address, contact channel, active service, intake and eligibility. Do not use feed-level dates, a geocoder, website HTTP success, automated labels or unknown intake as a substitute for human confirmation. Use public-page evidence and no private reviewer data or notes. Record a stable internal reviewer ID and the UTC date. The tool does not contact the provider, fetch evidence, or verify the identity of the human attesting.
3. Keep both ledgers outside Git and public bundles. Run from the repo root using the current UTC day by omitting `--as-of`. A strict invocation exits with status 3 when a row is blocked or an input is empty. Without strict mode it exits zero after creating an audit report even if all rows are blocked.
4. Do not export blocked records. Eligible entries are **opaque hashes and logical CSV row numbers only**. In a separate manual approval process, reconcile the staging file and select individual records shown eligible; this tool provides no publishing action. Keep the source/row snapshot immutable from the review through that review process.

```bash
python -m scripts.release_gate fingerprint ./private/resource_review.csv --row 1
python -m scripts.release_gate report ./private/resource_review.csv \
  --sources ./private/source_reviews.json --reviews ./private/record_reviews.json \
  --fail-on-blocked > ./private/release_audit.json
```

Row numbers are one-based *logical* data records excluding the header; quoted embedded newlines do not change the numbering. The record hash binds to the schema-tagged full normalized staging row except upstream `input_row`; changes to the source, retrieval date, contact, location or content require a new row review. Source matching is exact and cannot be shared across different source filenames, publishers or URLs; record-specific page fragments do not split the same dataset. Ambiguous duplicate source/record/category identities are blocked even if both otherwise qualify.

## Ledger schema (examples only; use real human decisions, not generated approvals)
Both files are JSON arrays of objects. `[]` is the right initial value for each. Decision values are `approve`, `hold` and `deny`. Duplicates, conflicting keys and malformed input are errors. These illustrative fields are **not** real findings or a suggested default approval.

- **Source ledger:** strings `input_file`, `source_name`, `source_url`, `decision`, `reviewer`, `approved_on`, `expires_on`, `reuse_basis`, and `rights_evidence_url` (HTTPS). An affirmative record additionally needs JSON boolean `public_row_reuse_permitted: true`.
- **Record ledger:** strings `record_fingerprint`, `decision`, `reviewer`, `reviewed_on`, `intake_evidence_url` (HTTPS), `intake_mode` (`walk_in`, `by_appointment`, or `contact_first`), `intake_notes`, and `eligibility_summary`. It additionally needs JSON booleans `public_address_confirmed`, `public_contact_confirmed`, `current_service_confirmed`, and `eligibility_confirmed` all true, and `contains_sensitive_data` false. The evidence and notes stay in the private ledger, not in the report.

The gate applies a 30-day maximum row-review age, a 366-day maximum age for retrieval and stated source revision, and requires the row review not to predate retrieval. Dates in the future, unknown or unparseable required dates, stale sources, non-points, protected domestic-violence listings, suspected private locations, ambiguous duplicates and incomplete map/contact fields are held. A known closure, inactive listing or temporary flag also holds. A blank source revision may be accepted only alongside recent retrieval and explicit record confirmation; a known stale revision is never silently ignored. Rule checks supplement but cannot replace human review of semantics, confidentiality, precise address quality or terms.

`--as-of` is for reproducing past audit results, not for approving today's release. If exposing external reviewer ledgers to untrusted users, separately implement authenticated submission, signatures or immutable audit storage. Keep a controlled local reviewer process now.

# Staging intake compatibility contract (v1)

The external Staging queue worker and app review-intake API are separate release units.
Do not infer that a passing app CI or a new taxonomy automatically enables a worker
category. The manifest records reviewed queue fields, category subset, exclusions,
pending-only status and public-location subtype conditions; it is non-secret and
does not expose the operator's installed worker or credentials.

## Release gate (Staging only)
1. Run `python scripts/check_staging_intake_contract.py --app-only` and the
   normal app tests. A successful app-only result deliberately says
   `app_contract_match_queue_unverified`.
2. Before preparing previews for a changed category/header, obtain the current
   worker's reviewed non-secret source snapshot through an authorized operator.
   Run `python scripts/check_staging_intake_contract.py --worker-source /path/to/reviewed-worker.py`.
   Exit 1 = stop affected imports and review the drift. Exit 0 with
   `source_contract_match` is a **source-level** compatibility check, not proof
   of installed code, timers or API health. Record the exact installed worker
   digest and app release SHA independently. If a current snapshot cannot be
   obtained, leave those new categories on HOLD rather than assume compatibility.
3. Validate each exact candidate batch through the approved worker parser in an
   isolated test (no live writes), app Preview gate, and verify signed Preview
   receipts. Only then submit as permitted. A matching contract does not establish
   eligibility, data rights, no duplicates, installed state, or live database
   counters. Never bypass Preview, deduplication, backup or replay gates.
4. If the API declares optional source-reported hours, the report explicitly says
   `API optional hours declared; queue hours disabled`. V1 retains the fixed
   legacy 15-field worker CSV. Adding the optional triple requires a separate
   reviewed worker contract/version, parser tests and rollout. Do not send
   extra columns merely because an API can accept them.
5. New taxonomy or guard changes require intentional manifest review, including
   explicitly excluded categories. The API may safely support a wider set;
   this contract deliberately keeps legacy medical and affordable housing out
   of the current worker queue, and never permits protected categories.

The checker uses Python AST and literal matching only; it never imports or runs
app or worker code, invokes a server, obtains secrets, or installs anything.
It recognizes the current explicit declaration/guard shapes; refactors must
review/update the checker rather than introducing silent fallbacks. AST matching
is not a proof of control flow/security equivalence. The existing executable
parser and API tests remain mandatory. For public Production profiles, omit this
Staging-specific contract, checker, and its test together unless independently
approved; none is runtime code or a schema change.

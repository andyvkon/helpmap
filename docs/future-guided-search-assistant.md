# Future HelpMap guided-search assistant (staged design, not enabled)

Owner requested removing the Life Situation block from the map's public menu
to reduce complexity; the eight scenario mapping keys remain internal and
old explicit scenario URLs remain backwards compatible, selecting categories
without network location searches. Public Impact examples are explanatory
text, not a separate search widget. Ordinary search is the Beta priority.

Proposed optional compact assistant: start with an on-device deterministic
multilingual intent matcher (known intents such as job search, ESL, legal,
rent, food, utility, training and business support). User chooses categorical
filters and location explicitly, UI invokes the existing bounded HelpMap
search; no full database scan, invented listings or autonomous precise-location
access. A future model adapter may map a short prompt into a validated enum of
allowed category IDs and a structured optional ZIP/city; unrecognized intent
falls back to clarification/manual filters, never executes arbitrary commands.
No query until user chooses a location or explicitly grants Near Me permission.
No immigration/medical documents, personal identifiers or private shelter
addresses requested. Provider information and regulated eligibility remain
source-backed, not AI guarantees.

Keep model adapter disabled by default. Before connecting a paid external API,
owner reviews model/budget/data transfer and supplies scoped server-side secret;
no key in browser/Git/logs. Rate-limit prompt size and requests, cap tokens and
daily spend, set bounded timeout/fallback, and explicitly test cost, privacy,
abuse and inaccessible/unsupported languages. The map remains fully usable
without assistant or account. No external requests, deployment or expenses are
authorized by this design document.

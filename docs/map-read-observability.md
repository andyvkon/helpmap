# Private narrow map read observability

The existing Control Center previously mixed all API response latencies, including
fast validation rejections, unrelated APIs, and HTTP 429. The new fixed six
operation groups surface successful-response p95 upper histogram buckets, total
responses, 429 responses and exceptions. The success-only histogram cannot be
made faster by many quick 429 responses. Timings include the application admission
wait. Values are approximate, per application worker since startup, with explicit
above-60-second or unavailable behavior, not end-to-end browser metrics or an AWS
capacity guarantee. HTTP 429 is not proof of abuse.

The grouping allowlist matches the map-read capacity gate's exact GET routes.
Nothing retains a dynamic URL, raw query or geography, headers, identities or
visitor identifiers. No schema migration, new external service, new tracking,
automatic telemetry transmission or public metrics endpoint. Existing scoped
Control Center access and no-store/CSP remain unchanged. The dashboard uses text
nodes and clears all metrics when it clears authorization state. Existing UI data
without the new field displays unavailable rather than invented zeros.

Local isolated ASGI middleware and synthetic counter checks passed; hosted
integration tests exercise actual route grouping, protected summary, and dashboard
rendering. The full live authenticated Staging acceptance and actual production
performance remain separate gates.

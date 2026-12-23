# HelpMap Staging host monitoring
Follow-up to the opt-in Staging monitor. Apply the base monitor patch first; no app entry-point, service, or default deployment changes. Linux-only. This standalone runner is off unless HELPMAP_STAGING_HOST_MONITOR_ENABLED=1; Telegram separately requires HELPMAP_TELEGRAM_ENABLED=1. Current curator TASKS did not include a newer deployable monitoring specification; this cut covers aggregate local host and API readiness checks only.

## Safe setup
After approval, use a dedicated unprivileged staging-only account without DB credentials. Provision a mode-0700 private state directory. The root /srv/helpmap-staging must exist locally and not be a symlink; the command refuses to fall back to another disk, service, or URL. Run from repository root through a staging-only timer or operator shell:

    HELPMAP_STAGING_HOST_MONITOR_ENABLED=1 python -m scripts.staging_host_monitor --state /var/lib/helpmap-staging-monitor/host.json

Do not run both the base and host monitor as independent alert emitters for the same service. If enabling Telegram later, use the protected service environment, an authorized recipient and the base runbook; no secrets in Git, logs or chat. All alert bodies contain a fixed readiness/recovery statement only. Keep metric JSON in private operations logs. A sample every 5 minutes is sufficient for this coarse check.

## Signals and limits
- One-minute system load/logical CPU >= 1.5. This is normalized runnable/blocked load, not actual CPU utilization or a per-process metric. Available CPU may differ under affinity or cgroup limits; this is not a container monitor.
- Available host RAM or free space on the Staging filesystem <= 10%. No process names, user data, disk paths in output, or secrets.
- Loopback OpenAPI health failure or elapsed health check >= 1.5 seconds. The existing five-second per-I/O timeout and no-retry/no-redirect transport apply. Latency is a coarse one-shot local observable, not a strict end-to-end deadline or browser p95.
- Missing/invalid signals are explicit breaches, never silently interpreted as healthy. One aggregate alert on entering an unhealthy state; recovery occurs only when all signals are back. Base dedup limits repeated alerts and failures: >=15 minutes between any attempts and six hours between successfully sent outage reminders. No outage alert exposes which particular signal triggered it.
- Planned/held: remote uptime, real AWS host validation, service-specific CPU/memory metrics, telemetry retention policy and notifications beyond the fixed opt-in Telegram channel.

Tests: `python -m unittest discover -s tests -p 'test_staging*monitor.py'`. Seven new tests plus six existing passed locally. Tests used temp filesystem fixtures and mock API/Telegram, not the real Staging filesystem, AWS, live Telegram or Production.

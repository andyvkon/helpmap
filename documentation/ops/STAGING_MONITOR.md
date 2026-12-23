# HelpMap Staging monitor and optional Telegram notification

Standalone Linux/Python 3 command, not loaded by the application. It only probes the same loopback OpenAPI route checked by Staging deploy. A success indicates that the API is responding, not that database integrity, search correctness, browser access or Production is healthy. Output contains scope, a boolean health result, and the delivery status; no response body, credentials, addresses, or user information.

Default: disabled. After owner approval and review, run as a dedicated unprivileged account on the Staging host only. Provision a private mode-0700 state directory such as /var/lib/helpmap-staging-monitor; put no application/database permissions on its monitoring account. Example invocation (once per 5 minutes from a dedicated service/timer or cron):

    HELPMAP_STAGING_MONITOR_ENABLED=1 python3 scripts/staging_monitor.py --state /var/lib/helpmap-staging-monitor/state.json

Keep Telegram disabled for initial smoke tests. To enable delivery later, first verify the owner-approved bot and recipient and allow HTTPS to api.telegram.org. Configure HELPMAP_TELEGRAM_ENABLED=1, HELPMAP_TELEGRAM_TOKEN and HELPMAP_TELEGRAM_CHAT_ID using the deployment's protected service environment mechanism, e.g. a root-owned mode-0600 systemd EnvironmentFile. Do not put secrets in Git, shell history, command-line flags, chat or logs. Choose a private destination that has opted in; nothing in this patch provisions a bot, changes a server, or sends a message.

Alerts are fixed text, at most one attempt per 15 minutes, with repeated outage notifications no more often than every six hours after success. Recoveries respect the same interval and can be observed on a later poll. The Linux lock serializes runs, and state is replaced atomically. A failed send is reported by status only and can be retried after the interval. An invalid configuration/state is a local, redacted error. No HTTP redirects, automatic proxy routing or assertive resource counts.

Tests: python3 -m unittest discover -s tests -p test_staging_monitor.py -v. Six tests passed locally, with mocked network and temporary state. Neither a live Telegram call nor a deployed Staging probe was performed.

#!/usr/bin/env bash
# Owner-mediated activation AFTER approved Staging release and QA. Never run on Production.
set -euo pipefail
umask 077
[[ "$EUID" == 0 ]] || { echo "Run as server owner via sudo."; exit 1; }
[[ "${1:-}" =~ ^[0-9a-f]{40}$ ]] || { echo "Pass the exact deployed, QA-approved commit SHA."; exit 1; }
sha="$1"
app=/srv/helpmap-staging/app
private=/srv/helpmap-staging/partnership-private
db="$private/inbox.sqlite"
service=helpmap-staging.service
purge=helpmap-staging-partnership-purge
dropdir=/etc/systemd/system/helpmap-staging.service.d
drop="$dropdir/90-partnership-private.conf"
[[ "$(systemctl show "$service" -p User --value)" == helpmap-staging ]]
[[ "$(systemctl show "$service" -p WorkingDirectory --value)" == "$app" ]]
[[ "$(git -c safe.directory="$app" -C "$app" rev-parse HEAD)" == "$sha" ]]
systemctl is-active --quiet "$service"
[[ -f "$app/app/partnership_store.py" && -f "$app/app/partnerships.py" ]]
[[ ! -e "$drop" && ! -e "/etc/systemd/system/$purge.service" && ! -e "/etc/systemd/system/$purge.timer" ]]
[[ ! -e "$private" ]] || { echo "A prior private directory exists. Stop and inspect; do not overwrite."; exit 1; }
# Separate owner-only directory. No access to resource DB and no admin token.
install -d -m 0700 -o helpmap-staging -g helpmap-staging "$private"
cd "$app"
maint(){ runuser -u helpmap-staging -- env HELPMAP_PARTNERSHIP_DB="$db" /usr/bin/python3 -B -m app.partnership_store "$@"; }
maint init
maint backup-empty
maint check
[[ "$(stat -c '%a %U %G' "$private")" == "700 helpmap-staging helpmap-staging" ]]
[[ "$(stat -c '%a %U %G' "$db")" == "600 helpmap-staging helpmap-staging" ]]
[[ "$(stat -c '%a %U %G' "$private/before-activation-empty.sqlite")" == "600 helpmap-staging helpmap-staging" ]]
# Purge owns only the dedicated inbox, and does not need network or credentials.
cat > "/etc/systemd/system/$purge.service" <<'UNIT'
[Unit]
Description=HelpMap staging-only private partnership retention
[Service]
Type=oneshot
User=helpmap-staging
Group=helpmap-staging
WorkingDirectory=/srv/helpmap-staging/app
Environment=HELPMAP_PARTNERSHIP_DB=/srv/helpmap-staging/partnership-private/inbox.sqlite
ExecStart=/usr/bin/python3 -B -m app.partnership_store purge
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/srv/helpmap-staging/partnership-private
ProtectHome=true
RestrictAddressFamilies=AF_UNIX
UNIT
cat > "/etc/systemd/system/$purge.timer" <<'UNIT'
[Unit]
Description=Daily purge of expired private HelpMap staging inquiries
[Timer]
OnCalendar=daily
Persistent=true
Unit=helpmap-staging-partnership-purge.service
[Install]
WantedBy=timers.target
UNIT
chmod 0644 "/etc/systemd/system/$purge.service" "/etc/systemd/system/$purge.timer"
systemd-analyze verify "/etc/systemd/system/$purge.service" "/etc/systemd/system/$purge.timer"
systemctl daemon-reload
systemctl start "$purge.service"
systemctl enable --now "$purge.timer"
systemctl is-active --quiet "$purge.timer"
# Only now configure the already running staging service. Do not edit secret env files.
install -d -m 0755 "$dropdir"
cat > "$drop" <<'UNIT'
[Service]
Environment=HELPMAP_PARTNERSHIP_DB=/srv/helpmap-staging/partnership-private/inbox.sqlite
ReadWritePaths=/srv/helpmap-staging/partnership-private
UNIT
chmod 0644 "$drop"
recover(){
  echo "Staging activation verification failed; restoring prior staging environment."
  if [[ -f "$drop" ]]; then mv "$drop" "$private/disabled-partnership-activation.conf"; fi
  systemctl daemon-reload
  systemctl restart "$service" || true
  # Leave retention enabled and preserve the private directory.
  exit 1
}
systemctl daemon-reload || recover
systemctl restart "$service" || recover
ready=0
for attempt in {1..30}; do
  if curl -fsS --max-time 5 'http://127.0.0.1:8001/api/v2/statistics?scope=staging' >/dev/null 2>&1; then ready=1; break; fi
  sleep 1
done
[[ "$ready" == 1 ]] || recover
curl -fsS --max-time 5 -o /dev/null "http://127.0.0.1:8001/api/v2/partnerships/status" || recover
[[ "$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' 'http://127.0.0.1:8001/api/v2/admin/partnerships')" == 401 ]] || recover
maint check || recover
systemctl is-active --quiet "$service" || recover
systemctl list-timers "$purge.timer" --no-pager
echo "Staging private inbox activated. Empty backup, retention timer, integrity and unauthorized denial confirmed."
echo "No real proposal submitted. Production service and databases were not targeted."

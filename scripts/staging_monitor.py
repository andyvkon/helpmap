"""Opt-in, loopback-only HelpMap staging availability check."""
import argparse
import fcntl
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

HEALTH_URL = "http://127.0.0.1:8001/openapi.json"
MIN_INTERVAL = 900
REPEAT_INTERVAL = 21600


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, payload=None):
    # Do not proxy or follow redirects; do not log exceptions containing credentials.
    return build_opener(ProxyHandler({}), NoRedirect()).open(
        Request(url, data=payload), timeout=5
    )


def probe(opener=request):
    try:
        with opener(HEALTH_URL) as response:
            return 200 <= response.status < 300
    except (OSError, ValueError, TimeoutError):
        return False


def telegram_sender(token, chat, opener=request):
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]{20,100}", token):
        raise ValueError("invalid Telegram token format")
    if not re.fullmatch(r"-?[0-9]{1,24}", chat):
        raise ValueError("invalid Telegram chat ID format")

    def send(healthy):
        body = urlencode({
            "chat_id": chat,
            "text": "HelpMap Staging health check: " + ("recovered." if healthy else "unavailable."),
        }).encode()
        try:
            with opener(f"https://api.telegram.org/bot{token}/sendMessage", body) as response:
                return 200 <= response.status < 300 and json.loads(response.read(4096)).get("ok") is True
        except (OSError, ValueError, AttributeError, TimeoutError):
            return False
    return send


def decide(previous, healthy, now):
    last_status = previous.get("status")
    last_sent = previous.get("attempt_at")
    if last_sent is not None and now - last_sent < MIN_INTERVAL:
        return False
    return (
        (not healthy and (last_status is not False or now - last_sent >= REPEAT_INTERVAL))
        if last_sent is not None else not healthy or last_status is False
    ) or (healthy and last_status is False)


def monitor(state_path, check=probe, send=None, now=None):
    now = int(time.time()) if now is None else now
    state_path = Path(state_path)
    with os.fdopen(os.open(str(state_path) + ".lock", os.O_CREAT | os.O_RDWR, 0o600), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            try:
                state = json.loads(state_path.read_text())
                if not isinstance(state, dict):
                    raise ValueError
            except FileNotFoundError:
                state = {}
            healthy = bool(check())
            output = {"scope": "staging", "healthy": healthy, "notification": "off" if send is None else "suppressed"}
            if send is not None and decide(state, healthy, now):
                # Persist the attempt first, so failed or interrupted sends cannot spam.
                state.update(attempt_at=now)
                with tempfile.NamedTemporaryFile(mode="w", dir=state_path.parent, delete=False) as tmp:
                    json.dump(state, tmp)
                os.replace(tmp.name, state_path)
                if send(healthy):
                    state.update(status=healthy)
                    output["notification"] = "sent"
                else:
                    output["notification"] = "failed"
                with tempfile.NamedTemporaryFile(mode="w", dir=state_path.parent, delete=False) as tmp:
                    json.dump(state, tmp)
                os.replace(tmp.name, state_path)
            return output
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True)
    args = parser.parse_args()
    if os.getenv("HELPMAP_STAGING_MONITOR_ENABLED") != "1":
        print('{"scope":"staging","monitor":"disabled"}')
        return 0
    try:
        send = None
        if os.getenv("HELPMAP_TELEGRAM_ENABLED") == "1":
            send = telegram_sender(os.getenv("HELPMAP_TELEGRAM_TOKEN", ""), os.getenv("HELPMAP_TELEGRAM_CHAT_ID", ""))
        print(json.dumps(monitor(args.state, send=send)))
        return 0
    except (OSError, ValueError, TypeError):
        print('{"scope":"staging","monitor":"configuration_or_state_error"}', file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

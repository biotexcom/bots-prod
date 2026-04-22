"""Docker event watchdog — sends Telegram alerts on container crashes.

Listens to Docker Engine API via unix socket for die/oom events.
Sends alerts to Telegram error topic. Zero external dependencies.
"""

from __future__ import annotations

import html
import json
import logging
import os
import socket
import sys
import time
import urllib.parse
import urllib.request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("watchdog")

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = int(os.environ["ERROR_CHAT_ID"])
TOPIC_ID = int(os.environ.get("ERROR_TOPIC_ID", "0"))
WATCH_CONTAINERS = frozenset(
    os.environ.get("WATCH_CONTAINERS", "bot,api,postgres,caddy").split(",")
)

_TELEGRAM_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"


def send_telegram(text: str) -> None:
    """Send message to Telegram error topic. Best-effort."""
    payload = json.dumps({
        "chat_id": CHAT_ID,
        "message_thread_id": TOPIC_ID,
        "text": text,
        "parse_mode": "HTML",
    }).encode()
    req = urllib.request.Request(
        _TELEGRAM_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status != 200:
                log.warning("telegram_send_failed status=%s", resp.status)
    except Exception:
        log.exception("telegram_send_error")


def format_alert(event: dict) -> str | None:
    """Format Docker event into a Telegram alert message."""
    actor = event.get("Actor", {})
    attrs = actor.get("Attributes", {})
    name = attrs.get("com.docker.compose.service", attrs.get("name", "unknown"))

    if name not in WATCH_CONTAINERS:
        return None

    status = event.get("status", "")
    exit_code = attrs.get("exitCode", "?")

    safe_name = html.escape(name)

    if status == "die":
        return (
            f"🔴 <b>Container crashed</b>\n"
            f"Name: <code>{safe_name}</code>\n"
            f"Exit code: <code>{exit_code}</code>\n"
            f"Time: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}"
        )
    if status == "oom":
        return (
            f"🟠 <b>Container OOM killed</b>\n"
            f"Name: <code>{safe_name}</code>\n"
            f"Time: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}"
        )
    return None


class DockerSocketConnection:
    """HTTP connection over Unix socket to Docker Engine API."""

    def __init__(self, socket_path: str = "/var/run/docker.sock") -> None:
        self._socket_path = socket_path

    def _connect(self) -> socket.socket:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.connect(self._socket_path)
        return sock

    def stream_events(self) -> None:
        """Stream Docker events, reconnecting on failure."""
        filters = json.dumps({"event": ["die", "oom"]})
        path = f"/events?filters={urllib.parse.quote(filters)}"

        while True:
            try:
                self._stream(path)
            except Exception:
                log.exception("docker_stream_error")
                time.sleep(5)

    def _stream(self, path: str) -> None:
        sock = self._connect()
        try:
            request = (
                f"GET {path} HTTP/1.1\r\n"
                f"Host: localhost\r\n"
                f"\r\n"
            ).encode()
            sock.sendall(request)

            buf = b""
            while b"\r\n\r\n" not in buf:
                chunk = sock.recv(4096)
                if not chunk:
                    return
                buf += chunk

            _, _, body_start = buf.partition(b"\r\n\r\n")
            remainder = body_start

            while True:
                data = sock.recv(4096)
                if not data:
                    log.warning("docker_connection_closed")
                    return
                remainder += data

                while b"\n" in remainder:
                    line, remainder = remainder.split(b"\n", 1)
                    line = line.strip()
                    if not line or not line.startswith(b"{"):
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        log.warning("docker_event_parse_failed line=%s", line[:200])
                        continue

                    alert = format_alert(event)
                    if alert:
                        attrs = event.get("Actor", {}).get("Attributes", {})
                        log.info("alert_sending container=%s", attrs.get("name"))
                        send_telegram(alert)
        finally:
            sock.close()


def main() -> None:
    log.info("watchdog_starting containers=%s", list(WATCH_CONTAINERS))
    send_telegram("🟢 <b>Watchdog started</b>\nMonitoring containers.")
    DockerSocketConnection().stream_events()


if __name__ == "__main__":
    main()

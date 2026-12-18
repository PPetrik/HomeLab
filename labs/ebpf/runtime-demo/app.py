"""Private synthetic file operations. Neither executable nor path comes from the caller."""

import hashlib
import json
import subprocess
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path("/tmp/homelab-ebpf-policy-demo")
FILES = {"control": "control.txt", "protected": "protected.txt", "verify": "protected.txt"}
EXPECTED_SHA256 = hashlib.sha256(b"Synthetic protected data\n").hexdigest()
HTML = Path(__file__).with_name("index.html").read_bytes()

# The first 403 must have a zero baseline in Prometheus before a policy is applied.
COUNTS = Counter({(op, status): 0 for op in FILES for status in (200, 403, 500)})
DURATION = Counter()
LOCK = threading.Lock()


def execute(op):
    verify = op == "verify"
    binary = "/usr/bin/sha256sum" if verify else str(ROOT / "reader")
    try:
        result = subprocess.run(
            [binary, str(ROOT / FILES[op])],
            capture_output=True, text=True, timeout=2, env={"LC_ALL": "C"},
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        return 500, {"status": "error", "message": "Synthetic operation failed"}
    if not verify and result.returncode == 1 and "Permission denied" in result.stderr:
        return 403, {"status": "denied", "message": "Permission denied (synthetic operation)"}
    if result.returncode != 0:
        return 500, {"status": "error", "message": "Synthetic operation failed"}
    if verify:
        digest = result.stdout.partition(" ")[0]
        if digest != EXPECTED_SHA256:
            return 500, {"status": "error", "message": "SHA-256 mismatch"}
        return 200, {"status": "allowed", "message": "SHA-256 verified", "sha256": digest}
    return 200, {"status": "allowed", "message": result.stdout.strip()}


def metrics():
    with LOCK:
        lines = ["# TYPE homelab_demo_requests_total counter"]
        for (op, status), count in sorted(COUNTS.items()):
            lines.append(f'homelab_demo_requests_total{{operation="{op}",status="{status}"}} {count}')
        lines.append("# TYPE homelab_demo_request_duration_seconds summary")
        for op in FILES:
            count = sum(n for (o, _), n in COUNTS.items() if o == op)
            lines.append(f'homelab_demo_request_duration_seconds_count{{operation="{op}"}} {count}')
            lines.append(f'homelab_demo_request_duration_seconds_sum{{operation="{op}"}} {DURATION[op]}')
    return ("\n".join(lines) + "\n").encode()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            return self.reply(200, HTML, "text/html; charset=utf-8")
        if self.path == "/health":
            return self.reply(200, b"ok\n", "text/plain")
        if self.path == "/metrics":
            return self.reply(200, metrics(), "text/plain; version=0.0.4")

        op = self.path.removeprefix("/api/")
        if not self.path.startswith("/api/") or op not in FILES:
            return self.reply(404, b"not found\n", "text/plain")
        start = time.monotonic()
        status, payload = execute(op)
        elapsed = time.monotonic() - start
        with LOCK:
            COUNTS[op, status] += 1
            DURATION[op] += elapsed
        payload["duration_ms"] = round(elapsed * 1000, 3)
        self.reply(status, json.dumps(payload).encode(), "application/json")

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()

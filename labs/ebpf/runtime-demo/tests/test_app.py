"""Loopback tests only. No Docker, eBPF or root privileges required."""

import hashlib
import http.client
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.protected = root / "protected.txt"
        self.protected.write_bytes(b"Synthetic protected data\n")
        (root / "control.txt").write_bytes(b"Synthetic control data\n")
        shutil.copy("/usr/bin/cat", root / "reader")
        self.enterContext(patch.object(app, "ROOT", root))
        self.enterContext(patch.object(app, "COUNTS", app.COUNTS.copy()))
        self.enterContext(patch.object(app, "DURATION", app.DURATION.copy()))

    def request(self, path):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=4)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, response.read().decode()
        finally:
            conn.close()

    def operation(self, op, code, outcome):
        status, body = self.request("/api/" + op)
        self.assertEqual(code, status)
        result = json.loads(body)
        self.assertEqual(outcome, result["status"])
        self.assertGreaterEqual(result["duration_ms"], 0)
        return result

    def test_fixed_operations_and_digest(self):
        self.assertEqual("Synthetic control data", self.operation("control", 200, "allowed")["message"])
        self.assertEqual("Synthetic protected data", self.operation("protected", 200, "allowed")["message"])
        digest = hashlib.sha256(self.protected.read_bytes()).hexdigest()
        self.assertEqual(digest, self.operation("verify", 200, "allowed")["sha256"])
        self.protected.write_bytes(b"Changed\n")
        self.assertNotIn("sha256", self.operation("verify", 500, "error"))

    def test_selective_denial_and_counters(self):
        original_run = subprocess.run
        calls = []

        def simulate(argv, **kwargs):
            calls.append(argv)
            if argv == [str(app.ROOT / "reader"), str(self.protected)]:
                return subprocess.CompletedProcess(argv, 1, "", "Permission denied")
            return original_run(argv, **kwargs)

        before = self.request("/metrics")[1]
        for op in ["protected", "verify", "control"]:
            for code in [200, 403, 500]:
                self.assertIn(f'homelab_demo_requests_total{{operation="{op}",status="{code}"}} 0\n', before)
        with patch.object(app.subprocess, "run", simulate):
            self.operation("control", 200, "allowed")
            self.operation("protected", 403, "denied")
            self.operation("verify", 200, "allowed")
        self.assertIn(["/usr/bin/sha256sum", str(self.protected)], calls)
        self.operation("protected", 200, "allowed")
        after = self.request("/metrics")[1]
        self.assertIn('homelab_demo_requests_total{operation="protected",status="403"} 1\n', after)
        self.assertIn('homelab_demo_requests_total{operation="verify",status="200"} 1\n', after)
        self.assertIn('homelab_demo_request_duration_seconds_count{operation="protected"} 2\n', after)

    def test_unrelated_errors_are_not_policy_denials(self):
        with patch.object(app.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "Permission denied")):
            self.operation("verify", 500, "error")
        with patch.object(app.subprocess, "run", side_effect=subprocess.TimeoutExpired("reader", 2)):
            self.operation("protected", 500, "error")
        self.protected.unlink()
        self.operation("protected", 500, "error")

    def test_routes_do_not_accept_paths_or_arguments(self):
        with patch.object(app.subprocess, "run") as runner:
            for path in ["/api/other", "/api/../reader", "/api/verify?file=x", "/api/control/y"]:
                self.assertEqual(404, self.request(path)[0])
            self.assertEqual((200, "ok\n"), self.request("/health"))
            self.assertIn('id="verify"', self.request("/")[1])
            runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()

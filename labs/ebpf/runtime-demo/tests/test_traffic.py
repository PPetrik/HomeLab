"""Run the actual client scripts against a temporary loopback backend."""
import contextlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import app
import experiment
import traffic


class TrafficTest(unittest.TestCase):
    @contextlib.contextmanager
    def worker(self, role, port):
        # Replace only the fixed Docker DNS endpoint; keep the production pipe protocol.
        cmd = """
import http.client, sys, traffic
original = http.client.HTTPConnection
traffic.http.client.HTTPConnection = lambda host, port, timeout: original(
    "127.0.0.1", int(sys.argv[1]), timeout=timeout)
traffic.main(sys.argv[2])
"""
        with subprocess.Popen([sys.executable, "-Bu", "-c", cmd, str(port), role],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
            try:
                yield p
            finally:
                p.stdin.close()
                self.assertEqual(0, p.wait(timeout=5))

    def test_real_client_pipes(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "control.txt").write_text("Synthetic control data\n")
        (root / "protected.txt").write_text("Synthetic protected data\n")
        shutil.copy("/usr/bin/cat", root / "reader")
        self.enterContext(patch.object(app, "ROOT", root))
        self.enterContext(patch.object(app, "COUNTS", app.COUNTS.copy()))
        self.enterContext(patch.object(app, "DURATION", app.DURATION.copy()))
        with app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as server:
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            port = server.server_port
            try:
                with self.worker("preview", port) as p, self.worker("verify", port) as v:
                    for _ in range(2):
                        self.assertEqual(experiment.tick((p, v)), dict(control=200, protected=200, verify=200))
                    (root / "protected.txt").write_text("wrong content\n")
                    self.assertEqual(experiment.tick((v,)), {"verify": 500})
            finally:
                server.shutdown()
                t.join()

    def test_digest_is_checked_by_client(self):
        with patch.object(traffic.http.client, "HTTPConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"status": "allowed", "sha256": "incorrect"})
            with self.assertRaisesRegex(ValueError, "digest"):
                traffic.request("verify")

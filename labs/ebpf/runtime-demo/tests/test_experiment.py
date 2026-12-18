"""Exercise the full phase controller without Docker, privileges or real policies."""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import experiment as lab


class LabTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)
        self.mode = None
        self.pid = "42"
        self.actions = []
        self.monitored = self.denied = 0
        self.failure = ""
        self.evidence = io.StringIO()
        self.summary = {}
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.multiple(
            lab, STATE=state, OWNER=state / "owner.json", STOP=state / "stop",
            docker=self.docker, tick=self.tick, events=self.event, check_scrape=lambda: None,
            INTERVAL=0, interrupted=False,
        ))
        self.enterContext(patch.object(lab.os.path, "lexists", return_value=False))

    def event(self, source, *filters):
        if self.failure == "missing logs":
            return 0
        if self.failure == "Loki down" and "result=EACCES" in filters:
            raise OSError("Loki down")
        return 1

    def docker(self, *args):
        if args[0] == "cp":
            self.assertEqual(args[1:], (str(lab.POLICY), "tetragon:" + lab.STAGED))
            return ""
        if args[0] == "inspect":
            return "mock-container start-time"
        self.assertEqual(args[:4], ("exec", "tetragon", "tetra", "tracingpolicy"))
        op = args[4:]
        if op == ("list", "-o", "json"):
            if not self.mode:
                return "{}"
            counters = {}
            if self.monitored:
                counters["monitor_override"] = str(self.monitored)
            if self.denied:
                counters["override"] = str(self.denied)
            return json.dumps({"policies": [{
                "name": lab.NAME, "domain": "grpc", "id": self.pid,
                "state": "TP_STATE_ENABLED", "mode": "TP_MODE_" + self.mode.upper(),
                "stats": {"action_counters": counters},
            }]})
        if op == ("add", "--mode", "monitor", lab.STAGED):
            self.mode = "monitor"
        elif op == ("set-mode", lab.NAME, "enforce"):
            self.assertEqual(self.mode, "monitor")
            self.mode = "enforce"
        elif op == ("delete", lab.NAME):
            if self.failure == "delete":
                raise OSError("cannot remove")
            self.mode = None
        else:
            self.fail(op)
        self.actions.append(op[0])
        return ""

    def tick(self, clients):
        result = dict(control=200, protected=200, verify=200)
        if self.mode == "monitor":
            if self.failure != "no match":
                self.monitored += 1
        elif self.mode == "enforce":
            self.denied += 1
            result["protected"] = 403
            if self.failure == "integrity":
                result["verify"] = 500
            if self.failure == "interrupt":
                lab.cancel()
            if self.failure == "different owner":
                self.pid = "43"
                raise OSError("agent changed")
        return result

    def execute(self):
        lab.run((), csv.writer(self.evidence), self.summary)

    def test_all_phases(self):
        self.execute()
        rows = list(csv.reader(io.StringIO(self.evidence.getvalue())))
        self.assertEqual(271, len(rows))  # one baseline and 270 experiment cycles
        self.assertEqual(self.actions, ["add", "set-mode", "delete"])
        for phase, expected in [("monitor", "200"), ("enforce", "403"), ("rollback", "200")]:
            self.assertEqual([r[3:] for r in rows if r[1] == phase], [["200", expected, "200"]] * 90)
        self.assertEqual(90, self.summary["enforce"]["override"])
        self.assertFalse(lab.OWNER.exists())

    def test_refuse_existing(self):
        self.mode = "monitor"
        with self.assertRaises(RuntimeError):
            self.execute()
        with self.assertRaises(RuntimeError):
            lab.rollback()
        self.assertEqual(self.actions, [])

    def test_missing_monitor_counts(self):
        self.failure = "no match"
        with self.assertRaisesRegex(RuntimeError, "monitor counters"):
            self.execute()
        self.assertEqual(self.actions, ["add", "delete"])

    def test_missing_logs(self):
        self.failure = "missing logs"
        with self.assertRaisesRegex(RuntimeError, "evidence missing"):
            self.execute()
        self.assertEqual(self.actions, ["add", "delete"])

    def test_changed_policy_id(self):
        self.failure = "different owner"
        with self.assertRaisesRegex(RuntimeError, "identity changed"):
            self.execute()
        self.assertNotIn("delete", self.actions)
        self.assertTrue(lab.OWNER.exists())

    def test_interrupt(self):
        self.failure = "interrupt"
        with self.assertRaisesRegex(RuntimeError, "Stop requested"):
            self.execute()
        self.assertEqual(self.actions[-1], "delete")
        self.assertIsNone(self.mode)

    def test_unexpected_integrity_error(self):
        self.failure = "integrity"
        with self.assertRaisesRegex(RuntimeError, "cycle 1 failed"):
            self.execute()
        self.assertIsNone(self.mode)

    def test_retry_release(self):
        self.failure = "delete"
        with self.assertRaisesRegex(OSError, "cannot remove"):
            self.execute()
        self.assertTrue(lab.OWNER.exists())
        self.failure = ""
        lab.rollback()
        lab.rollback()
        self.assertEqual(self.actions.count("delete"), 1)
        self.assertFalse(lab.OWNER.exists())

    def test_loki_error_does_not_skip_recovery(self):
        self.failure = "Loki down"
        with self.assertRaises(OSError):
            self.execute()
        self.assertIsNone(self.mode)
        self.assertIn("rollback,90,200,200,200", self.evidence.getvalue())

    def test_altered_policy(self):
        path = lab.STATE / "changed.yaml"
        path.write_text("different")
        with patch.object(lab, "POLICY", path), self.assertRaisesRegex(RuntimeError, "reviewed"):
            self.execute()
        self.assertEqual(self.actions, [])

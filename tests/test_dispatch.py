"""Offline contract tests. Run with python3 -IB tests/test_dispatch.py."""
import importlib.util
import json
from pathlib import Path
from io import StringIO
from unittest.mock import patch
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "dispatch.py"
spec = importlib.util.spec_from_file_location("dispatch", SCRIPT)
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)


def steps(**facts):
    return q.plan(facts)["steps"]


def names(**facts):
    return [s["module"] for s in steps(**facts)]


class Routing(unittest.TestCase):
    def test_direct(self):
        self.assertEqual(names(), [])
        self.assertEqual(names(parts=["one"]), [])
        self.assertEqual(names(parts=["one", "one "]), [])

    def test_mention_or_cancel(self):
        for intent in ("explain", "stop"):
            self.assertEqual(names(intent=intent, risk=True, parts=["A", "B"]), [])

    def test_swarm(self):
        tasks = steps(parts=["stock", "orders"], workers=2)
        self.assertEqual([s["module"] for s in tasks], ["swarm-it", "acceptance"])
        self.assertEqual([job["focus"] for job in tasks[0]["jobs"]], ["stock", "orders"])
        self.assertEqual(tasks[0]["strategy"], "parallel")

    def test_compete_only_with_a_common_test(self):
        self.assertNotIn("zerg-it", names(decision="sequence"))
        self.assertTrue(q.plan({"decision": "sequence"})["gaps"])
        self.assertEqual(names(decision="sequence", metric="lateness"),
                         ["zerg-it", "acceptance"])

    def test_mixed(self):
        jobs = steps(parts=["stock", "orders"], claim="no late deliveries",
                     decision="sequence", metric="lateness", risk=True, workers=2)
        self.assertEqual([s["module"] for s in jobs],
                         ["red-team", "swarm-it", "zerg-it", "acceptance"])
        a, b = jobs[2]["jobs"]
        self.assertEqual(a["focus"], b["focus"])
        self.assertEqual(a["focus"], "sequence")
        self.assertNotEqual(a["brief"], b["brief"])
        self.assertEqual(jobs[-1]["when"], "final-version")

    def test_critical_decision_without_claim(self):
        self.assertEqual(names(risk=True), ["red-team", "acceptance"])

    def test_review_only(self):
        for intent in ("red-team", "acceptance"):
            self.assertEqual(names(intent=intent, parts=["A", "B"], risk=True), [intent])

    def test_capacity(self):
        facts = dict(parts=["a", "b"], decision="D", metric="M", risk=True)
        self.assertEqual([s["strategy"] for s in steps(**facts)],
                         ["self-check", "serial", "serial", "self-check"])
        self.assertEqual([s["strategy"] for s in steps(**facts, workers=1)],
                         ["independent", "serial", "isolated-sequence", "independent"])

    def test_explicit_module(self):
        for name, data in [("red-team", {}), ("acceptance", {}),
                           ("swarm-it", {"parts": ["A", "B"]}),
                           ("zerg-it", {"decision": "D", "metric": "M"})]:
            self.assertEqual(names(intent=name, **data), [name])
        for name in ("zerg-it", "swarm-it"):
            self.assertTrue(q.plan({"intent": name})["gaps"])

    def test_no_pretend_execution(self):
        calls = []

        def host(module, packet):
            calls.append((module, packet["strategy"]))
            return {"status": "done", "evidence": module}

        facts = dict(parts=["A", "B"], claim="always faster", workers=2)
        self.assertEqual(q.run(facts, host)["status"], "blocked")
        self.assertEqual(calls, [("red-team", "independent"), ("swarm-it", "parallel"),
                                 ("acceptance", "independent")])
        calls.clear()
        self.assertEqual(q.run({"decision": "D"}, host)["status"], "blocked")
        self.assertEqual(calls, [])
        self.assertEqual(q.run({"intent": "explain"}, host)["status"], "explain")
        self.assertEqual(calls, [])

    def test_missing_metric_only_blocks_dependent_work(self):
        calls = []
        def host(module, packet):
            calls.append(module)
            return {"status": "done", "evidence": "stock balance = 6"}
        facts = dict(parts=["stock", "capacity"], claim="sufficient stock",
                     decision="sequence", workers=2)
        outcome = q.run(facts, host)
        self.assertEqual(outcome["status"], "blocked")
        self.assertTrue(outcome["gaps"])
        self.assertEqual(calls, ["red-team", "swarm-it"])
        self.assertNotIn("acceptance", names(**facts))

    def test_stop_on_failed_challenge(self):
        seen = []
        def reject(module, packet):
            seen.append(module)
            return {"status": "revise", "evidence": "counterexample"}
        result = q.run(dict(risk=True, parts=["A", "B"]), reject)
        self.assertEqual((result["status"], seen), ("revise", ["red-team"]))

    def test_input_boundaries(self):
        for data in ({"workers": -1}, {"workers": True}, {"parts": "ab"},
                     {"risk": "false"}, {"intent": "undefined-module"}, {"riskk": True},
                     {"parts": ["a", " "]}, {"claim": []}):
            with self.assertRaises(ValueError, msg=str(data)):
                q.plan(data)

    def test_cli(self):
        def run(payload, *args):
            output = StringIO()
            with patch.object(sys, "argv", [str(SCRIPT), *args]), \
                    patch.object(sys, "stdin", StringIO(payload)), \
                    patch.object(sys, "stdout", output), patch.object(sys, "stderr", StringIO()):
                code = q.main()
            return code, output.getvalue()

        code, result = run('{"parts":["库存","订单"],"workers":2}')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(result)["steps"][0]["module"], "swarm-it")
        self.assertEqual(run('{"workers": "2"}')[0], 2)
        self.assertEqual(run('[]')[0], 2)
        self.assertEqual(run('{}', 'check'), (1, "BLOCKED\n"))
        self.assertEqual(run('{"decision":"D"}')[0], 1)

    def test_missing_or_invalid_reply(self):
        for reply in (None, {}, {"status": "done"}, {"status": "done", "evidence": "  "}):
            self.assertEqual(q.run({"claim": "D"}, lambda *args: reply)["status"], "blocked")

class Acceptance(unittest.TestCase):
    def setUp(self):
        self.case = dict(version="r2", authors=["builder", "lead"],
                         criteria=["due", "stock"], reviewer="third", checked="r2",
                         results={"due": {"ok": True, "evidence": "A finished 08:10"},
                                  "stock": {"ok": True, "evidence": "min balance 4"}})

    def test_pass(self):
        self.assertEqual(q.verdict(self.case), "PASS")

    def test_self_or_stale_review_cannot_pass(self):
        for bad in ({"reviewer": " lead "}, {"checked": "r1"}, {"authors": []},
                    {"reviewer": ""}, {"criteria": []}, {"version": "", "checked": ""},
                    {"reviewer": "BUILDER"}, {"authors": "x"}, {"criteria": ["A", "A"]}):
            self.assertEqual(q.verdict(dict(self.case, **bad)), "BLOCKED", bad)

    def test_evidence_required(self):
        for bad in (None, {}, {"ok": "yes", "evidence": "log"},
                    {"ok": True, "evidence": "  "}, {"ok": 1, "evidence": "log"}):
            self.case["results"]["stock"] = bad
            self.assertEqual(q.verdict(self.case), "BLOCKED")
        del self.case["results"]["stock"]
        self.assertEqual(q.verdict(self.case), "BLOCKED")

    def test_failure_and_retest(self):
        self.case["results"]["stock"]["ok"] = False
        self.assertEqual(q.verdict(self.case), "FAIL")
        self.case["version"] = "r3"
        self.assertEqual(q.verdict(self.case), "BLOCKED")

    def test_verification_at_integration(self):
        def host(module, packet):
            if module == "acceptance":
                return {"status": "done", "report": self.case}
            return {"status": "done", "evidence": "records"}
        self.assertEqual(q.run({"risk": True, "workers": 1}, host)["status"], "done")
        self.assertEqual(q.run({"risk": True}, host)["status"], "blocked")
        self.case["reviewer"] = "builder"
        self.assertEqual(q.run({"risk": True, "workers": 1}, host)["status"], "blocked")

    def test_unexpected_failure(self):
        self.case["results"]["extra"] = {"ok": False, "evidence": "wrong product"}
        self.assertNotEqual(q.verdict(self.case), "PASS")


if __name__ == "__main__":
    unittest.main()

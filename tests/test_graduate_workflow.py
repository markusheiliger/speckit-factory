"""Stub-outcome tests for the graduate workflow (structural evidence, not live Copilot evidence)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from graduate_harness import DISPATCHER, GraduateRun, launcher, require_speckit

CLARIFY_DONE = {"phase": "clarify", "outcome": "complete"}
PLAN_DONE = {"phase": "plan", "outcome": "complete"}
TASKS_DONE = {"phase": "tasks", "outcome": "complete"}


def question(phase, qid="q1", choices=None):
    item = {"id": qid, "prompt": f"{phase} question {qid}?"}
    if choices:
        item["choices"] = choices
    return {"phase": phase, "outcome": "decision", "questions": [item]}


def analysis(critical=0, high=0, route="none", missing=(), **overrides):
    outcome = {"phase": "analyze", "outcome": "complete", "critical": critical, "high": high,
               "medium": 0, "low": 0, "route": route, "findings": [], "report": "report"}
    outcome.update(overrides)
    for key in missing:
        outcome.pop(key)
    return outcome


CLEAR = analysis()


def answers_payload(args):
    start = args.index("The user's answers payload is ") + len("The user's answers payload is ")
    end = args.index(". Use each answer exactly as given.")
    return json.loads(args[start:end])


class WorkflowTestCase(unittest.TestCase):
    def setUp(self):
        self.executable = require_speckit(self)

    def run_with(self, fixtures, **inputs):
        run = GraduateRun(self.executable, fixtures)
        self.addCleanup(run.close)
        run.start(**inputs)
        return run


class FixtureLauncherTests(unittest.TestCase):
    PAYLOADS = [
        {"text": "quote \" and 'single' & | < > % $HOME `x` ^", "nl": "a\nb"},
        {"text": "ünïcødé ✓", "spaces": "  doubled  spaces  "},
    ]

    def _dispatch_twice(self, shell, shell_cmd):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            shutil.copy(DISPATCHER, project / "graduate_dispatch.py")
            fixtures = project / "fixtures"
            fixtures.mkdir()
            (fixtures / "plan.json").write_text(json.dumps(self.PAYLOADS), encoding="utf-8")
            env = {**os.environ, "GRADUATE_TEST_PYTHON": sys.executable, "GRADUATE_FIXTURES": str(fixtures)}
            outputs = []
            for _ in self.PAYLOADS:
                command = launcher("plan", shell)
                if shell == "cmd":
                    proc = subprocess.run(command, shell=True, cwd=project, env=env, capture_output=True)
                else:
                    proc = subprocess.run(shell_cmd + [command], cwd=project, env=env, capture_output=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                outputs.append(json.loads(proc.stdout.decode("ascii")))
            log = [json.loads(line) for line in (fixtures / "dispatch.log").read_text(encoding="utf-8").splitlines()]
            return outputs, [entry["index"] for entry in log]

    def test_cmd_launcher_preserves_json_in_order(self):
        if os.name != "nt":
            self.skipTest("cmd is only available on Windows")
        outputs, order = self._dispatch_twice("cmd", [])
        self.assertEqual(outputs, self.PAYLOADS)
        self.assertEqual(order, [0, 1])

    def test_sh_launcher_preserves_json_in_order(self):
        sh = shutil.which("sh") or r"C:\Program Files\Git\bin\sh.exe"
        if not Path(sh).exists() and shutil.which(sh) is None:
            self.skipTest("no POSIX sh found")
        outputs, order = self._dispatch_twice("sh", [sh, "-c"])
        self.assertEqual(outputs, self.PAYLOADS)
        self.assertEqual(order, [0, 1])

    def test_exhausted_fixture_queue_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixtures = Path(tmp)
            (fixtures / "plan.json").write_text("[]", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(DISPATCHER), "plan"], capture_output=True,
                                  env={**os.environ, "GRADUATE_FIXTURES": tmp})
            self.assertEqual(proc.returncode, 3)


class RoutingTests(WorkflowTestCase):
    def test_clear_first_analyze_completes_without_remediation(self):
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE], "tasks": [TASKS_DONE],
                             "analyze": [CLEAR]})
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.keys(), ["clarify_discover", "plan", "tasks", "analyze"])
        self.assertFalse(run.step_ran("fix_spec_discover"))

    def test_plan_route_reruns_plan_tasks_and_analyze(self):
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE] * 2,
                             "tasks": [TASKS_DONE] * 2, "analyze": [analysis(0, 1, "plan"), CLEAR]})
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.keys(), ["clarify_discover", "plan", "tasks", "analyze", "plan", "tasks", "analyze"])

    def test_tasks_route_reruns_only_tasks_and_analyze(self):
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE],
                             "tasks": [TASKS_DONE] * 2, "analyze": [analysis(1, 0, "tasks"), CLEAR]})
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.keys(), ["clarify_discover", "plan", "tasks", "analyze", "tasks", "analyze"])

    def test_clarify_route_runs_fix_step_then_plan_tasks_and_analyze(self):
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "fix_spec_discover": [CLARIFY_DONE],
                             "fix_spec_update": [CLARIFY_DONE], "plan": [PLAN_DONE] * 2,
                             "tasks": [TASKS_DONE] * 2, "analyze": [analysis(0, 2, "clarify"), CLEAR]})
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.keys(), ["clarify_discover", "plan", "tasks", "analyze", "fix_spec_discover",
                                      "fix_spec_update", "plan", "tasks", "analyze"])

    def test_findings_reach_the_routed_phase(self):
        finding = {"id": "C1", "severity": "HIGH", "artifact": "tasks", "summary": "gap"}
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE],
                             "tasks": [TASKS_DONE] * 2,
                             "analyze": [analysis(0, 1, "tasks", findings=[finding]), CLEAR]})
        self.assertEqual(run.status, "completed")
        self.assertIn('"summary": "gap"', run.dispatches()[4]["args"])

    def test_persistent_high_stops_after_six_iterations_still_blocking(self):
        blocking = analysis(0, 1, "tasks")
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE],
                             "tasks": [TASKS_DONE] * 6, "analyze": [blocking] * 6})
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.keys().count("analyze"), 6)
        latest = json.loads(run.state()["step_results"]["analyze"]["output"]["stdout"])
        self.assertEqual(latest["high"], 1)


class AnalyzeValidationTests(WorkflowTestCase):
    INVALID = {
        "missing critical": analysis(missing=["critical"]),
        "missing high": analysis(missing=["high"]),
        "string count": analysis("1", 0, "plan"),
        "negative count": analysis(0, -1, "plan"),
        "float count": analysis(0, 1.0, "plan"),
        "boolean count": analysis(0, True, "plan"),
        "null count": analysis(0, None),
        "list count": analysis(0, [1], "plan"),
        "object count": analysis(0, {"n": 1}, "plan"),
        "unknown route": analysis(0, 1, "design"),
        "none route with blocking counts": analysis(1, 0, "none"),
        "blocking route with zero counts": analysis(0, 0, "plan"),
    }

    def test_every_invalid_outcome_fails_at_validate_analyze(self):
        for name, outcome in self.INVALID.items():
            with self.subTest(name):
                run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE],
                                     "tasks": [TASKS_DONE], "analyze": [outcome]})
                self.assertEqual(run.status, "failed")
                self.assertTrue(run.step_ran("analyze_invalid"))
                self.assertEqual(run.keys(), ["clarify_discover", "plan", "tasks", "analyze"])

    def test_progress_text_before_json_fails(self):
        raw = {"raw": "Analyzing...\n" + json.dumps(CLEAR)}
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE], "tasks": [TASKS_DONE],
                             "analyze": [raw]})
        self.assertEqual(run.status, "failed")
        self.assertEqual(run.keys(), ["clarify_discover", "plan", "tasks", "analyze"])


class DecisionTests(WorkflowTestCase):
    def test_clarify_repeats_rounds_on_fresh_gates(self):
        run = self.run_with({"clarify_discover": [question("clarify")] * 3 + [CLARIFY_DONE],
                             "clarify_apply": [CLARIFY_DONE] * 3, "plan": [PLAN_DONE], "tasks": [TASKS_DONE],
                             "analyze": [CLEAR]})
        run_id = run.run_id
        for n in (1, 2, 3):
            self.assertEqual((run.status, run.pending_gate, run.run_id), ("paused", f"clarify_verdict_{n}", run_id))
            run.answer(f"clarify_verdict_{n}", "clarify_answers", {"q1": f"answer {n}"})
        self.assertEqual(run.status, "completed")
        applied = [answers_payload(d["args"]) for d in run.dispatches() if d["key"] == "clarify_apply"]
        self.assertEqual([p["gate"] for p in applied], ["clarify_verdict_1", "clarify_verdict_2", "clarify_verdict_3"])

    def test_clarify_limit_completes_without_planning(self):
        run = self.run_with({"clarify_discover": [question("clarify")] * 6, "clarify_apply": [CLARIFY_DONE] * 5})
        for n in range(1, 6):
            self.assertEqual(run.pending_gate, f"clarify_verdict_{n}")
            run.answer(f"clarify_verdict_{n}", "clarify_answers", {"q1": "yes"})
        self.assertEqual(run.status, "completed")
        self.assertTrue(run.step_ran("clarify_limit"))
        self.assertNotIn("plan", run.keys())
        self.assertEqual(run.keys().count("clarify_discover"), 6)

    def test_each_site_uses_its_next_unused_gate(self):
        cases = {
            "plan": {"plan": [question("plan"), question("plan")], "plan_continue": [PLAN_DONE] * 2,
                     "tasks": [TASKS_DONE] * 2, "analyze": [analysis(0, 1, "plan"), CLEAR]},
            "tasks": {"plan": [PLAN_DONE], "tasks": [question("tasks"), question("tasks")],
                      "tasks_continue": [TASKS_DONE] * 2, "analyze": [analysis(0, 1, "tasks"), CLEAR]},
            "analyze": {"plan": [PLAN_DONE], "tasks": [TASKS_DONE] * 2,
                        "analyze": [question("analyze"), question("analyze")],
                        "analyze_continue": [analysis(0, 1, "tasks"), CLEAR]},
            "fix_spec": {"plan": [PLAN_DONE] * 3, "tasks": [TASKS_DONE] * 3,
                         "analyze": [analysis(1, 0, "clarify"), analysis(1, 0, "clarify"), CLEAR],
                         "fix_spec_discover": [question("clarify"), question("clarify")],
                         "fix_spec_apply": [CLARIFY_DONE] * 2},
        }
        for site, fixtures in cases.items():
            with self.subTest(site):
                run = self.run_with({"clarify_discover": [CLARIFY_DONE], **fixtures})
                for n in (1, 2):
                    self.assertEqual((run.status, run.pending_gate), ("paused", f"{site}_verdict_{n}"))
                    run.answer(f"{site}_verdict_{n}", f"{site}_answers", {"q1": f"round {n}"})
                self.assertEqual(run.status, "completed")

    def test_continuation_receives_exact_answers_before_dependent_work(self):
        answers = {"choice": "Remote", "text": "  A=B & 'quoted'\nnext  line  with  doubled  spaces ünï ✓  "}
        q = {"phase": "plan", "outcome": "decision", "questions": [
            {"id": "choice", "prompt": "Store?", "choices": ["Local", "Remote"]},
            {"id": "text", "prompt": "Notes?"}]}
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [q], "plan_continue": [PLAN_DONE],
                             "tasks": [TASKS_DONE], "analyze": [CLEAR]})
        run.answer("plan_verdict_1", "plan_answers", answers)
        self.assertEqual(run.status, "completed")
        keys = run.keys()
        received = answers_payload(run.dispatches()[keys.index("plan_continue")]["args"])
        self.assertEqual(received, {"gate": "plan_verdict_1", "answers": answers})
        self.assertLess(keys.index("plan_continue"), keys.index("tasks"))

    def test_cancelled_decision_leaves_gate_pending(self):
        run = self.run_with({"clarify_discover": [question("clarify")]})
        report = run.status_report()
        self.assertEqual(report["status"], "paused")
        self.assertEqual(report["gate"]["step_id"], "clarify_verdict_1")
        self.assertNotIn("clarify_apply", run.keys())

    def test_second_decision_from_continuation_fails(self):
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [question("plan")],
                             "plan_continue": [question("plan", "q2")]})
        run.answer("plan_verdict_1", "plan_answers", {"q1": "x"})
        self.assertEqual(run.status, "failed")
        self.assertTrue(run.step_ran("plan_continue_rejected"))
        self.assertNotIn("tasks", run.keys())

    def test_exhausted_non_clarify_pool_fails(self):
        # Six iterations cannot exhaust a six-gate pool, so a test-only copy allows a seventh.
        def seventh_iteration(workflow):
            workflow["steps"][1]["then"][0]["max_iterations"] = 7

        blocking = analysis(0, 1, "plan")
        run = GraduateRun(self.executable, {
            "clarify_discover": [CLARIFY_DONE], "plan": [question("plan")] * 7,
            "plan_continue": [PLAN_DONE] * 6, "tasks": [TASKS_DONE] * 6, "analyze": [blocking] * 6,
        }, mutate=seventh_iteration)
        self.addCleanup(run.close)
        run.start()
        for n in range(1, 7):
            self.assertEqual(run.pending_gate, f"plan_verdict_{n}")
            run.answer(f"plan_verdict_{n}", "plan_answers", {"q1": "x"})
        self.assertEqual(run.status, "failed")
        self.assertTrue(run.step_ran("plan_exhausted"))
        self.assertEqual(run.keys().count("tasks"), 6)


class EffectiveAnalyzeOutcomeTests(WorkflowTestCase):
    def analyze_decision_run(self, continuation, analyze_after=(), rounds=1):
        run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": [PLAN_DONE] * rounds,
                             "tasks": [TASKS_DONE] * rounds,
                             "analyze": [question("analyze"), *analyze_after],
                             "analyze_continue": [continuation]})
        self.assertEqual(run.pending_gate, "analyze_verdict_1")
        run.answer("analyze_verdict_1", "analyze_answers", {"q1": "yes"})
        return run

    def test_invalid_continuation_fails_before_remediation(self):
        run = self.analyze_decision_run(analysis(0, 1, "plan", missing=["high"]))
        self.assertEqual(run.status, "failed")
        self.assertTrue(run.step_ran("analyze_invalid"))
        self.assertEqual(run.keys()[-1], "analyze_continue")

    def test_clear_continuation_completes(self):
        run = self.analyze_decision_run(CLEAR)
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.keys().count("plan"), 1)

    def test_stale_blocking_continuation_does_not_trigger_another_round(self):
        run = self.analyze_decision_run(analysis(0, 1, "plan"), [CLEAR], rounds=2)
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.keys(), ["clarify_discover", "plan", "tasks", "analyze", "analyze_continue",
                                      "plan", "tasks", "analyze"])

    def test_stale_continuation_does_not_mask_invalid_direct_result(self):
        run = self.analyze_decision_run(analysis(0, 1, "plan"), [analysis(missing=["high"])], rounds=2)
        self.assertEqual(run.status, "failed")
        self.assertTrue(run.step_ran("analyze_invalid"))
        self.assertEqual(run.keys().count("analyze"), 2)


class BlockedPhaseTests(WorkflowTestCase):
    def test_unusable_phase_results_block_dependent_phases(self):
        cases = {
            "command error": [],
            "prose only": [{"raw": "I think the plan needs a decision about storage."}],
            "wrong phase": [{"phase": "tasks", "outcome": "complete"}],
            "unknown outcome": [{"phase": "plan", "outcome": "error", "message": "x"}],
            "decision without questions": [{"phase": "plan", "outcome": "decision", "questions": []}],
        }
        for name, plan in cases.items():
            with self.subTest(name):
                run = self.run_with({"clarify_discover": [CLARIFY_DONE], "plan": plan})
                self.assertEqual(run.status, "failed")
                self.assertNotIn("tasks", run.keys())


class InstallationTests(unittest.TestCase):
    def test_dev_install_copies_workflow_into_the_skill_folder(self):
        executable = require_speckit(self)
        source = Path(__file__).resolve().parents[1] / "src" / "factory"
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        with tempfile.TemporaryDirectory() as tmp:
            for args in (["init", "--here", "--integration", "copilot", "--integration-options=--skills",
                          "--script", "ps" if os.name == "nt" else "sh", "--force"],
                         ["extension", "add", "--dev", str(source)]):
                proc = subprocess.run([executable, *args], cwd=tmp, env=env, input="", capture_output=True,
                                      text=True, encoding="utf-8", errors="replace", timeout=600)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            project = Path(tmp)
            skills = project / ".github" / "skills"
            self.assertCountEqual(
                [path.name for path in skills.iterdir()
                 if path.name.startswith(("speckit-factory-", "speckit-speckit-factory-"))],
                [
                    "speckit-factory-graduate",
                    "speckit-factory-timestamp",
                    "speckit-factory-status",
                    "speckit-factory-prepare",
                ],
            )
            graduate = skills / "speckit-factory-graduate"
            self.assertTrue((graduate / "SKILL.md").is_file())
            self.assertTrue((graduate / "workflows" / "phase.py").is_file())
            prepare = skills / "speckit-factory-prepare"
            for resource in ("workflows/prepare.yml", "workflows/prepare.py", "github/workflows/speckit-sync.yml"):
                self.assertEqual((prepare / resource).read_bytes(), (source / resource).read_bytes(), resource)
            self.assertFalse((project / ".github" / "workflows" / "speckit-sync.yml").exists())
            for name in (
                "speckit-factory-timestamp",
                "speckit-factory-status",
            ):
                self.assertTrue((skills / name / "SKILL.md").is_file())
            self.assertEqual((graduate / "workflows" / "graduate.yml").read_bytes(),
                             (source / "workflows" / "graduate.yml").read_bytes())
            self.assertFalse((project / ".specify" / "workflows" / "speckit-factory-graduate").exists())
            registry = yaml.safe_load((project / ".specify" / "extensions.yml").read_text(encoding="utf-8"))
            expected_hooks = {
                "before_specify": "speckit.factory.timestamp",
                **dict.fromkeys(
                    ("before_plan", "before_tasks", "before_analyze", "after_specify", "after_clarify", "after_plan",
                     "after_tasks", "after_analyze", "after_implement", "after_converge"),
                    "speckit.factory.status",
                ),
            }
            for event, command in expected_hooks.items():
                with self.subTest(event=event):
                    hooks = [hook for hook in registry["hooks"][event] if hook["extension"] == "factory"]
                    self.assertEqual(len(hooks), 1)
                    self.assertEqual(hooks[0]["command"], command)
                    self.assertIs(hooks[0]["optional"], False)


if __name__ == "__main__":
    unittest.main()

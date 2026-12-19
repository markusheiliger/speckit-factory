"""End-to-end tests: the shipped graduate workflow with scripted phase outcomes (no Copilot).

Spec 001 readiness scenarios and their equivalents here (SC-006):
- clear first Analyze -> ready: RoutingTests.test_clear_first_pass_is_ready
- plan / tasks / clarify routes rerun the following phases: RoutingTests.test_each_route_*
- findings reach the routed phase: RoutingTests.test_findings_reach_the_routed_phase
- persistent HIGH after the remediation limit -> not ready (findings): LimitTests.test_remediation_limit
- invalid Analyze counts or route -> failed, readiness unknown: FailureTests.test_inconsistent_analyze_*
- progress text before the JSON result -> failed: FailureTests.test_malformed_output_at_every_phase
- Clarify repeats rounds; Clarify limit -> not ready (clarification): QuestionTests, LimitTests
- every phase asks and continues with the exact answers: QuestionTests.test_each_phase_asks_and_continues
- cancelled decision stays pending: QuestionTests.test_unanswered_questions_stay_pending
- second decision from a continuation -> failed: FailureTests.test_continuation_that_asks_again
- unusable phase results block dependent phases: FailureTests.test_malformed_output_at_every_phase
Spec 001's gate-pool exhaustion cases have no equivalent: the redesign has no gate pools.
"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

import python_candidates
from graduate_harness import FEATURE, GraduateRun, require_speckit
from python_candidates import make_venv

CLARIFY_DONE = {"phase": "clarify", "outcome": "complete"}
PLAN_DONE = {"phase": "plan", "outcome": "complete"}
TASKS_DONE = {"phase": "tasks", "outcome": "complete"}


def question(phase, qid="q1", choices=("A", "B")):
    item = {"id": qid, "prompt": f"{phase} question {qid}?"}
    if choices:
        item["choices"] = list(choices)
    return {"phase": phase, "outcome": "decision", "questions": [item]}


def finding(artifact, severity="HIGH"):
    return {"id": f"{artifact}-{severity}", "severity": severity, "artifact": artifact, "summary": f"{artifact} gap"}


def analysis(*findings, medium=0, low=0, **overrides):
    route = next((r for a, r in (("spec", "clarify"), ("plan", "plan"), ("tasks", "tasks"))
                  if any(f["artifact"] == a for f in findings)), "none")
    outcome = {"phase": "analyze", "outcome": "complete",
               "critical": sum(f["severity"] == "CRITICAL" for f in findings),
               "high": sum(f["severity"] == "HIGH" for f in findings), "medium": medium, "low": low,
               "route": route, "findings": list(findings), "report": "report"}
    outcome.update(overrides)
    return outcome


CLEAR = analysis()
FIRST_PASS = {"clarify": [CLARIFY_DONE], "plan": [PLAN_DONE], "tasks": [TASKS_DONE], "analyze": [CLEAR]}


class WorkflowTestCase(unittest.TestCase):
    def setUp(self):
        self.executable = require_speckit(self)

    def project(self, fixtures, **options):
        run = GraduateRun(self.executable, fixtures, **options)
        self.addCleanup(run.close)
        return run

    def until_done(self, run, answers=None, attempts=40):
        """Run Graduate again and again, as a user would after failures, until a result is reached."""
        for _ in range(attempts):
            status = run.graduate(answers)
            if status["state"] == "done":
                return status
        self.fail(f"graduation did not finish: {run.status()}")


class RoutingTests(WorkflowTestCase):
    def test_clear_first_pass_is_ready(self):
        run = self.project({**FIRST_PASS, "analyze": [analysis(medium=2, low=1)]})
        status = run.graduate()
        self.assertEqual((status["state"], status["result"]), ("done", "ready"))
        self.assertEqual((status["analyze"]["medium"], status["analyze"]["low"]), (2, 1))
        self.assertEqual(run.keys(), ["clarify", "plan", "tasks", "analyze"])
        self.assertEqual(len(run.runs), 1)

    def test_each_route_reruns_the_following_phases(self):
        cases = {
            "spec": ["clarify", "plan", "tasks", "analyze", "clarify", "plan", "tasks", "analyze"],
            "plan": ["clarify", "plan", "tasks", "analyze", "plan", "tasks", "analyze"],
            "tasks": ["clarify", "plan", "tasks", "analyze", "tasks", "analyze"],
        }
        for artifact, expected in cases.items():
            with self.subTest(artifact):
                run = self.project({"clarify": [CLARIFY_DONE] * 2, "plan": [PLAN_DONE] * 2,
                                    "tasks": [TASKS_DONE] * 2, "analyze": [analysis(finding(artifact)), CLEAR]})
                self.assertEqual(run.graduate()["result"], "ready")
                self.assertEqual(run.keys(), expected)
                self.assertEqual([d["round"] for d in run.dispatches()][4:], [1] * (len(expected) - 4))

    def test_mixed_findings_restart_at_the_earliest_artifact(self):
        run = self.project({"clarify": [CLARIFY_DONE], "plan": [PLAN_DONE] * 2, "tasks": [TASKS_DONE] * 2,
                            "analyze": [analysis(finding("tasks", "CRITICAL"), finding("plan")), CLEAR]})
        self.assertEqual(run.graduate()["result"], "ready")
        self.assertEqual(run.keys()[4:], ["plan", "tasks", "analyze"])

    def test_findings_reach_the_routed_phase(self):
        run = self.project({"clarify": [CLARIFY_DONE], "plan": [PLAN_DONE], "tasks": [TASKS_DONE] * 2,
                            "analyze": [analysis(finding("tasks")), CLEAR]})
        run.graduate()
        self.assertIn('"summary":"tasks gap"', run.dispatches()[4]["args"])

    def test_remediation_clarify_runs_its_own_question_loop(self):
        run = self.project({"clarify": [CLARIFY_DONE, question("clarify"), CLARIFY_DONE, CLARIFY_DONE],
                            "plan": [PLAN_DONE] * 2, "tasks": [TASKS_DONE] * 2,
                            "analyze": [analysis(finding("spec")), CLEAR]})
        status = run.graduate({"clarify": [{"q1": "B"}]})
        self.assertEqual(status["result"], "ready")
        clarify = [d for d in run.dispatches() if d["key"] == "clarify"]
        self.assertEqual([(d["round"], d["continuation"]) for d in clarify],
                         [(0, False), (1, False), (1, True), (1, False)])
        self.assertIn("spec gap", clarify[1]["args"])


class QuestionTests(WorkflowTestCase):
    def test_clarify_rounds_apply_each_answer_before_the_next_check(self):
        run = self.project({**FIRST_PASS, "clarify": [question("clarify", "a"), CLARIFY_DONE,
                                                      question("clarify", "b"), CLARIFY_DONE, CLARIFY_DONE]})
        status = run.graduate({"clarify": [{"a": "A"}, {"b": "B"}]})
        self.assertEqual(status["result"], "ready")
        self.assertEqual(status["clarify_answered"], 2)
        clarify = [d for d in run.dispatches() if d["key"] == "clarify"]
        self.assertEqual([d["continuation"] for d in clarify], [False, True, False, True, False])
        self.assertIn('"answers":{"a":"A"}', clarify[1]["args"])
        self.assertIn('"answers":{"b":"B"}', clarify[3]["args"])
        self.assertEqual(run.keys()[5:], ["plan", "tasks", "analyze"])

    def test_each_phase_asks_and_continues_with_the_exact_answers(self):
        text = "  A=B & 'quoted' \"x\" | < > % $HOME ^\nnext  line ünï ✓  "
        answers = {"choice": "Remote", "text": text}
        ask_ids = [{"id": "choice", "prompt": "Store?", "choices": ["Local", "Remote"]},
                   {"id": "text", "prompt": "Notes?"}]
        done = {"plan": PLAN_DONE, "tasks": TASKS_DONE, "analyze": CLEAR}
        for phase in ("plan", "tasks", "analyze"):
            for remediation in (False, True):
                with self.subTest(phase=phase, remediation=remediation):
                    ask = {"phase": phase, "outcome": "decision", "questions": ask_ids}
                    order = ["clarify", "plan", "tasks", "analyze"]
                    fixtures = {"clarify": [CLARIFY_DONE], "plan": [PLAN_DONE], "tasks": [TASKS_DONE],
                                "analyze": [CLEAR]}
                    if remediation:
                        fixtures["analyze"] = [analysis(finding("plan")), CLEAR]
                        fixtures["plan"].append(PLAN_DONE)
                        fixtures["tasks"].append(TASKS_DONE)
                        order += ["plan", "tasks", "analyze"]
                    fixtures[phase][-1:] = [ask, done[phase]]
                    last = len(order) - 1 - order[::-1].index(phase)
                    expected = order[:last + 1] + [phase] + order[last + 1:]
                    run = self.project(fixtures)
                    status = run.graduate({phase: [answers]})
                    self.assertEqual(status["result"], "ready", status)
                    self.assertEqual(run.keys(), expected)
                    continuation = run.dispatches()[last + 1]
                    self.assertTrue(continuation["continuation"])
                    self.assertEqual(continuation["round"], 1 if remediation else 0)
                    self.assertIn(json.dumps({"answers": answers}, ensure_ascii=False, separators=(",", ":")),
                                  continuation["args"])
                    self.assertIn(json.dumps(ask_ids, ensure_ascii=False, separators=(",", ":")),
                                  continuation["args"])

    def test_questions_are_shown_unchanged(self):
        ask = {"phase": "plan", "outcome": "decision", "questions": [
            {"id": "x 1", "prompt": "  Keep **this** ünï ✓ exactly?  ", "choices": [" yes ", "No"]}]}
        run = self.project({**FIRST_PASS, "plan": [ask]})
        status = run.graduate()
        self.assertEqual(status["state"], "waiting")
        self.assertEqual(status["pending"]["questions"], ask["questions"])
        self.assertEqual(run.answer({"x 1": "yes"}, check=False)["kind"], "invalid_answers")
        run.answer({"x 1": " yes "})

    def test_unanswered_questions_stay_pending(self):
        run = self.project({**FIRST_PASS, "plan": [question("plan"), PLAN_DONE]})
        self.assertEqual(run.graduate()["state"], "waiting")
        for answers in ({}, {"q1": "C"}, {"q1": ""}, {"q1": "A", "q2": "B"}):
            self.assertEqual(run.answer(answers, check=False)["kind"], "invalid_answers")
        status = run.graduate()
        self.assertEqual((status["state"], status["pending"]["phase"]), ("waiting", "plan"))
        self.assertEqual(run.keys(), ["clarify", "plan"])
        status = run.graduate({"plan": [{"q1": "B"}]})
        self.assertEqual(status["result"], "ready")
        self.assertEqual(run.keys(), ["clarify", "plan", "plan", "tasks", "analyze"])


class LimitTests(WorkflowTestCase):
    def test_clarify_limit_reports_not_ready_clarification(self):
        clarify = [question("clarify"), CLARIFY_DONE] * 5 + [question("clarify", "last")]
        run = self.project({"clarify": clarify})
        status = run.graduate({"clarify": [{"q1": "A"}] * 5})
        self.assertEqual((status["result"], status["clarify_answered"]), ("not_ready_clarification", 5))
        self.assertEqual(status["pending"]["questions"][0]["id"], "last")
        self.assertNotIn("plan", run.keys())

    def test_remediation_limit_reports_not_ready_findings(self):
        blocking = analysis(finding("tasks"), finding("tasks", "CRITICAL"))
        run = self.project({"clarify": [CLARIFY_DONE], "plan": [PLAN_DONE], "tasks": [TASKS_DONE] * 6,
                            "analyze": [blocking] * 6})
        status = run.graduate()
        self.assertEqual((status["result"], status["remediation_round"]), ("not_ready_findings", 5))
        self.assertEqual(run.keys().count("analyze"), 6)
        self.assertEqual(len(status["analyze"]["findings"]), 2)

    def test_remediation_limit_after_a_round_that_asked(self):
        blocking = analysis(finding("plan"))
        run = self.project({"clarify": [CLARIFY_DONE], "plan": [PLAN_DONE] * 5 + [question("plan"), PLAN_DONE],
                            "tasks": [TASKS_DONE] * 6,
                            "analyze": [blocking] * 5 + [question("analyze"), blocking]})
        status = run.graduate({"plan": [{"q1": "A"}], "analyze": [{"q1": "B"}]})
        self.assertEqual((status["result"], status["remediation_round"]), ("not_ready_findings", 5))
        self.assertEqual(run.keys()[-4:], ["plan", "tasks", "analyze", "analyze"])


class FailureTests(WorkflowTestCase):
    MALFORMED = ({"raw": ""}, {"raw": "I think the plan needs a decision."}, {"raw": '{"phase":"x'},
                 {"raw": "Working...\n" + json.dumps(CLEAR)})

    def assert_failed(self, run, phase, kind):
        status = run.status()
        self.assertEqual((status["state"], status["result"]), ("failed", None))
        self.assertEqual((status["failure"]["phase"], status["failure"]["kind"]), (phase, kind))
        self.assertEqual(run.runs[-1]["status"], "failed")
        self.assertIsNone(status["lease"])

    def test_malformed_output_at_every_phase_stops_before_dependent_phases(self):
        order = ["clarify", "plan", "tasks", "analyze"]
        for index, phase in enumerate(order):
            for bad in self.MALFORMED + ({"phase": "other", "outcome": "complete"},
                                         {"phase": phase, "outcome": "decision", "questions": []}):
                with self.subTest(phase=phase, bad=bad):
                    fixtures = {p: [{"phase": p, "outcome": "complete"} if p != "analyze" else CLEAR]
                                for p in order[:index]}
                    fixtures[phase] = [bad]
                    run = self.project(fixtures)
                    run.graduate()
                    self.assert_failed(run, phase, "invalid_output")
                    self.assertEqual(run.keys(), order[:index + 1])

    def test_inconsistent_analyze_reports_unknown_readiness_then_continues(self):
        for bad in (analysis(high=1), analysis(finding("plan"), route="tasks"), analysis(critical="1"),
                    analysis(finding("plan"), route="none")):
            with self.subTest(bad=bad):
                run = self.project({**FIRST_PASS, "analyze": [bad, CLEAR]})
                run.graduate()
                self.assert_failed(run, "analyze", "inconsistent_analyze")
                self.assertEqual(run.graduate()["result"], "ready")
                self.assertEqual(run.keys(), ["clarify", "plan", "tasks", "analyze", "analyze"])

    def test_phase_error_and_continuation_that_asks_again(self):
        run = self.project({**FIRST_PASS, "plan": [{"phase": "plan", "outcome": "error", "message": "boom"}]})
        run.graduate()
        self.assert_failed(run, "plan", "phase_error")
        self.assertEqual(run.status()["failure"]["message"], "boom")
        run = self.project({**FIRST_PASS, "plan": [question("plan"), question("plan", "q2")]})
        run.graduate({"plan": [{"q1": "A"}]})
        self.assert_failed(run, "plan", "invalid_output")
        self.assertNotIn("tasks", run.keys())


class RecoveryTests(WorkflowTestCase):
    UNINTERRUPTED = ["clarify", "clarify", "clarify", "plan", "plan", "tasks", "tasks", "analyze", "analyze",
                     "clarify", "clarify", "clarify", "plan", "tasks", "analyze"]

    def scripted(self, crash=None):
        """A graduation pausing at every phase; crash inserts a crashed dispatch before each listed item."""
        script = {
            "clarify": [question("clarify"), CLARIFY_DONE, CLARIFY_DONE, question("clarify"), CLARIFY_DONE,
                        CLARIFY_DONE],
            "plan": [question("plan"), PLAN_DONE, PLAN_DONE],
            "tasks": [question("tasks"), TASKS_DONE, TASKS_DONE],
            "analyze": [question("analyze"), analysis(finding("spec")), CLEAR],
        }
        if crash:
            for phase, items in script.items():
                script[phase] = [entry for item in items for entry in ({"crash": 9}, item)]
        return script

    ANSWERS = {"clarify": [{"q1": "A"}, {"q1": "B"}], "plan": [{"q1": "A"}], "tasks": [{"q1": "B"}],
               "analyze": [{"q1": "A"}]}

    def answers(self):
        return {phase: list(items) for phase, items in self.ANSWERS.items()}

    def completed(self, run):
        return [d["key"] for d, outcome in zip(run.dispatches(), self.outcomes(run)) if outcome != "crash"]

    def outcomes(self, run):
        result = []
        for entry in run.dispatches():
            queue = json.loads((run.fixtures / f"{entry['key']}.json").read_text(encoding="utf-8"))
            result.append("crash" if queue[entry["index"]] == {"crash": 9} else "ok")
        return result

    def test_uninterrupted_reference(self):
        run = self.project(self.scripted())
        status = run.graduate(self.answers())
        self.assertEqual(status["result"], "ready")
        self.assertEqual(run.keys(), self.UNINTERRUPTED)

    def test_interruption_at_every_phase_resumes_without_repeating_completed_phases(self):
        run = self.project(self.scripted(crash=True))
        answers = self.answers()
        seen = 0
        for _ in range(60):
            status = run.graduate(answers)
            if status["state"] == "done":
                break
            self.assertEqual(status["state"], "interrupted", status)
            self.assertEqual(status["failure"]["kind"], "phase_error")
            self.assertIsNone(status["lease"])
            seen += 1
        self.assertEqual(status["result"], "ready")
        self.assertEqual(self.completed(run), self.UNINTERRUPTED)
        self.assertEqual(seen, len(self.UNINTERRUPTED))

    def test_interruption_after_every_phase_resumes_from_the_next_phase(self):
        run = self.project(self.scripted(), max_iterations=1)
        statuses = []
        answers = self.answers()
        for _ in range(60):
            status = run.graduate(answers)
            statuses.append(status["state"])
            if status["state"] == "done":
                break
            self.assertEqual(status["failure"]["kind"], "budget_exhausted")
        self.assertEqual(status["result"], "ready")
        self.assertEqual(run.keys(), self.UNINTERRUPTED)
        self.assertIn("failed", statuses)

    def test_concurrent_start_is_refused(self):
        run = self.project(FIRST_PASS)
        run.controller("begin", "--feature", FEATURE, "--holder", "other")
        result = run.start(holder="mine")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(run.keys(), [])
        status = run.status()
        self.assertEqual(status["state"], "running")
        self.assertIsNotNone(status["lease"]["expires_at"])
        run.controller("end", "--feature", FEATURE, "--holder", "other", check=False)
        self.assertEqual(run.graduate()["result"], "ready")

    def test_regeneration_needs_confirmation(self):
        run = self.project(FIRST_PASS, artifacts=("plan.md",))
        self.assertEqual(run.start(holder="h1")["status"], "failed")
        self.assertEqual(run.keys(), [])
        self.assertEqual(run.status()["state"], "new")
        self.assertEqual(run.graduate(regenerate="confirmed")["result"], "ready")


class ConsentTests(WorkflowTestCase):
    def step_output(self, run):
        state = json.loads((run.project / ".specify" / "workflows" / "runs" / run.result["run_id"] / "state.json")
                           .read_text(encoding="utf-8"))
        output = state["step_results"]["begin"]["output"]
        return json.loads(output["stdout"]), output["stderr"]

    def test_direct_run_without_consent_fails_before_any_phase(self):
        for env in ({}, {"SPECKIT_COPILOT_ALLOW_ALL_TOOLS": "0"}):
            with self.subTest(env=env):
                run = self.project(FIRST_PASS, consent=False)
                result = run.start(env=env)
                self.assertEqual((result["status"], result["current_step_id"]), ("failed", "begin"))
                self.assertEqual(run.keys(), [])
                error, stderr = self.step_output(run)
                self.assertEqual(error["kind"], "consent_missing")
                self.assertIn("/speckit-factory-graduate", error["error"])
                self.assertIn("/speckit-factory-graduate", stderr)
                self.assertFalse((run.project / ".specify" / "factory" / "local" / "graduate").exists())

    def test_stale_consent_fails_until_given_again(self):
        run = self.project(FIRST_PASS)
        record = next((run.project / ".specify" / "factory" / "local" / "consent").glob("*.json"))
        data = json.loads(record.read_text(encoding="utf-8"))
        record.write_text(json.dumps({**data, "scope": "0" * 64}), encoding="utf-8")
        self.assertEqual(run.controller("consent", "status")["consent"], "stale")
        run.start()
        self.assertEqual(self.step_output(run)[0]["kind"], "consent_stale")
        self.assertEqual(run.keys(), [])
        run.controller("consent", "grant")
        self.assertEqual(run.graduate()["result"], "ready")

    def test_revoked_consent_blocks_the_next_run(self):
        run = self.project(FIRST_PASS)
        self.assertEqual(run.controller("consent", "revoke"), {"removed": True})
        run.start()
        self.assertEqual(self.step_output(run)[0]["kind"], "consent_missing")
        self.assertEqual(run.keys(), [])


class InterpreterTests(WorkflowTestCase):
    """The shipped run lines run with each kind of interpreter the command can select (spec 016)."""

    def assert_ready(self, status):
        self.assertEqual((status["state"], status["result"]), ("done", "ready"))

    def test_override_interpreter_in_a_folder_with_a_space(self):
        folder = tempfile.TemporaryDirectory(prefix="graduate py env ")
        self.addCleanup(folder.cleanup)
        interpreter = make_venv(Path(folder.name) / "venv")
        for variable in python_candidates.OVERRIDES:
            with self.subTest(variable=variable):
                run = self.project(FIRST_PASS)
                extra = {variable: str(interpreter)}
                candidate = python_candidates.select(run.project, run._env(extra))
                self.assertEqual(candidate.source, f"override ({variable})")
                self.assert_ready(run.graduate(python=candidate.value, env=extra))

    def test_project_venv_interpreter(self):
        run = self.project(FIRST_PASS)
        make_venv(run.project / ".venv")
        candidate = python_candidates.select(run.project, run._env())
        self.assertEqual((candidate.value, candidate.source), (python_candidates.VENV, "project .venv"))
        self.assert_ready(run.graduate(python=candidate.value))

    def test_shipped_default_without_python_input(self):
        if not python_candidates.works("python3"):
            self.skipTest("python3 does not run Python 3 here")
        self.assert_ready(self.project(FIRST_PASS).graduate(python=None))

    def test_refused_python_values_start_no_run(self):
        for value in ("cmd /c echo", "python; echo"):
            with self.subTest(value=value):
                run = self.project(FIRST_PASS)
                before = run.status()
                with self.assertRaises(AssertionError) as caught:
                    run.start(python=value)
                self.assertIn("not in allowed values", str(caught.exception))
                self.assertFalse((run.project / ".specify" / "workflows" / "runs").exists())
                self.assertEqual(run.status(), before)
                self.assertEqual(run.keys(), [])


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
            for resource in ("workflows/graduate.py", "workflows/phase.py"):
                self.assertEqual((graduate / resource).read_bytes(), (source / resource).read_bytes(), resource)
            prepare = skills / "speckit-factory-prepare"
            bundled = [p.relative_to(source).as_posix() for p in (source / "github").rglob("*") if p.is_file()]
            for resource in ("workflows/prepare.yml", "workflows/prepare.py", *bundled):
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

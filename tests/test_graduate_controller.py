"""Controller unit tests: state, lease, transitions, answers, consent and recovery (no Spec Kit, no Copilot)."""

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

CONTROLLER = Path(__file__).resolve().parents[1] / "src" / "factory" / "workflows" / "graduate.py"
spec = importlib.util.spec_from_file_location("graduate_controller", CONTROLLER)
graduate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(graduate)

FEATURE = "specs/001-demo"
CLARIFY_DONE = {"phase": "clarify", "outcome": "complete"}
PLAN_DONE = {"phase": "plan", "outcome": "complete"}
TASKS_DONE = {"phase": "tasks", "outcome": "complete"}


def question(phase, qid="q1", choices=None):
    item = {"id": qid, "prompt": f"{phase} question {qid}?"}
    if choices:
        item["choices"] = choices
    return {"phase": phase, "outcome": "decision", "questions": [item]}


def finding(artifact, severity="HIGH", fid=None):
    return {"id": fid or f"{artifact}-{severity}", "severity": severity, "artifact": artifact, "summary": "s"}


def analysis(findings=(), medium=0, low=0, route=None, **overrides):
    findings = list(findings)
    outcome = {"phase": "analyze", "outcome": "complete",
               "critical": sum(f["severity"] == "CRITICAL" for f in findings),
               "high": sum(f["severity"] == "HIGH" for f in findings), "medium": medium, "low": low,
               "route": route or graduate.expected_route(findings), "findings": findings, "report": "r"}
    outcome.update(overrides)
    return outcome


CLEAR = analysis()


class ControllerCase(unittest.TestCase):
    """A temporary project with a fixed OS identity and a controllable clock."""

    user = "HOST\\alice"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "project"
        (self.root / FEATURE).mkdir(parents=True)
        (self.root / FEATURE / "spec.md").write_text("# Spec\n", encoding="utf-8")
        self.clock = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
        for name, value in (("os_identity", lambda: self.user), ("now", lambda: self.clock)):
            patcher = mock.patch.object(graduate, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def call(self, *argv, root=None):
        return graduate.run(list(argv), root or self.root)

    def ok(self, *argv, root=None):
        code, result = self.call(*argv, root=root)
        self.assertEqual(code, 0, result)
        return result

    def fails(self, kind, *argv, root=None):
        code, result = self.call(*argv, root=root)
        self.assertEqual(code, 1, result)
        self.assertEqual(result["kind"], kind, result)
        return result

    def folder(self):
        return graduate.graduation_dir(self.root, FEATURE)

    def state(self):
        return json.loads((self.folder() / "state.json").read_text(encoding="utf-8"))

    def begin(self, holder="h1", **extra):
        self.ok("consent", "grant")
        args = ["begin", "--feature", FEATURE, "--holder", holder]
        for key, value in extra.items():
            args += [f"--{key}", value]
        return self.ok(*args)["holder"]

    def step(self, outcome, holder="h1", raw=None):
        """Run one decide → phase → record cycle with a scripted outcome; return the request."""
        decided = self.ok("next", "--feature", FEATURE, "--holder", holder)
        self.assertEqual(decided["action"], "phase", self.state())
        request = json.loads(Path(decided["request"]).read_text(encoding="utf-8"))
        if outcome is not None or raw is not None:
            Path(request["outcome"]).write_text(raw if raw is not None else json.dumps(outcome), encoding="utf-8")
        self.ok("record", "--feature", FEATURE, "--holder", holder)
        return request

    def decide(self, holder="h1"):
        return self.ok("next", "--feature", FEATURE, "--holder", holder)["action"]

    def answer(self, answers):
        return self.call("answer", "--feature", FEATURE, "--payload", json.dumps({"answers": answers}))

    def new_run(self, holder):
        self.ok("end", "--feature", FEATURE, "--holder", self.current)
        self.current = holder
        self.ok("begin", "--feature", FEATURE, "--holder", holder)

    def ask_and_answer(self, phase, answer="A", qid="q1"):
        """A phase asks; the run ends, the user answers, and a new run starts."""
        self.step(question(phase, qid, ["A", "B"]), holder=self.current)
        self.assertEqual(self.decide(self.current), "stop")
        self.ok("end", "--feature", FEATURE, "--holder", self.current)
        self.assertEqual(self.answer({qid: answer})[0], 0)
        self.current = f"{self.current}+"
        self.ok("begin", "--feature", FEATURE, "--holder", self.current)

    def start(self):
        self.current = self.begin("r0")


class StorageAndStateTests(ControllerCase):
    def test_local_folder_ignores_itself(self):
        folder = graduate.local_dir(self.root)
        self.assertEqual((folder / ".gitignore").read_text(encoding="utf-8"), "*\n")
        self.assertEqual(folder, self.root / ".specify" / "factory" / "local")

    def test_feature_key_is_stable_readable_and_distinct(self):
        key = graduate.feature_key(FEATURE)
        self.assertEqual(key, graduate.feature_key(FEATURE))
        self.assertTrue(key.startswith("specs-001-demo-"))
        self.assertNotEqual(key, graduate.feature_key("specs/001_demo"))

    def test_feature_outside_the_project_is_rejected(self):
        self.fails("usage", "status", "--feature", str(Path(self._tmp.name)))

    def test_begin_creates_a_valid_state(self):
        self.begin()
        state = self.state()
        self.assertEqual(state, graduate.validate_state(state, FEATURE))
        self.assertEqual((state["next"], state["clarify_answered"], state["remediation_round"]),
                         ("clarify", 0, 0))

    def test_strict_schema_rejects_foreign_or_out_of_range_state(self):
        self.begin()
        self.call("end", "--feature", FEATURE, "--holder", "h1")
        for mutate in (lambda s: s.update(extra=1), lambda s: s.pop("history"),
                       lambda s: s.update(clarify_answered=6), lambda s: s.update(remediation_round=-1),
                       lambda s: s.update(next="implement"), lambda s: s.update(result="maybe"),
                       lambda s: s.update(schema=2), lambda s: s.update(feature="specs/other"),
                       lambda s: s.update(failure={"kind": "lease_held"})):
            with self.subTest(mutate=mutate):
                state = graduate.new_state(FEATURE, False)
                mutate(state)
                (self.folder() / "state.json").write_text(json.dumps(state), encoding="utf-8")
                self.fails("state_invalid", "status", "--feature", FEATURE)
        (self.folder() / "state.json").write_text("{not json", encoding="utf-8")
        self.fails("state_invalid", "begin", "--feature", FEATURE, "--holder", "h2")

    def test_writes_are_atomic_and_leave_no_temporary_files(self):
        self.begin()
        self.step(CLARIFY_DONE)
        self.assertEqual(sorted(p.name for p in self.folder().iterdir()),
                         ["lease.json", "outcome.json", "request.json", "state.json"])

    def test_finished_graduation_is_archived_when_graduate_runs_again(self):
        self.begin()
        for outcome in (CLARIFY_DONE, PLAN_DONE, TASKS_DONE, CLEAR):
            self.step(outcome)
        self.ok("end", "--feature", FEATURE, "--holder", "h1")
        (self.root / FEATURE / "plan.md").write_text("x", encoding="utf-8")
        self.fails("regenerate_unconfirmed", "begin", "--feature", FEATURE, "--holder", "h2")
        self.ok("begin", "--feature", FEATURE, "--holder", "h2", "--regenerate", "confirmed")
        self.assertEqual(self.state()["result"], None)
        self.assertTrue(self.state()["regenerate_confirmed"])
        self.assertEqual(len(list((self.folder() / "archive").iterdir())), 1)

    def test_regeneration_is_confirmed_once_per_graduation(self):
        (self.root / FEATURE / "tasks.md").write_text("x", encoding="utf-8")
        self.ok("consent", "grant")
        result = self.fails("regenerate_unconfirmed", "begin", "--feature", FEATURE, "--holder", "h1")
        self.assertIn("tasks.md", result["error"])
        self.assertFalse((self.folder() / "state.json").exists())
        self.assertFalse((self.folder() / "lease.json").exists())
        self.ok("begin", "--feature", FEATURE, "--holder", "h1", "--regenerate", "confirmed")
        self.call("end", "--feature", FEATURE, "--holder", "h1")
        self.ok("begin", "--feature", FEATURE, "--holder", "h2")


class LeaseTests(ControllerCase):
    def test_acquire_renew_release(self):
        self.begin("h1")
        lease = json.loads((self.folder() / "lease.json").read_text(encoding="utf-8"))
        self.assertEqual(lease, {"holder": "h1", "renewed_at": "2026-12-18T12:00:00Z"})
        self.clock += timedelta(minutes=5)
        self.decide("h1")
        self.assertEqual(json.loads((self.folder() / "lease.json").read_text())["renewed_at"], "2026-12-18T12:05:00Z")
        self.assertEqual(self.call("end", "--feature", FEATURE, "--holder", "h1")[1]["kind"], "phase_error")
        self.assertFalse((self.folder() / "lease.json").exists())

    def test_generated_holder_when_none_is_given(self):
        self.ok("consent", "grant")
        holder = self.ok("begin", "--feature", FEATURE)["holder"]
        self.assertRegex(holder, r"^[0-9a-f]{32}$")

    def test_concurrent_start_is_refused_with_expiry(self):
        self.begin("h1")
        result = self.fails("lease_held", "begin", "--feature", FEATURE, "--holder", "h2")
        self.assertEqual(result["lease"]["expires_at"], "2026-12-18T12:20:00Z")
        self.fails("lease_held", "next", "--feature", FEATURE, "--holder", "h2")
        self.assertEqual(self.ok("end", "--feature", FEATURE, "--holder", "h2"), {"released": False})
        self.assertTrue((self.folder() / "lease.json").exists())

    def test_stale_lease_is_taken_over(self):
        self.begin("h1")
        self.clock += timedelta(minutes=20)
        self.ok("begin", "--feature", FEATURE, "--holder", "h2")
        self.fails("lease_held", "next", "--feature", FEATURE, "--holder", "h1")
        self.assertEqual(self.decide("h2"), "phase")

    def test_status_reports_a_running_graduation_and_answers_wait_for_it(self):
        self.begin("h1")
        self.step(question("clarify"))
        status = self.ok("status", "--feature", FEATURE)
        self.assertEqual(status["state"], "running")
        self.assertEqual(status["lease"]["expires_at"], "2026-12-18T12:20:00Z")
        self.fails("lease_held", "answer", "--feature", FEATURE, "--payload", '{"answers":{"q1":"x"}}')


class TransitionTests(ControllerCase):
    def setUp(self):
        super().setUp()
        self.start()

    def run_through(self, *outcomes):
        for outcome in outcomes:
            self.step(outcome, holder=self.current)

    def test_clarify_complete_moves_to_plan(self):
        self.run_through(CLARIFY_DONE)
        self.assertEqual(self.state()["next"], "plan")

    def test_clarify_question_waits_and_continuation_counts_the_round(self):
        self.ask_and_answer("clarify")
        request = self.step(CLARIFY_DONE, holder=self.current)
        self.assertTrue(request["continuation"])
        state = self.state()
        self.assertEqual((state["next"], state["clarify_answered"]), ("clarify", 1))
        self.run_through(CLARIFY_DONE)
        self.assertEqual(self.state()["next"], "plan")

    def test_clarify_limit_reports_not_ready_clarification(self):
        for _ in range(5):
            self.ask_and_answer("clarify")
            self.run_through(CLARIFY_DONE)
        self.assertEqual(self.state()["clarify_answered"], 5)
        self.run_through(question("clarify", "last"))
        state = self.state()
        self.assertEqual((state["result"], state["next"]), ("not_ready_clarification", None))
        self.assertEqual(state["pending"]["questions"][0]["id"], "last")
        self.assertEqual(self.decide(self.current), "stop")
        self.assertEqual(self.ok("status", "--feature", FEATURE)["pending"]["questions"][0]["id"], "last")

    def test_plan_and_tasks_complete_and_continue(self):
        self.run_through(CLARIFY_DONE)
        self.ask_and_answer("plan")
        self.run_through(PLAN_DONE)
        self.assertEqual(self.state()["next"], "tasks")
        self.ask_and_answer("tasks")
        self.run_through(TASKS_DONE)
        self.assertEqual(self.state()["next"], "analyze")

    def test_analyze_without_blocking_findings_is_ready(self):
        self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE, analysis(medium=2, low=1))
        state = self.state()
        self.assertEqual((state["result"], state["remediation_round"]), ("ready", 0))
        self.assertEqual(self.decide(self.current), "stop")

    def test_analyze_continuation_is_handled_like_analyze(self):
        self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE)
        self.ask_and_answer("analyze")
        request = self.step(analysis([finding("tasks")]), holder=self.current)
        self.assertTrue(request["continuation"])
        state = self.state()
        self.assertEqual((state["next"], state["remediation_round"]), ("tasks", 1))

    def test_each_route_restarts_at_its_phase(self):
        for artifact, phase in (("spec", "clarify"), ("plan", "plan"), ("tasks", "tasks")):
            with self.subTest(artifact=artifact):
                self.setUp()
                self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE, analysis([finding(artifact)]))
                state = self.state()
                self.assertEqual((state["next"], state["remediation_round"]), (phase, 1))
                self.assertEqual(state["findings"], [finding(artifact)])
                request = self.step({"phase": phase, "outcome": "complete"}, holder=self.current)
                self.assertIn(f"{artifact}-HIGH", request["prompt"])

    def test_mixed_findings_pick_the_earliest_artifact(self):
        for findings, phase in (([finding("tasks"), finding("spec", "CRITICAL")], "clarify"),
                                ([finding("tasks"), finding("plan")], "plan")):
            with self.subTest(phase=phase):
                self.setUp()
                self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE, analysis(findings))
                self.assertEqual(self.state()["next"], phase)

    def test_remediation_clarify_loop_has_its_own_limit(self):
        for _ in range(3):
            self.ask_and_answer("clarify")
            self.run_through(CLARIFY_DONE)
        self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE, analysis([finding("spec")]))
        self.assertEqual(self.state()["clarify_answered"], 0)
        for _ in range(5):
            self.ask_and_answer("clarify")
            self.run_through(CLARIFY_DONE)
        self.run_through(CLARIFY_DONE)
        self.assertEqual((self.state()["next"], self.state()["clarify_answered"]), ("plan", 5))

    def test_remediation_limit_reports_not_ready_findings(self):
        self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE)
        for round_ in range(1, 6):
            self.run_through(analysis([finding("tasks")]), TASKS_DONE)
            self.assertEqual(self.state()["remediation_round"], round_)
        self.run_through(analysis([finding("tasks"), finding("plan", "CRITICAL")]))
        state = self.state()
        self.assertEqual((state["result"], state["remediation_round"]), ("not_ready_findings", 5))
        self.assertEqual(len(state["last_analyze"]["findings"]), 2)

    def test_remediation_limit_after_a_round_that_asked(self):
        self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE)
        for _ in range(4):
            self.run_through(analysis([finding("plan")]), PLAN_DONE, TASKS_DONE)
        self.run_through(analysis([finding("plan")]))
        self.ask_and_answer("plan")
        self.run_through(PLAN_DONE, TASKS_DONE)
        self.ask_and_answer("analyze")
        self.run_through(analysis([finding("plan")]))
        self.assertEqual(self.state()["result"], "not_ready_findings")

    def test_questions_in_a_remediation_round_continue_from_the_asking_phase(self):
        self.run_through(CLARIFY_DONE, PLAN_DONE, TASKS_DONE, analysis([finding("plan")]))
        self.run_through(PLAN_DONE)
        self.ask_and_answer("tasks", "B")
        request = self.step(TASKS_DONE, holder=self.current)
        self.assertEqual((request["phase"], request["round"], request["continuation"]), ("tasks", 1, True))
        self.assertIn('"answers":{"q1":"B"}', request["prompt"])
        self.assertIn('"questions":[{"id":"q1","prompt":"tasks question q1?","choices":["A","B"]}]',
                      request["prompt"])
        self.assertIn("plan-HIGH", request["prompt"])
        self.assertEqual(self.state()["next"], "analyze")

    def test_continuation_that_asks_again_is_invalid_output(self):
        self.ask_and_answer("clarify")
        self.step(question("clarify", "again"), holder=self.current)
        failure = self.state()["failure"]
        self.assertEqual((failure["kind"], failure["phase"]), ("invalid_output", "clarify"))
        self.assertEqual(self.state()["answers"], {"q1": "A"})


class OutcomeValidationTests(unittest.TestCase):
    def rejects(self, outcome, kind, phase="plan", continuation=False):
        with self.assertRaises(graduate.PhaseFailure) as caught:
            graduate.validate_outcome(outcome, phase, continuation)
        self.assertEqual(caught.exception.kind, kind)

    def test_generic_outcome_rules(self):
        for bad in ([], "x", None, {"phase": "tasks", "outcome": "complete"}, {"phase": "plan"},
                    {"phase": "plan", "outcome": "done"}, {"phase": "plan", "outcome": "failed"},
                    {"phase": "plan", "outcome": "decision"},
                    {"phase": "plan", "outcome": "decision", "questions": []},
                    {"phase": "plan", "outcome": "decision", "questions": [{"id": "", "prompt": "p"}]},
                    {"phase": "plan", "outcome": "decision", "questions": [{"id": "a", "prompt": " "}]},
                    {"phase": "plan", "outcome": "decision", "questions": [{"id": "a", "prompt": "p"},
                                                                          {"id": "a", "prompt": "q"}]},
                    {"phase": "plan", "outcome": "decision", "questions": [{"id": "a", "prompt": "p", "choices": []}]},
                    {"phase": "plan", "outcome": "decision", "questions": [{"id": "a", "prompt": "p", "choices": [1]}]}):
            with self.subTest(bad=bad):
                self.rejects(bad, "invalid_output")
        self.rejects(question("plan"), "invalid_output", continuation=True)
        self.rejects({"phase": "plan", "outcome": "error", "message": "boom"}, "phase_error")

    def test_analyze_consistency_rules(self):
        cases = [
            analysis(critical=-1), analysis(high=1.0), analysis(medium="1"), analysis(low=True),
            analysis(route="later"), analysis([finding("plan")], route="none"),
            analysis(route="plan"), analysis([finding("tasks"), finding("plan")], route="tasks"),
            analysis([{"id": "x", "severity": "LOW", "artifact": "plan", "summary": "s"}], route="plan"),
            analysis([{"id": "x", "severity": "HIGH", "artifact": "code", "summary": "s"}], route="plan"),
            analysis([finding("plan")], high=2), {**analysis(), "findings": None}, {**analysis(), "report": 1},
        ]
        for bad in cases:
            with self.subTest(bad=bad):
                self.rejects(bad, "inconsistent_analyze", phase="analyze")

    def test_valid_outcomes_pass(self):
        for outcome, phase in ((CLARIFY_DONE, "clarify"), (question("tasks"), "tasks"),
                               (analysis([finding("spec"), finding("tasks", "CRITICAL")], medium=3), "analyze")):
            self.assertEqual(graduate.validate_outcome(outcome, phase, False), outcome)


class MalformedOutputTests(ControllerCase):
    def test_malformed_truncated_or_missing_output_is_invalid_output_at_every_phase(self):
        bad_outputs = ('{"phase":"%s","phase":"%s","outcome":"complete"}', '{"phase":"%s', "", "Done.",
                       '{"phase":"%s","outcome":"complete"}{}', "NaN", None)
        self.begin("h0")
        holder = "h0"
        for phase, done in (("clarify", CLARIFY_DONE), ("plan", PLAN_DONE), ("tasks", TASKS_DONE),
                            ("analyze", None)):
            for index, raw in enumerate(bad_outputs):
                with self.subTest(phase=phase, raw=raw):
                    text = raw.replace("%s", phase) if raw is not None else None
                    request = self.step(None, holder=holder, raw=text)
                    self.assertEqual(request["phase"], phase)
                    failure = self.state()["failure"]
                    self.assertEqual((failure["kind"], failure["phase"]), ("invalid_output", phase))
                    self.fails("invalid_output", "end", "--feature", FEATURE, "--holder", holder)
                    holder = f"{phase}{index}"
                    self.ok("begin", "--feature", FEATURE, "--holder", holder)
            if done is not None:
                self.step(done, holder=holder)
        self.assertEqual([entry["outcome"] for entry in self.state()["history"]].count("invalid_output"), 28)


class AnswerTests(ControllerCase):
    def setUp(self):
        super().setUp()
        self.begin()
        self.step({"phase": "clarify", "outcome": "decision", "questions": [
            {"id": "q1", "prompt": "Pick", "choices": ["Yes", "No"]}, {"id": "q2", "prompt": "Why?"}]})
        self.ok("end", "--feature", FEATURE, "--holder", "h1")

    def test_exact_answers_are_stored(self):
        self.assertEqual(self.answer({"q1": "No", "q2": "  because  "}), (0, {"recorded": ["q1", "q2"]}))
        self.assertEqual(self.state()["answers"], {"q1": "No", "q2": "  because  "})
        self.assertEqual(self.ok("status", "--feature", FEATURE)["state"], "ready_to_run")

    def test_invalid_answers_leave_the_state_unchanged(self):
        before = self.state()
        for answers in ({}, {"q1": "No"}, {"q1": "No", "q2": "x", "q3": "y"}, {"q1": "no", "q2": "x"},
                        {"q1": "No", "q2": ""}, {"q1": "No", "q2": 3}):
            with self.subTest(answers=answers):
                code, result = self.answer(answers)
                self.assertEqual((code, result["kind"]), (1, "invalid_answers"))
                self.assertEqual(self.state(), before)
        for payload in ("not json", '{"q1":"No"}', '{"answers":[]}', '{"answers":{},"extra":1}'):
            self.fails("invalid_answers", "answer", "--feature", FEATURE, "--payload", payload)
        self.assertEqual(self.state(), before)
        status = self.ok("status", "--feature", FEATURE)
        self.assertEqual((status["state"], status["pending"]["questions"][1]["id"]), ("waiting", "q2"))

    def test_without_answers_the_next_run_stops_at_the_same_questions(self):
        self.ok("begin", "--feature", FEATURE, "--holder", "h2")
        self.assertEqual(self.decide("h2"), "stop")
        self.assertEqual(self.state()["pending"]["questions"][0]["id"], "q1")

    def test_answers_without_pending_questions_are_rejected(self):
        self.answer({"q1": "No", "q2": "x"})
        self.ok("begin", "--feature", FEATURE, "--holder", "h2")
        self.step(CLARIFY_DONE, holder="h2")
        self.call("end", "--feature", FEATURE, "--holder", "h2")
        self.fails("invalid_answers", "answer", "--feature", FEATURE, "--payload", '{"answers":{}}')


class RecoveryTests(ControllerCase):
    def test_stored_failure_kinds_stop_the_run_and_clear_on_the_next_valid_outcome(self):
        cases = {"invalid_output": dict(raw="oops"),
                 "phase_error": dict(outcome={"phase": "clarify", "outcome": "error", "message": "boom"}),
                 "inconsistent_analyze": None}
        for kind, step in cases.items():
            with self.subTest(kind=kind):
                self.setUp()
                self.begin("h1")
                if step is None:
                    for outcome in (CLARIFY_DONE, PLAN_DONE, TASKS_DONE):
                        self.step(outcome)
                    self.step(analysis(critical=1))
                else:
                    self.step(step.get("outcome"), raw=step.get("raw"))
                state = self.state()
                self.assertEqual(state["failure"]["kind"], kind)
                self.assertEqual(state["failure"]["run"], "h1")
                self.assertEqual(state["in_flight"], None)
                phase = state["failure"]["phase"]
                self.assertEqual(state["next"], phase)
                self.assertEqual(self.decide("h1"), "stop")
                self.fails(kind, "end", "--feature", FEATURE, "--holder", "h1")
                self.assertFalse((self.folder() / "lease.json").exists())
                self.assertEqual(self.ok("status", "--feature", FEATURE)["state"], "failed")
                self.ok("begin", "--feature", FEATURE, "--holder", "h2")
                self.step(CLEAR if phase == "analyze" else {"phase": phase, "outcome": "complete"}, holder="h2")
                self.assertIsNone(self.state()["failure"])

    def test_budget_exhausted_is_recorded_when_a_phase_is_still_due(self):
        self.begin("h1")
        self.step(CLARIFY_DONE)
        result = self.fails("budget_exhausted", "end", "--feature", FEATURE, "--holder", "h1")
        self.assertIn("Run Graduate again", result["error"])
        self.assertEqual(self.state()["failure"]["kind"], "budget_exhausted")
        self.assertEqual(self.state()["next"], "plan")
        self.ok("begin", "--feature", FEATURE, "--holder", "h2")
        self.step(PLAN_DONE, holder="h2")
        self.assertIsNone(self.state()["failure"])

    def test_interrupted_phase_is_reported_and_cleared_by_the_next_run(self):
        self.begin("h1")
        self.step(CLARIFY_DONE)
        self.decide("h1")
        self.assertEqual(self.state()["in_flight"], {"phase": "plan", "round": 0})
        self.clock += timedelta(minutes=21)
        status = self.ok("status", "--feature", FEATURE)
        self.assertEqual(status["state"], "interrupted")
        self.assertEqual((status["failure"]["phase"], status["failure"]["kind"]), ("plan", "phase_error"))
        self.ok("begin", "--feature", FEATURE, "--holder", "h2")
        self.assertIsNone(self.state()["in_flight"])
        self.assertEqual(self.state()["history"][-1], {"phase": "plan", "round": 0, "outcome": "interrupted"})
        request = self.step(PLAN_DONE, holder="h2")
        self.assertEqual(request["phase"], "plan")

    def test_command_releases_the_lease_after_an_abnormal_end(self):
        self.begin("h1")
        self.decide("h1")
        result = self.fails("phase_error", "end", "--feature", FEATURE, "--holder", "h1")
        self.assertIn("clarify", result["error"])
        self.assertFalse((self.folder() / "lease.json").exists())
        self.assertEqual(self.ok("status", "--feature", FEATURE)["state"], "interrupted")
        self.ok("begin", "--feature", FEATURE, "--holder", "h2")

    def test_error_only_kinds_leave_the_state_unchanged(self):
        self.begin("h1")
        before = self.state()
        self.fails("lease_held", "begin", "--feature", FEATURE, "--holder", "h2")
        self.fails("invalid_answers", "answer", "--feature", FEATURE, "--payload", "{}")
        self.ok("consent", "revoke")
        self.fails("consent_missing", "begin", "--feature", FEATURE, "--holder", "h1")
        self.assertEqual(self.state(), before)


class ConsentTests(ControllerCase):
    def consent(self, root=None):
        return self.ok("consent", "status", root=root)["consent"]

    def git_init(self, path):
        (path / ".git").mkdir(parents=True)

    def test_consent_text_states_everything_the_user_agrees_to(self):
        text = self.ok("consent", "status")["text"]
        for phrase in ("its own Copilot CLI process", "cannot see or type into", "approved automatically",
                       "shell commands and file writes", "SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0",
                       "local run state", "must not contain secrets", "this OS user",
                       "all of its worktrees", "/speckit-factory-graduate revoke-consent"):
            self.assertIn(phrase, text)

    def test_grant_reuse_and_record_contents(self):
        self.git_init(self.root)
        self.assertEqual(self.consent(), "missing")
        self.assertEqual(self.ok("consent", "grant"), {"consent": "valid", "user": self.user})
        self.assertEqual(self.consent(), "valid")
        records = list((self.root / ".git" / "speckit-factory" / "consent").iterdir())
        self.assertEqual(len(records), 1)
        record = json.loads(records[0].read_text(encoding="utf-8"))
        self.assertEqual(record, {"schema": 1, "user": self.user, "scope": graduate.consent_scope(),
                                  "granted_at": "2026-12-18T12:00:00Z"})

    def test_another_user_needs_their_own_consent(self):
        self.git_init(self.root)
        self.ok("consent", "grant")
        with mock.patch.object(graduate, "os_identity", lambda: "HOST\\bob"):
            self.assertEqual(self.consent(), "missing")
            self.fails("consent_missing", "begin", "--feature", FEATURE)
            self.assertEqual(self.ok("consent", "revoke"), {"removed": False})
        self.assertEqual(self.consent(), "valid")

    def test_separate_clone_needs_its_own_consent(self):
        self.git_init(self.root)
        self.ok("consent", "grant")
        clone = Path(self._tmp.name) / "clone"
        self.git_init(clone)
        self.assertEqual(self.consent(root=clone), "missing")

    def test_worktrees_share_the_clone_consent(self):
        self.git_init(self.root)
        gitdir = self.root / ".git" / "worktrees" / "wt"
        gitdir.mkdir(parents=True)
        (gitdir / "commondir").write_text("../..\n", encoding="utf-8")
        worktree = Path(self._tmp.name) / "wt"
        (worktree / "sub").mkdir(parents=True)
        (worktree / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
        self.ok("consent", "grant", root=worktree / "sub")
        self.assertEqual(self.consent(), "valid")
        self.assertEqual(graduate.git_common_dir(worktree), (self.root / ".git").resolve())

    def test_malformed_git_entries_are_ignored(self):
        self.git_init(Path(self._tmp.name))
        (self.root / ".git").write_text("not a gitdir line\n", encoding="utf-8")
        self.assertEqual(graduate.git_common_dir(self.root), (Path(self._tmp.name) / ".git").resolve())

    def test_project_without_git_keeps_consent_in_the_ignored_local_folder(self):
        with mock.patch.object(graduate, "git_common_dir", lambda start: None):
            self.ok("consent", "grant")
            local = self.root / ".specify" / "factory" / "local"
            self.assertEqual((local / ".gitignore").read_text(encoding="utf-8"), "*\n")
            self.assertEqual(len(list((local / "consent").iterdir())), 1)
            self.assertEqual(self.consent(), "valid")

    def test_changed_consent_text_makes_the_record_stale(self):
        self.ok("consent", "grant")
        with mock.patch.object(graduate, "CONSENT_TEXT", graduate.CONSENT_TEXT + " Changed."):
            self.assertEqual(self.consent(), "stale")
            result = self.fails("consent_stale", "begin", "--feature", FEATURE)
            self.assertIn("/speckit-factory-graduate", result["error"])
            self.ok("consent", "grant")
            self.assertEqual(self.consent(), "valid")

    def test_revoke_removes_only_the_current_users_record(self):
        self.ok("consent", "grant")
        with mock.patch.object(graduate, "os_identity", lambda: "HOST\\bob"):
            self.ok("consent", "grant")
        self.assertEqual(self.ok("consent", "revoke"), {"removed": True})
        self.assertEqual(self.ok("consent", "revoke"), {"removed": False})
        self.assertEqual(self.consent(), "missing")
        with mock.patch.object(graduate, "os_identity", lambda: "HOST\\bob"):
            self.assertEqual(self.consent(), "valid")

    def test_unreadable_or_malformed_records_count_as_missing(self):
        self.ok("consent", "grant")
        path = graduate.consent_path(self.root, self.user)
        good = json.loads(path.read_text(encoding="utf-8"))
        for bad in ("", "{", "[]", json.dumps({**good, "extra": 1}), json.dumps({**good, "user": "HOST\\bob"}),
                    json.dumps({**good, "schema": True}), json.dumps({**good, "granted_at": "yesterday"}),
                    '{"schema":1,"schema":1,"user":"x","scope":"y","granted_at":"z"}'):
            with self.subTest(bad=bad):
                path.write_text(bad, encoding="utf-8")
                self.assertEqual(self.consent(), "missing")

    def test_missing_consent_blocks_begin_before_any_state_or_lease(self):
        result = self.fails("consent_missing", "begin", "--feature", FEATURE)
        self.assertIn("/speckit-factory-graduate", result["error"])
        self.assertFalse(self.folder().joinpath("state.json").exists())
        self.assertFalse(self.folder().joinpath("lease.json").exists())

    def test_opt_out_does_not_change_the_consent_rules(self):
        with mock.patch.dict(os.environ, {"SPECKIT_COPILOT_ALLOW_ALL_TOOLS": "0"}):
            self.assertEqual(self.consent(), "missing")
            self.fails("consent_missing", "begin", "--feature", FEATURE)
            self.ok("consent", "grant")
            self.assertEqual(self.consent(), "valid")

    def test_record_stays_out_of_git_status(self):
        git = shutil.which("git")
        if git is None:
            self.skipTest("Git is not installed; the git status check did not run")
        subprocess.run([git, "init", "-q", str(self.root)], check=True)
        self.ok("consent", "grant")
        self.ok("begin", "--feature", FEATURE, "--holder", "h1")
        status = subprocess.run([git, "status", "--porcelain", "--untracked-files=all"], cwd=self.root,
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(status.split(), ["??", f"{FEATURE}/spec.md"])


class OsIdentityTests(unittest.TestCase):
    def test_real_os_identity_is_not_taken_from_the_environment(self):
        identity = graduate.os_identity()
        self.assertTrue(identity)
        with mock.patch.dict(os.environ, {"USERNAME": "spoofed", "USER": "spoofed", "LOGNAME": "spoofed"}):
            self.assertEqual(graduate.os_identity(), identity)
        self.assertNotEqual(identity, "spoofed")


if __name__ == "__main__":
    unittest.main()

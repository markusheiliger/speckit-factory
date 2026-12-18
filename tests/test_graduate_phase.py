import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest import mock


launcher = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "src/factory/workflows/phase.py")
)
phase_outcome = launcher["phase_outcome"]


def stream(*messages):
    events = [{"type": "assistant.message", "data": {"content": message}} for message in messages]
    return "\n".join(map(json.dumps, [*events, {"type": "result", "exitCode": 0}]))


class GraduatePhaseTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name)
        self.outcome = self.folder / "outcome.json"

    def request(self, phase="analyze", prompt="Analyze the feature.", **overrides):
        data = {"phase": phase, "round": 0, "continuation": False, "prompt": prompt,
                "outcome": str(self.outcome), **overrides}
        path = self.folder / "request.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def launch(self, env, side_effect=None, return_value=None):
        with mock.patch.dict(os.environ, env), mock.patch("shutil.which", return_value="copilot"), mock.patch(
            "subprocess.run", side_effect=side_effect, return_value=return_value,
        ) as run, mock.patch("sys.stdout", new_callable=io.StringIO) as stdout, mock.patch("sys.stderr"):
            code = launcher["main"]()
        return code, run, stdout.getvalue()

    def test_child_failure_evaluates_and_is_written_as_an_error_outcome(self):
        native_error = subprocess.CompletedProcess(["copilot"], 7, b"", b"")
        status_result = subprocess.CompletedProcess([], 0, '{"status":"ok"}\n', "")
        code, run, stdout = self.launch(
            {"GRADUATE_REQUEST": self.request(), "GRADUATE_FEATURE": "specs/example"},
            side_effect=[native_error, status_result])
        self.assertEqual(code, 0)
        invocation = run.call_args_list[1]
        self.assertEqual(invocation.args[0][-1], "complete")
        self.assertEqual(json.loads(invocation.kwargs["input"]), {
            "feature_dir": str(Path("specs", "example").absolute()), "outcome": "failed",
        })
        outcome = json.loads(self.outcome.read_text(encoding="utf-8"))
        self.assertEqual((outcome["phase"], outcome["outcome"]), ("analyze", "error"))
        self.assertIn("non-zero exit status 7", outcome["message"])
        self.assertEqual(json.loads(stdout), outcome)

    def test_every_launcher_failure_becomes_an_error_outcome(self):
        cases = {
            "missing copilot": dict(which=None),
            "timeout": dict(side_effect=subprocess.TimeoutExpired("copilot", 600)),
            "unparsable output": dict(return_value=subprocess.CompletedProcess([], 0, b"not jsonl", b"")),
            "wrong phase": dict(return_value=subprocess.CompletedProcess(
                [], 0, stream('{"phase":"plan","outcome":"complete"}').encode(), b"")),
            "unknown outcome": dict(return_value=subprocess.CompletedProcess(
                [], 0, stream('{"phase":"analyze","outcome":"later"}').encode(), b"")),
        }
        for name, case in cases.items():
            with self.subTest(name), mock.patch.dict(os.environ, {"GRADUATE_REQUEST": self.request()}), \
                    mock.patch("shutil.which", return_value=case.get("which", "copilot")), \
                    mock.patch("subprocess.run", side_effect=case.get("side_effect"),
                               return_value=case.get("return_value")), \
                    mock.patch.dict(launcher["main"].__globals__, {"evaluate_failed_phase": lambda: None}), \
                    mock.patch("sys.stdout", new_callable=io.StringIO), mock.patch("sys.stderr"):
                self.outcome.unlink(missing_ok=True)
                self.assertEqual(launcher["main"](), 0)
                outcome = json.loads(self.outcome.read_text(encoding="utf-8"))
                self.assertEqual((outcome["phase"], outcome["outcome"]), ("analyze", "error"))

    def test_request_prompt_reaches_copilot_and_outcome_is_written(self):
        terminal = '{"phase":"analyze","outcome":"complete"}'
        response = stream("Verified Analyze record is available.", terminal).encode()
        code, run, stdout = self.launch(
            {"GRADUATE_REQUEST": self.request(prompt="Analyze the selected feature."),
             "FACTORY_GRADUATE_PHASE": "tasks"},
            return_value=subprocess.CompletedProcess([], 0, response, b""))
        self.assertEqual(code, 0)
        self.assertTrue(run.call_args.args[0][2].startswith("/speckit-analyze Analyze the selected feature. "))
        self.assertEqual(run.call_args.kwargs["env"]["FACTORY_GRADUATE_PHASE"], "analyze")
        self.assertEqual(stdout, terminal + "\n")
        self.assertEqual(self.outcome.read_text(encoding="utf-8"), terminal)

    def test_opt_out_disables_automatic_tool_approval(self):
        response = stream('{"phase":"plan","outcome":"complete"}').encode()
        for value, approved in (("0", False), ("1", True)):
            with self.subTest(value=value):
                _, run, _ = self.launch(
                    {"GRADUATE_REQUEST": self.request("plan"), "SPECKIT_COPILOT_ALLOW_ALL_TOOLS": value},
                    return_value=subprocess.CompletedProcess([], 0, response, b""))
                self.assertEqual("--yolo" in run.call_args.args[0], approved)

    def test_missing_or_malformed_request_fails_the_step_without_an_outcome(self):
        for name, request in (("missing", str(self.folder / "absent.json")),
                              ("bad phase", self.request("implement")),
                              ("no prompt", self.request(prompt=" ")),
                              ("no outcome", self.request(outcome=""))):
            with self.subTest(name):
                code, run, stdout = self.launch({"GRADUATE_REQUEST": request})
                self.assertEqual(code, 2)
                run.assert_not_called()
                self.assertEqual(stdout, "")
                self.assertFalse(self.outcome.exists())
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GRADUATE_REQUEST", None)
            with mock.patch("sys.stderr"):
                self.assertEqual(launcher["main"](), 2)

    def test_unwritable_outcome_fails_the_step(self):
        response = stream('{"phase":"plan","outcome":"complete"}').encode()
        code, _, stdout = self.launch(
            {"GRADUATE_REQUEST": self.request("plan", outcome=str(self.folder / "missing" / "o.json"))},
            return_value=subprocess.CompletedProcess([], 0, response, b""))
        self.assertEqual((code, stdout), (2, ""))

    def test_progress_and_hook_messages_are_not_phase_output(self):
        for phase, progress, outcome in (
            ("clarify", "● skill(speckit-clarify)", '{"phase":"clarify","outcome":"decision","questions":[{"id":"q"}]}'),
            ("plan", "## Extension Hooks\n**Automatic Pre-Hook**: factory",
             '{"phase":"plan","outcome":"complete"}'),
        ):
            with self.subTest(phase=phase):
                diagnostics = io.StringIO()
                self.assertEqual(phase_outcome(stream(progress, outcome), phase, diagnostics),
                                 json.loads(outcome))
                self.assertIn(progress, diagnostics.getvalue())

    def test_missing_ambiguous_or_malformed_outcome_fails_closed(self):
        valid = '{"phase":"plan","outcome":"complete"}'
        for bad in (
            stream(), stream(valid, valid), stream(valid, "done"), stream("progress\n" + valid),
            stream(valid + valid), stream('{"phase":"plan","phase":"plan","outcome":"complete"}'),
            stream('{"phase":"tasks","outcome":"complete"}'), stream(valid)[:-3],
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                phase_outcome(bad, "plan", io.StringIO())

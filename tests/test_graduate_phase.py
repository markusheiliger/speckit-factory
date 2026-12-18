import io
import json
import os
from pathlib import Path
import runpy
import subprocess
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
    def test_child_failure_evaluates_without_a_receipt_and_keeps_native_exit(self):
        native_error = subprocess.CompletedProcess(["copilot"], 7, b"", b"")
        status_result = subprocess.CompletedProcess([], 0, '{"status":"ok"}\n', "")
        with mock.patch.dict(os.environ, {
            "GRADUATE_PHASE": "analyze", "GRADUATE_ARGS": "Analyze the feature.",
            "GRADUATE_FEATURE": "specs/example",
        }), mock.patch("shutil.which", return_value="copilot"), mock.patch(
            "subprocess.run", side_effect=[native_error, status_result],
        ) as run, mock.patch("sys.stdout", new_callable=io.StringIO) as stdout, mock.patch("sys.stderr"):
            self.assertEqual(launcher["main"](), 7)
        invocation = run.call_args_list[1]
        self.assertEqual(invocation.args[0][-1], "complete")
        self.assertEqual(json.loads(invocation.kwargs["input"]), {
            "feature_dir": str(Path("specs", "example").absolute()), "outcome": "failed",
        })
        self.assertEqual(stdout.getvalue(), "")

    def test_analyze_launch_overrides_inherited_phase_context_in_child_only(self):
        terminal = '{"phase":"analyze","outcome":"complete"}'
        response = stream("Verified Analyze record is available.", terminal).encode()
        with mock.patch.dict(os.environ, {
            "GRADUATE_PHASE": "analyze", "GRADUATE_ARGS": "Analyze the selected feature.",
            "FACTORY_GRADUATE_PHASE": "tasks",
        }), mock.patch("shutil.which", return_value="copilot"), mock.patch(
            "subprocess.run", return_value=subprocess.CompletedProcess([], 0, response, b"")
        ) as run, mock.patch("sys.stdout", new_callable=io.StringIO) as stdout, mock.patch("sys.stderr"):
            self.assertEqual(launcher["main"](), 0)
            self.assertEqual(run.call_args.kwargs["env"]["FACTORY_GRADUATE_PHASE"], "analyze")
            self.assertEqual(os.environ["FACTORY_GRADUATE_PHASE"], "tasks")
            self.assertEqual(stdout.getvalue(), terminal + "\n")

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

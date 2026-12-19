"""Tests for Factory's sync helper (src/factory/workflows/sync.py) and its Spec Kit workflow.

The real Spec Kit CLI runs the shipped sync.yml in a temporary project; tests/fake_copilot.py stands
in for Copilot. Failure modes of a run use a stand-in `specify` that writes crafted run state.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

import fake_copilot
import graduate_harness

ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "src" / "factory"
SYNC = FACTORY / "workflows" / "sync.py"
SYNC_YML = FACTORY / "workflows" / "sync.yml"
SCRUBBED = ("SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS", "SPECKIT_INTEGRATION_COPILOT_EXECUTABLE",
            "FAKE_COPILOT_SCRIPT", "FAKE_COPILOT_LOG", "FAKE_SPECIFY")


def _force_remove(function, path, _info):
    os.chmod(path, stat.S_IWRITE)
    function(path)


def remove_tree(path: Path) -> None:
    shutil.rmtree(path, onerror=_force_remove)


def load_sync():
    spec = importlib.util.spec_from_file_location("factory_sync", SYNC)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(command, cwd, env=None):
    return subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", stdin=subprocess.DEVNULL, check=False)


def git(cwd, *args):
    result = run(["git", "-c", "user.name=factory", "-c", "user.email=factory@example.invalid",
                  "-c", "core.autocrlf=false", *args], cwd)
    if result.returncode:
        raise AssertionError(result.stderr)
    return result.stdout


def write_spec(project: Path, identity: str, status: str = "Draft") -> None:
    folder = project.joinpath(*identity.split("/"))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "spec.md").write_bytes(f"# {identity}\n\n**Status**: {status}\n\n- FR-001: R.\n".encode())


def base_env(extra: Path) -> dict:
    env = {key: value for key, value in os.environ.items() if key not in SCRUBBED}
    env["PATH"] = str(extra) + os.pathsep + env.get("PATH", "")
    env["PYTHONUTF8"] = "1"
    return env


class ReportLineTests(unittest.TestCase):
    def setUp(self):
        self.sync = load_sync()

    def test_last_matching_line_decides(self):
        report = "Checking specs/002-b: unchanged so far\n| `specs/002-b` | **inconclusive** | gap |\n"
        self.assertEqual(self.sync.report_line(report, ["specs/002-b"])[0], "inconclusive")

    def test_whole_token_only(self):
        report = "specs/002-bc unchanged\n"
        self.assertIsNone(self.sync.report_line(report, ["specs/002-b"]))

    def test_line_without_result_word_is_ignored(self):
        report = "specs/002-b unchanged\nLater: specs/002-b was read again\n"
        self.assertEqual(self.sync.report_line(report, ["specs/002-b"])[0], "unchanged")

    def test_first_result_word_in_the_line_decides(self):
        report = "(specs/002-b): Inconclusive, not corrected\n"
        self.assertEqual(self.sync.report_line(report, ["specs/002-b"])[0], "inconclusive")


class SyncDeclarationTests(unittest.TestCase):
    def test_one_captured_status_command_step(self):
        workflow = yaml.safe_load(SYNC_YML.read_text(encoding="utf-8"))
        steps = workflow["steps"]
        self.assertEqual(len(steps), 1)
        step = steps[0]
        self.assertEqual(step.get("type", "command"), "command")
        self.assertEqual(step["command"], "speckit.factory.status")
        self.assertEqual(step["input"]["args"], "{{ inputs.spec_ids }}")
        self.assertIs(step["capture"], True)
        self.assertTrue(workflow["inputs"]["spec_ids"]["required"])
        self.assertEqual(workflow["workflow"]["integration"], "copilot")


class SyncFailureTests(unittest.TestCase):
    """sync.py against a stand-in `specify` that writes crafted run state."""

    FAKE_SPECIFY = (
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "script = json.loads(os.environ['FAKE_SPECIFY'])\n"
        "if 'state' in script:\n"
        "    run = Path('.specify/workflows/runs/run1')\n"
        "    run.mkdir(parents=True, exist_ok=True)\n"
        "    (run / 'state.json').write_text(json.dumps(script['state']), encoding='utf-8')\n"
        "sys.stdout.write(json.dumps(script['outcome']))\n"
    )

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="sync-fail-"))
        self.addCleanup(remove_tree, self.base)
        self.project = self.base / "project"
        (self.project / ".specify").mkdir(parents=True)
        write_spec(self.project, "specs/001-a")
        git(self.project, "init", "-q")
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "init")
        script = self.base / "fake_specify.py"
        script.write_text(self.FAKE_SPECIFY, encoding="utf-8")
        fake_copilot.write_launcher(self.base / "bin", "specify", script)
        self.ids = self.base / "ids.json"
        self.ids.write_text(json.dumps({"spec_ids": ["specs/001-a"]}), encoding="utf-8")

    def run_sync(self, script):
        env = base_env(self.base / "bin")
        env["FAKE_SPECIFY"] = json.dumps(script)
        out = self.base / "out"
        result = run([sys.executable, str(SYNC), "--ids-file", str(self.ids), "--out", str(out)],
                     self.project, env)
        return result, out

    def output_state(self, **output):
        fields = {"exit_code": 0, "stdout": "specs/001-a unchanged\n", "stdout_truncated": False,
                  "timed_out": False}
        fields.update(output)
        return {"outcome": {"run_id": "run1", "status": "completed"},
                "state": {"step_results": {"status": {"output": fields}}}}

    def assert_failed(self, script, message):
        result, out = self.run_sync(script)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(message, result.stderr)
        self.assertIn("Batch 1", (out / "summary.md").read_text(encoding="utf-8"))
        self.assertFalse((out / "results.json").exists())
        self.assertFalse((out / "corrections.patch").exists())

    def test_run_that_did_not_complete(self):
        self.assert_failed({"outcome": {"run_id": "run1", "status": "failed", "error": "boom"}}, "boom")

    def test_nonzero_exit_code(self):
        self.assert_failed(self.output_state(exit_code=1), "is incomplete: exit_code")

    def test_timed_out_step(self):
        self.assert_failed(self.output_state(timed_out=True), "is incomplete: timed_out")

    def test_truncated_output(self):
        self.assert_failed(self.output_state(stdout_truncated=True), "is incomplete: stdout_truncated")

    def test_missing_stdout(self):
        state = self.output_state()
        del state["state"]["step_results"]["status"]["output"]["stdout"]
        self.assert_failed(state, "Cannot read the Status output of run run1: stdout")

    def test_baseline_unchanged_result(self):
        result, out = self.run_sync(self.output_state())
        self.assertEqual(result.returncode, 0, result.stderr)
        results = json.loads((out / "results.json").read_text(encoding="utf-8"))
        self.assertEqual([r["outcome"] for r in results["results"]], ["unchanged"])
        self.assertEqual((out / "corrections.patch").read_bytes(), b"")

    def test_usage_error_outside_a_project(self):
        out = self.base / "out"
        result = run([sys.executable, str(SYNC), "--ids-file", str(self.ids), "--out", str(out)], self.base)
        self.assertEqual(result.returncode, 2)
        self.assertIn("project root", result.stderr)


class SyncProjectTests(unittest.TestCase):
    """sync.py with the real Spec Kit CLI and the fake Copilot."""

    @classmethod
    def setUpClass(cls):
        cls.specify = shutil.which("specify")
        if cls.specify is None:
            raise unittest.SkipTest("Spec Kit CLI 'specify' is not on PATH; sync project tests did not run")
        version = graduate_harness.speckit_version(cls.specify)
        if version is None or version < graduate_harness.SPECKIT_MINIMUM:
            raise unittest.SkipTest(f"Spec Kit {graduate_harness.SPECKIT_MINIMUM} or later is required")
        cls.base = Path(tempfile.mkdtemp(prefix="sync-project-"))
        cls.template = cls.base / "template"
        cls.template.mkdir()
        init = run([cls.specify, "init", "--here", "--force", "--non-interactive", "--ignore-agent-tools",
                    "--integration", "copilot", "--integration-options=--skills",
                    "--script", "ps" if os.name == "nt" else "sh"], cls.template)
        if init.returncode:
            remove_tree(cls.base)
            raise AssertionError(init.stdout + init.stderr)
        added = run([cls.specify, "extension", "add", "--dev", str(FACTORY)], cls.template)
        if added.returncode:
            remove_tree(cls.base)
            raise AssertionError(added.stdout + added.stderr)
        (cls.template / "README.md").write_text("readme\n", encoding="utf-8")
        git(cls.template, "init", "-q")

    @classmethod
    def tearDownClass(cls):
        remove_tree(cls.base)

    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="case-", dir=self.base))
        self.project = self.work / "project"
        shutil.copytree(self.template, self.project, symlinks=True)
        self.launcher = fake_copilot.write_launcher(self.work / "bin")
        self.log = self.work / "copilot.log"

    def commit(self):
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "specs")

    def run_sync(self, ids: dict, script: list | None = None):
        ids_file = self.work / "ids.json"
        ids_file.write_text(json.dumps(ids), encoding="utf-8")
        env = base_env(self.launcher.parent)
        env["SPECKIT_INTEGRATION_COPILOT_EXECUTABLE"] = str(self.launcher)
        env["FAKE_COPILOT_LOG"] = str(self.log)
        if script is not None:
            path = self.work / "script.json"
            path.write_text(json.dumps(script), encoding="utf-8")
            env["FAKE_COPILOT_SCRIPT"] = str(path)
        out = self.work / "out"
        sync = self.project / ".specify" / "extensions" / "factory" / "workflows" / "sync.py"
        result = run([sys.executable, str(sync), "--ids-file", str(ids_file), "--out", str(out)],
                     self.project, env)
        return result, out

    def calls(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def test_outcomes_dependents_and_spec_only_patch(self):
        for name in ("specs/001-a", "specs/002-b", "specs/003-c", "specs/004-d", "specs/005-e"):
            write_spec(self.project, name)
        self.commit()
        report = (
            "Checking specs/002-b: corrected earlier?\n"
            "| Spec | Result |\n"
            "| specs/001-a | corrected Draft → Completed |\n"
            "| `specs/002-b` | **unchanged** |\n"
            "| specs/004-d | inconclusive: tasks.md is missing |\n"
        )
        script = [{"status": {"specs/001-a": "Completed", "specs/005-e": "Ready"},
                   "write": {"README.md": "changed\n"}, "stdout": report}]
        ids = {"spec_ids": ["specs/001-a", "specs/002-b", "specs/003-c", "specs/004-d"],
               "unsafe_ids": ["specs/has space"],
               "versions": {"speckit": "1.4.8", "speckit_from": ".specify/integration.json",
                            "factory": "0.0.0", "factory_from": "committed"},
               "sources": {"speckit": "git+https://example/spec-kit@v1.4.8", "factory": "not needed"}}
        result, out = self.run_sync(ids, script)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads((out / "results.json").read_text(encoding="utf-8"))
        by_id = {r["id"]: r for r in data["results"]}
        self.assertEqual(by_id["specs/001-a"], {"id": "specs/001-a", "outcome": "corrected", "role": "requested",
                                                "previous": "Draft", "resulting": "Completed", "detail": ""})
        self.assertEqual(by_id["specs/002-b"]["outcome"], "unchanged")
        self.assertEqual(by_id["specs/003-c"]["outcome"], "inconclusive")
        self.assertEqual(by_id["specs/003-c"]["detail"], "The Status report has no result for this spec")
        self.assertEqual(by_id["specs/004-d"]["outcome"], "inconclusive")
        self.assertIn("tasks.md is missing", by_id["specs/004-d"]["detail"])
        self.assertEqual(by_id["specs/has space"]["outcome"], "inconclusive")
        self.assertEqual(by_id["specs/005-e"]["role"], "dependent")
        self.assertEqual((by_id["specs/005-e"]["previous"], by_id["specs/005-e"]["resulting"]), ("Draft", "Ready"))
        self.assertEqual(data["corrections"], ["specs/001-a/spec.md", "specs/005-e/spec.md"])
        self.assertEqual(data["versions"], ids["versions"])
        self.assertEqual(data["sources"], ids["sources"])
        patch = (out / "corrections.patch").read_text(encoding="utf-8")
        self.assertIn("specs/001-a/spec.md", patch)
        self.assertNotIn("README.md", patch)
        self.assertNotIn("has space", (self.log.read_text(encoding="utf-8")))
        summary = (out / "summary.md").read_text(encoding="utf-8")
        self.assertIn("Dependent corrections", summary)
        self.assertIn("Draft → Completed", summary)
        [call] = self.calls()
        self.assertEqual(call[call.index("-p") + 1],
                         "/speckit-factory-status specs/001-a specs/002-b specs/003-c specs/004-d")
        self.assertIn("--silent", call)
        self.assertIn("--no-ask-user", call)

    def test_fifty_one_ids_run_in_two_batches(self):
        names = [f"specs/{index:03d}-s" for index in range(1, 52)]
        for name in names:
            write_spec(self.project, name)
        self.commit()
        result, out = self.run_sync({"spec_ids": names})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(calls[0][calls[0].index("-p") + 1].split()), 51)
        self.assertEqual(len(calls[1][calls[1].index("-p") + 1].split()), 2)
        data = json.loads((out / "results.json").read_text(encoding="utf-8"))
        self.assertEqual([r["outcome"] for r in data["results"]], ["unchanged"] * 51)
        self.assertEqual(data["corrections"], [])


if __name__ == "__main__":
    unittest.main()

import hashlib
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

from graduate_harness import require_speckit


ROOT = Path(__file__).resolve().parents[1]
STATUS_SCRIPT = ROOT / "src" / "factory" / "scripts" / "status.py"

_spec = importlib.util.spec_from_file_location("factory_consumer_status", STATUS_SCRIPT)
status = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(status)


class InstalledStatusConsumerTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name).resolve()
        self.feature = self.root / "specs" / "001-ready"
        self.feature.mkdir(parents=True)
        (self.root / ".specify").mkdir()
        (self.feature / "spec.md").write_bytes(
            b"# Consumer\n\n**Status**: Ready\n\nRequirement.\n"
        )
        (self.feature / "tasks.md").write_bytes(b"# Tasks\n- [ ] Work\n")

    def record(self, operation, output, feature=None, *, through_completion=False):
        feature = feature or self.feature
        attempt = status.begin_attempt({"operation": operation})
        inputs = status.measure_inputs(
            self.root, {**attempt, "feature_dir": str(feature)}
        )
        measured = status.measure_output({
            **attempt, "feature_dir": str(feature),
            "feature_key": inputs["feature_key"], "content": output,
        })
        destination = Path(measured["output_path"])
        destination.write_bytes(output.encode("utf-8"))
        receipt = {
            **attempt,
            "feature_key": inputs["feature_key"],
            "consumed_inputs": inputs["consumed_inputs"],
            "expected_output_sha256": measured["expected_output_sha256"],
            "save_confirmation": {
                "attempt_id": attempt["attempt_id"],
                "output_path": str(destination),
                "output_sha256": measured["expected_output_sha256"],
            },
        }
        if through_completion:
            return self.run_helper(self.root, "complete", {
                "attempt_id": attempt["attempt_id"], "operation": operation,
                "feature_dir": str(feature), "outcome": "completed", "receipt": receipt,
            })
        published = status.publish_baseline(self.root, feature, operation, attempt["attempt_id"], receipt)
        self.assertEqual(published["status"], "recorded")

    def install_status_helper(self, project):
        installation = project / ".specify" / "extensions" / "factory" / "scripts"
        installation.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(STATUS_SCRIPT, installation / "status.py")
        return installation / "status.py"

    def run_selected(self, project, script, feature):
        return subprocess.run(
            [sys.executable, str(script), "evaluate"],
            cwd=project, input=json.dumps({"feature_dir": str(feature)}),
            capture_output=True, text=True, check=False,
        )

    def test_installed_runner_keeps_evidence_fresh_after_relocation_and_crlf_checkout(self):
        self.record("plan", "# Plan\n")
        self.record("tasks", "# Tasks\n- [ ] Work\n")
        installed_script = self.install_status_helper(self.root)
        self.assertEqual(self.complete_analysis(self.root, self.feature)["evidence"]["status"], "recorded")
        original = self.run_selected(self.root, installed_script, self.feature)
        self.assertEqual(original.returncode, 0, original.stderr)

        relocated = self.root.parent / f"{self.root.name}-checkout"
        self.addCleanup(lambda: shutil.rmtree(relocated, ignore_errors=True))
        shutil.copytree(self.root, relocated)
        feature = relocated / "specs" / "001-ready"
        for path in (feature / "spec.md", feature / "plan.md", feature / "tasks.md"):
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))

        relocated_script = relocated / ".specify" / "extensions" / "factory" / "scripts" / "status.py"
        completed = self.run_selected(relocated, relocated_script, feature)

        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result, json.loads(original.stdout))
        self.assertEqual(result["status"], "ok")
        item, = result["specs"]
        self.assertEqual((item["feature"], item["outcome"], item["status"]),
                         ("specs/001-ready", "unchanged", "Ready"))

    def run_helper(self, project, mode, payload):
        script = project / ".specify" / "extensions" / "factory" / "scripts" / "status.py"
        result = subprocess.run([sys.executable, str(script), mode], cwd=project, check=False,
                                input=json.dumps(payload), text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def complete_analysis(self, project, feature):
        started = self.run_helper(project, "begin", {"operation": "analyze"})
        payload = {"operation": "analyze", "feature_dir": str(feature), "attempt_id": started["attempt_id"]}
        measured = self.run_helper(project, "read", payload)
        return self.run_helper(project, "complete", {
            **payload, "outcome": "completed", "receipt": {**measured, "critical": 0, "high": 0},
        })

    def test_installed_native_completions_and_graduate_finalization_match_public_status(self):
        helper = self.install_status_helper(self.root)
        spec = self.feature / "spec.md"
        quickstart = self.feature / "quickstart.md"
        initial = spec.read_bytes()
        payload = {"feature_dir": str(self.feature), "outcome": "completed"}
        cases = (
            ("after_specify", None), ("after_clarify", None), ("after_plan", "plan"),
            ("after_tasks", "tasks"), ("after_analyze", "analyze"), ("after_implement", None),
            ("after_converge", None), ("graduate-finalization", None),
        )
        for context, operation in cases:
            with self.subTest(context=context):
                quickstart.unlink(missing_ok=True)
                spec.write_bytes(initial)
                self.record("plan", "# Plan\n")
                self.record("tasks", "- [ ] Work\n")
                self.complete_analysis(self.root, self.feature)
                # All contexts have a definite readiness failure even when they publish fresh evidence.
                quickstart.write_bytes(b"[NEEDS CLARIFICATION: open]\n")
                records = status._record_path(self.root, self.feature, "analyze").parent

                def evidence():
                    return {path.name: path.read_bytes() for path in records.iterdir()}

                before = evidence()
                if operation == "analyze":
                    completed = self.complete_analysis(self.root, self.feature)
                elif operation in {"plan", "tasks"}:
                    completed = self.record(operation, "- [ ] Updated\n", through_completion=True)
                else:
                    completed = self.run_helper(self.root, "complete", payload)
                after = evidence()
                if operation:
                    self.assertEqual(completed["evidence"]["status"], "recorded")
                else:
                    self.assertNotIn("evidence", completed)
                    self.assertEqual(after, before)

                spec.write_bytes(initial)
                direct = json.loads(self.run_selected(self.root, helper, self.feature).stdout)
                self.assertEqual(completed["specs"], direct["specs"])
                self.assertEqual((direct["specs"][0]["outcome"], direct["specs"][0]["status"]),
                                 ("corrected", "Draft"))
                self.assertEqual(evidence(), after)

    def test_completion_and_direct_status_agree_on_failed_run_without_evidence_writes(self):
        self.record("plan", "# Plan\n")
        self.record("tasks", "# Tasks\n- [ ] Work\n")
        installed_script = self.install_status_helper(self.root)
        self.complete_analysis(self.root, self.feature)
        record = status._record_path(self.root, self.feature, "analyze")
        original = record.read_bytes()
        (self.feature / "tasks.md").write_bytes(b"- [ ] Changed\n")
        feature_payload = {"feature_dir": str(self.feature)}
        failed = self.run_helper(self.root, "complete", {**feature_payload, "outcome": "failed"})
        self.assertNotIn("evidence", failed)
        self.assertEqual(failed["specs"][0]["status"], "Draft")
        direct = json.loads(self.run_selected(self.root, installed_script, self.feature).stdout)
        self.assertEqual(direct["specs"][0]["status"], "Draft")
        self.assertEqual(failed["specs"][0]["reasons"], direct["specs"][0]["reasons"])
        self.assertEqual(record.read_bytes(), original)

    def test_installed_evaluator_promotes_then_rechecks_and_corrects_dependents(self):
        helper = self.install_status_helper(self.root)
        path = self.feature / "spec.md"
        path.write_bytes(b"# Consumer\n\n**Status**: Draft\n\n## Requirements\n")
        self.record("plan", "# Plan\n")
        self.record("tasks", "- [ ] Work\n")
        self.complete_analysis(self.root, self.feature)
        dependent = self.root / "specs" / "002-dependent"
        dependent.mkdir()
        (dependent / "spec.md").write_bytes(
            b"# Dependent\n\n**Status**: Ready\n**Depends on**:\n- [Base](../001-ready/spec.md)\n"
        )
        (dependent / "plan.md").write_bytes(b"# Plan\n")
        (dependent / "tasks.md").write_bytes(b"- [ ] Work\n")
        base = self.feature
        self.record("plan", "# Plan\n", dependent)
        self.record("tasks", "- [ ] Work\n", dependent)
        self.complete_analysis(self.root, dependent)
        promoted = self.run_selected(self.root, helper, base)
        self.assertEqual(json.loads(promoted.stdout)["specs"][0]["status"], "Ready")
        before = (path.read_bytes(), path.stat().st_mtime_ns)
        repeated = self.run_selected(self.root, helper, base)
        self.assertEqual(json.loads(repeated.stdout)["specs"][0]["outcome"], "unchanged")
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
        (base / "tasks.md").write_bytes(b"- [ ] Changed\n")
        demoted = self.run_selected(self.root, helper, base)
        self.assertEqual([(item["role"], item["status"]) for item in json.loads(demoted.stdout)["specs"]],
                         [("target", "Draft"), ("dependent", "Draft")])

    def test_installed_completion_after_converge_does_not_publish_evidence(self):
        helper = self.install_status_helper(self.root)
        (self.feature / "spec.md").write_bytes(b"# Consumer\n\n**Status**: Completed\n")
        (self.feature / "tasks.md").write_bytes(b"- [x] Done\n- [ ] Appended\n")
        completed = self.run_helper(self.root, "complete", {
            "feature_dir": str(self.feature), "outcome": "completed",
        })
        self.assertNotIn("evidence", completed)
        self.assertFalse((self.root / ".specify" / "factory").exists())
        direct = self.run_selected(self.root, helper, self.feature)
        after = json.loads(direct.stdout)["specs"][0]
        self.assertEqual((after["outcome"], after["status"]), ("unchanged", "Ready"))
        self.assertEqual(after["reasons"], completed["specs"][0]["reasons"])

    def test_installed_graduate_captures_success_and_evaluates_managed_failure(self):
        executable = require_speckit(self)
        package = ROOT / "src" / "factory"
        for args in (
            ["init", "--here", "--integration", "copilot", "--integration-options=--skills",
             "--script", "ps" if os.name == "nt" else "sh", "--force", "--non-interactive",
             "--ignore-agent-tools"],
            ["extension", "add", "--dev", str(package)],
        ):
            result = subprocess.run([executable, *args], cwd=self.root, input="", text=True,
                                    capture_output=True, check=False, encoding="utf-8", timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.record("plan", "# Plan\n")
        self.record("tasks", "# Tasks\n- [ ] Work\n")
        launcher = self.root / ".github" / "skills" / "speckit-factory-graduate" / "workflows" / "phase.py"
        self.assertTrue(launcher.is_file())
        payload = {"operation": "analyze", "feature_dir": str(self.feature)}
        started = self.run_helper(self.root, "begin", payload)
        payload["attempt_id"] = started["attempt_id"]
        receipt = self.run_helper(self.root, "read", payload)
        completion = {**payload, "outcome": "completed", "receipt": {**receipt, "critical": 0, "high": 0}}
        terminal = {"phase": "analyze", "outcome": "complete", "critical": 0, "high": 0, "route": "none"}
        harness = """
import json, os, runpy, subprocess, sys
from pathlib import Path
from unittest.mock import patch
run = subprocess.run
def native(args, **kwargs):
    if args[0] == 'stub-copilot':
        if os.environ['NATIVE_FAIL'] == '1':
            return run([sys.executable, '-c', 'import sys; sys.exit(7)'], **kwargs)
        helper = Path('.specify', 'extensions', 'factory', 'scripts', 'status.py')
        publication = run([sys.executable, str(helper), 'complete'], input=os.environ['NATIVE_RECEIPT'],
                          capture_output=True, check=True, text=True)
        assert json.loads(publication.stdout)['evidence']['status'] == 'recorded'
        events = [
            {'type': 'assistant.message', 'data': {'content': publication.stdout}},
            {'type': 'assistant.message', 'data': {'content': os.environ['NATIVE_RESULT']}},
            {'type': 'result', 'exitCode': 0},
        ]
        return subprocess.CompletedProcess(args, 0, '\\n'.join(map(json.dumps, events)).encode(), b'')
    return run(args, **kwargs)
with patch('shutil.which', return_value='stub-copilot'), patch('subprocess.run', side_effect=native):
    sys.exit(runpy.run_path(sys.argv[1])['main']())
"""
        def launch(failed):
            outcome_file = self.root / "outcome.json"
            outcome_file.unlink(missing_ok=True)
            request = self.root / "request.json"
            request.write_text(json.dumps({"phase": "analyze", "round": 0, "continuation": False,
                                           "prompt": "Analyze the feature.", "outcome": str(outcome_file)}),
                               encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-c", harness, str(launcher)], cwd=self.root,
                env={**os.environ, "GRADUATE_REQUEST": str(request),
                     "GRADUATE_FEATURE": "specs/001-ready", "NATIVE_FAIL": str(int(failed)),
                     "NATIVE_RECEIPT": json.dumps(completion), "NATIVE_RESULT": json.dumps(terminal)},
                text=True, encoding="utf-8", capture_output=True, check=False, timeout=30,
            )
            written = json.loads(outcome_file.read_text(encoding="utf-8")) if outcome_file.exists() else None
            return result, written

        successful, written = launch(False)
        self.assertEqual(successful.returncode, 0, successful.stderr)
        self.assertEqual(json.loads(successful.stdout), terminal)
        self.assertEqual(written, terminal)
        self.assertEqual(successful.stdout.count("\n"), 1)
        self.assertIn("Verified Analyze record", successful.stderr)
        record = status._record_path(self.root, self.feature, "analyze")
        original = record.read_bytes()
        (self.feature / "tasks.md").write_bytes(b"- [ ] Changed before native failure\n")

        result, written = launch(True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((written["phase"], written["outcome"]), ("analyze", "error"))
        self.assertIn("returned non-zero exit status 7", written["message"])
        self.assertEqual(json.loads(result.stdout), written)
        self.assertIn("returned non-zero exit status 7", result.stderr)
        self.assertIn(b"**Status**: Draft", (self.feature / "spec.md").read_bytes())
        self.assertEqual(record.read_bytes(), original)

    def test_installed_adapter_distinguishes_draft_from_unverified_status(self):
        script = self.install_status_helper(self.root)
        spec_path = self.feature / "spec.md"
        spec_path.write_bytes(b"# Consumer\n\n**Status**: Draft\n\nRequirement.\n")

        empty = self.run_selected(self.root, script, self.feature)

        self.assertEqual(empty.returncode, 0, empty.stderr)
        self.assertEqual(json.loads(empty.stdout)["specs"][0]["outcome"], "unchanged")

        spec_path.write_bytes(b"# Consumer\n\n**Status**: In Review\n\nRequirement.\n")
        unverified = self.run_selected(self.root, script, self.feature)

        self.assertEqual(unverified.returncode, 0)
        item, = json.loads(unverified.stdout)["specs"]
        self.assertEqual(item["outcome"], "inconclusive")
        self.assertEqual(item["reasons"], [{"rule": "P1", "code": "status_unverified"}])


class TargetedStatusAdapterTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.base = Path(project.name).resolve()
        self.root = self.base / "consumer"
        (self.root / ".specify").mkdir(parents=True)
        self.script = self.root / ".specify" / "extensions" / "factory" / "scripts" / "status.py"
        self.script.parent.mkdir(parents=True)
        shutil.copyfile(STATUS_SCRIPT, self.script)

    def add_spec(self, name, state="Ready", tasks="- [ ] Work\n", depends=None, root=None):
        feature = (root or self.root) / "specs" / name
        feature.mkdir(parents=True)
        header = f"**Depends on**: {depends}\n" if depends else ""
        (feature / "spec.md").write_bytes(
            f"# {name}\n\n**Status**: {state}\n{header}\nRequirement.\n".encode("utf-8")
        )
        if tasks is not None:
            (feature / "tasks.md").write_bytes(tasks.encode("utf-8"))
        return feature

    def record_fresh(self, feature):
        for operation, output in (("plan", "# Plan\n"), ("tasks", None)):
            output = output or (feature / "tasks.md").read_text(encoding="utf-8")
            attempt = status.begin_attempt({"operation": operation})
            inputs = status.measure_inputs(self.root, {**attempt, "feature_dir": str(feature)})
            measured = status.measure_output({
                **attempt, "feature_dir": str(feature),
                "feature_key": inputs["feature_key"], "content": output,
            })
            destination = Path(measured["output_path"])
            destination.write_bytes(output.encode("utf-8"))
            receipt = {
                **attempt, "feature_key": inputs["feature_key"],
                "consumed_inputs": inputs["consumed_inputs"],
                "expected_output_sha256": measured["expected_output_sha256"],
                "save_confirmation": {
                    "attempt_id": attempt["attempt_id"], "output_path": str(destination),
                    "output_sha256": measured["expected_output_sha256"],
                },
            }
            result = status.publish_baseline(
                self.root, feature, operation, attempt["attempt_id"], receipt
            )
            self.assertEqual(result["status"], "recorded", result)
        attempt = status.begin_attempt({"operation": "analyze"})
        receipt = status.measure_inputs(self.root, {**attempt, "feature_dir": str(feature)})
        result = status.publish_analysis(
            self.root, feature, attempt["attempt_id"], {**receipt, "critical": 0, "high": 0},
        )
        self.assertEqual(result["status"], "recorded", result)

    def configure_roots(self, *roots):
        factory = self.root / ".specify" / "factory"
        factory.mkdir(exist_ok=True)
        (factory / "spec-locations.json").write_text(
            json.dumps({"additional_roots": list(roots)}), encoding="utf-8"
        )

    def run_targets(self, *ids, project=None, env=None):
        project = project or self.root
        script = project / ".specify" / "extensions" / "factory" / "scripts" / "status.py"
        return subprocess.run(
            [sys.executable, str(script), "evaluate"],
            input=json.dumps({"spec_ids": ids}).encode("utf-8"),
            cwd=project, capture_output=True, check=False, env=env,
        )

    def snapshot(self, project=None):
        project = project or self.root
        return {
            path.relative_to(project).as_posix(): path.read_bytes()
            for path in sorted(project.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
        }

    def parse(self, completed):
        stdout = completed.stdout.decode("utf-8")
        self.assertTrue(stdout.endswith("\n"))
        self.assertEqual(stdout.count("\n"), 1)
        result = json.loads(stdout)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return result

    def outcomes(self, result):
        return {item["feature"]: item["outcome"] for item in result["specs"]}

    def test_invalid_configuration_fails_without_writes(self):
        self.add_spec("001-unverified", tasks=None)
        for value in ('{"additional_roots":["../outside"]}', "{", '{"additional_roots":"x"}'):
            with self.subTest(value=value):
                factory = self.root / ".specify" / "factory"
                factory.mkdir(exist_ok=True)
                (factory / "spec-locations.json").write_text(value, encoding="utf-8")
                before = self.snapshot()

                completed = self.run_targets("specs/001-unverified", "specs/002-missing")

                items = self.parse(completed)["specs"]
                self.assertEqual([item["outcome"] for item in items], ["inconclusive"] * 2)
                self.assertEqual([item["reasons"][0]["code"] for item in items],
                                 ["invalid_spec_locations"] * 2)
                self.assertEqual(self.snapshot(), before)

    def test_discovery_failure_does_not_hide_unaffected_targets(self):
        self.add_spec("001-draft", state="Draft")
        self.configure_roots("product")

        ids = ("product/002-unknown", "specs/001-draft")
        bounded = self.run_targets(*ids)
        self.assertEqual(self.outcomes(self.parse(bounded)), {
            "product/002-unknown": "inconclusive", "specs/001-draft": "unchanged",
        })

        shutil.rmtree(self.root / "specs")
        (self.root / "specs").write_bytes(b"not a directory\n")
        total = self.run_targets(*ids)
        self.assertEqual(self.outcomes(self.parse(total)), {
            "product/002-unknown": "inconclusive", "specs/001-draft": "inconclusive",
        })

    @unittest.skipIf(os.name == "nt", "POSIX file permissions are required to make spec.md unreadable.")
    def test_unreadable_spec_is_incomplete_without_ready_candidate(self):
        if os.geteuid() == 0:
            self.skipTest("Permission-based read failures cannot be injected as root.")
        spec = self.add_spec("001-hidden") / "spec.md"
        spec.chmod(0)
        self.addCleanup(spec.chmod, 0o644)

        completed = self.run_targets("specs/001-hidden")

        item, = self.parse(completed)["specs"]
        self.assertEqual(item["outcome"], "inconclusive")
        self.assertEqual(item["reasons"], [{"rule": "P1", "code": "spec_unreadable"}])

    def test_deterministic_result_across_equivalent_checkouts_and_noop_repeat(self):
        self.record_fresh(self.add_spec("001-retained"))
        self.add_spec("002-demoted")
        self.record_fresh(self.add_spec("003-inconclusive", depends="specs/001-retained"))
        copy = self.base / "other checkout"
        shutil.copytree(self.root, copy)

        ids = ("specs/003-inconclusive", "specs/001-retained", "specs/002-demoted")
        first = self.run_targets(*ids)
        second = self.run_targets(*ids, project=copy)

        self.assertEqual(first.stdout, second.stdout)
        result = self.parse(first)
        self.assertEqual(tuple(self.outcomes(result)), ids)
        self.assertEqual(self.outcomes(result), {
            "specs/001-retained": "unchanged",
            "specs/002-demoted": "corrected",
            "specs/003-inconclusive": "inconclusive",
        })
        self.assertIn(b"artifact_missing", first.stdout)
        self.assertIn(b"Depends on list of relative Markdown links", first.stdout)

        settled = self.snapshot()
        repeat = self.run_targets(*ids)
        self.assertEqual(self.snapshot(), settled)
        self.assertEqual(self.outcomes(self.parse(repeat)), {
            "specs/001-retained": "unchanged",
            "specs/002-demoted": "unchanged",
            "specs/003-inconclusive": "inconclusive",
        })

    def test_offline_run_with_stripped_environment(self):
        self.record_fresh(self.add_spec("001-retained"))
        env = {"PATH": ""}
        if os.name == "nt":
            env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", r"C:\Windows")

        completed = self.run_targets("specs/001-retained", env=env)

        self.assertEqual(completed.returncode, 0, completed.stderr)
        item, = self.parse(completed)["specs"]
        self.assertEqual((item["feature"], item["outcome"], item["status"]),
                         ("specs/001-retained", "unchanged", "Ready"))

    def test_write_failure_is_error_while_independent_demotion_applies_and_retry_recovers(self):
        if os.name != "nt" and os.geteuid() == 0:
            self.skipTest("Permission-based write failures cannot be injected as root.")
        blocked = self.add_spec("001-blocked")
        self.add_spec("002-independent")
        protected = blocked if os.name != "nt" else blocked / "spec.md"
        original_mode = stat.S_IMODE(protected.stat().st_mode)
        protected.chmod(stat.S_IREAD | (stat.S_IEXEC if os.name != "nt" else 0))
        self.addCleanup(lambda: protected.chmod(original_mode))

        failed = self.run_targets("specs/001-blocked", "specs/002-independent")
        result = self.parse(failed)
        self.assertEqual(self.outcomes(result), {
            "specs/001-blocked": "inconclusive", "specs/002-independent": "corrected",
        })
        self.assertIn("status_write_failed", {item["code"] for item in result["specs"][0]["reasons"]})
        self.assertIn(b"**Status**: Ready", (blocked / "spec.md").read_bytes())
        self.assertEqual(
            sorted(path.name for path in blocked.iterdir()), ["spec.md", "tasks.md"]
        )

        protected.chmod(original_mode)
        retry = self.run_targets("specs/001-blocked")

        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(self.outcomes(self.parse(retry)), {"specs/001-blocked": "corrected"})
        self.assertIn(b"**Status**: Draft", (blocked / "spec.md").read_bytes())


V1_COMMIT = "b82b48e4602633226fdddf21197b18c4f3170c12"
FACTORY_PACKAGE = ROOT / "src" / "factory"
UPGRADE_SCRIPT = FACTORY_PACKAGE / "scripts" / "upgrade.py"
PLAN_TEXT = "# Implementation Plan\n\nUse the standard library.\n"
TASKS_TEXT = "# Tasks\n\n- [X] T001 Prepare\n- [ ] T002 Build the feature\n"
FAULT_SHIM = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
with open(os.environ["FACTORY_SHIM_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\n")
fault = os.environ.get("FACTORY_FAULT", "")
is_add = sys.argv[1:3] == ["extension", "add"]
if is_add and fault == "add-fail":
    sys.exit(1)
if is_add and fault == "add-noop":
    sys.exit(0)
code = subprocess.call([os.environ["FACTORY_REAL_SPECIFY"], *sys.argv[1:]])
if is_add and code == 0:
    root = Path.cwd()
    skill = root / ".github/skills/speckit-factory-status/SKILL.md"
    if fault == "stale-skill":
        with skill.open("a", encoding="utf-8") as handle:
            handle.write("\nObsolete Status instructions.\n")
    elif fault == "missing-skill":
        skill.unlink()
    elif fault == "misdirect-hook":
        path = root / ".specify/extensions.yml"
        head, tail = path.read_text(encoding="utf-8").split("  after_plan:", 1)
        path.write_text(head + "  after_plan:" + tail.replace(
            "command: speckit.factory.status", "command: speckit.factory.other", 1), encoding="utf-8")
    elif fault == "drop-handoff":
        path = root / ".github/skills/speckit-plan/SKILL.md"
        path.write_text(path.read_text(encoding="utf-8").replace(
            "hooks.after_plan", "hooks.removed"), encoding="utf-8")
sys.exit(code)
'''


def _force_remove(function, path, _):
    os.chmod(path, stat.S_IRWXU)
    function(path)


class NativeUpgradeConsumerTests(unittest.TestCase):
    """Upgrade real v1 consumers through the native Spec Kit CLI."""

    @classmethod
    def setUpClass(cls):
        from graduate_harness import specify_executable, speckit_version, SPECKIT_MINIMUM

        cls.specify = specify_executable()
        version = speckit_version(cls.specify) if cls.specify else None
        if version is None or version < SPECKIT_MINIMUM:
            raise unittest.SkipTest(
                f"Spec Kit {SPECKIT_MINIMUM} or later is required for native upgrade tests; found {version}."
            )
        if shutil.which("git") is None:
            raise unittest.SkipTest("git is required to build v1 consumers.")
        cls._base = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.base = Path(cls._base.name).resolve()
        archive = cls.base / "v1.zip"
        exported = subprocess.run(
            ["git", "archive", "--format=zip", "-o", str(archive), V1_COMMIT, "src/factory"],
            cwd=ROOT, capture_output=True, check=False,
        )
        if exported.returncode:
            cls._base.cleanup()
            raise unittest.SkipTest(
                f"The v1 baseline commit {V1_COMMIT} is unavailable in this checkout."
            )
        import zipfile
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(cls.base / "v1")
        cls.v1 = cls.base / "v1" / "src" / "factory"

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, onerror=_force_remove)
        cls._base.cleanup()

    def run_tool(self, command, cwd, env=None, stdin=None):
        return subprocess.run(
            command, cwd=cwd, env=env, input=stdin, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            stdin=None if stdin is not None else subprocess.DEVNULL, check=False,
        )

    def git(self, cwd, *args):
        result = self.run_tool([
            "git", "-c", "user.name=factory", "-c", "user.email=factory@example.invalid",
            "-c", "safe.directory=*", *args,
        ], cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def init_project(self, name, *integration):
        project = self.base / name
        project.mkdir()
        result = self.run_tool([
            self.specify, "init", "--here", "--force", "--non-interactive", "--ignore-agent-tools",
            "--script", "ps" if os.name == "nt" else "sh", *integration,
        ], project)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.git(project, "init", "-q", "-b", "main")
        installed = self.run_tool(
            [self.specify, "extension", "add", "--dev", str(self.v1), "--priority", "10"], project
        )
        self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
        return project

    def helper(self, project, mode, payload):
        script = project / ".specify" / "extensions" / "factory" / "scripts" / "status.py"
        result = self.run_tool([sys.executable, str(script), mode], project, stdin=json.dumps(payload))
        return json.loads(result.stdout)

    def write_spec(self, project, name):
        feature = project / "specs" / name
        feature.mkdir(parents=True)
        (feature / "spec.md").write_bytes(
            f"# {name}\n\n**Status**: Draft\n\n- FR-001: Requirement.\n".encode("utf-8")
        )
        return feature

    def author(self, project, feature, operation, content):
        attempt = self.helper(project, "begin", {"operation": operation})["attempt_id"]
        read = self.helper(project, "read", {
            "operation": operation, "attempt_id": attempt, "feature_dir": str(feature),
        })
        measured = self.helper(project, "measure", {
            "operation": operation, "attempt_id": attempt, "feature_dir": str(feature),
            "feature_key": read["feature_key"], "content": content,
        })
        Path(measured["output_path"]).write_bytes(content.encode("utf-8"))
        result = self.helper(project, "lifecycle", {
            "event": f"after_{operation}", "outcome": "completed", "feature_dir": str(feature),
            "attempt_id": attempt, "receipt": {
                "attempt_id": attempt, "feature_key": read["feature_key"], "operation": operation,
                "consumed_inputs": read["consumed_inputs"],
                "expected_output_sha256": measured["expected_output_sha256"],
                "save_confirmation": {
                    "attempt_id": attempt, "output_path": measured["output_path"],
                    "output_sha256": measured["expected_output_sha256"],
                },
            },
        })
        self.assertEqual(result.get("evidence", {}).get("status"), "recorded", result)

    def author_pair(self, project, feature):
        self.author(project, feature, "plan", PLAN_TEXT)
        self.author(project, feature, "tasks", TASKS_TEXT)

    def legacy_dir(self, project, feature):
        key = hashlib.sha256(os.fsencode(os.path.normcase(feature.resolve()))).hexdigest()
        return project / ".specify" / "factory" / "freshness" / key

    def commit(self, project, message):
        self.git(project, "add", "-A")
        self.git(project, "commit", "-q", "-m", message)

    def tree(self, root):
        if not root.exists():
            return {}
        return {
            path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(root).parts
            and "__pycache__" not in path.parts
        }

    def upgrade(self, project, env=None):
        result = self.run_tool([
            sys.executable, str(UPGRADE_SCRIPT), "--dev", str(FACTORY_PACKAGE),
            "--expected-version", "0.0.0", "--priority", "10",
        ], project, env=env)
        lines = [line for line in result.stdout.splitlines() if line.startswith("{")]
        return result.returncode, json.loads(lines[-1]) if lines else None

    def report(self, project, feature):
        # Inspect the portable evidence directly; freshness is not a public Status mode.
        result = status.freshness_report(project, feature)
        return {name: entry.get("state") for name, entry in result["artifacts"].items()}

    def build_v1_consumer(self, name):
        project = self.init_project(
            name, "--integration", "copilot", "--integration-options=--skills"
        )
        features = {
            key: self.write_spec(project, key) for key in (
                "001-verified", "002-absent", "003-malformed", "004-changed-output",
                "005-foreign", "006-crlf",
            )
        }
        for key in ("001-verified", "003-malformed", "004-changed-output", "006-crlf"):
            self.author_pair(project, features[key])
        for key in ("002-absent", "005-foreign"):
            (features[key] / "plan.md").write_bytes(PLAN_TEXT.encode("utf-8"))
            (features[key] / "tasks.md").write_bytes(TASKS_TEXT.encode("utf-8"))
        (self.legacy_dir(project, features["003-malformed"]) / "plan.json").write_text(
            "{not json", encoding="utf-8"
        )
        changed = features["004-changed-output"] / "plan.md"
        changed.write_bytes(changed.read_bytes() + b"\nEdited after the recorded save.\n")
        for artifact in ("spec.md", "plan.md", "tasks.md"):
            path = features["006-crlf"] / artifact
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))

        other = self.base / f"{name}-other-checkout"
        shutil.copytree(project, other, symlinks=True)
        other_feature = other / "specs" / "005-foreign"
        self.author_pair(other, other_feature)
        foreign = self.legacy_dir(other, other_feature)
        shutil.copytree(foreign, project / ".specify" / "factory" / "freshness" / foreign.name)
        shutil.rmtree(other, onerror=_force_remove)

        for feature in features.values():
            spec = feature / "spec.md"
            spec.write_bytes(spec.read_bytes().replace(b"**Status**: Draft", b"**Status**: Ready"))
        (project / ".gitignore").write_text(".specify/factory/freshness/\n", encoding="utf-8")
        self.commit(project, "v1 consumer")
        return project, features

    def test_v1_upgrade_migrates_only_verified_records_and_repeats_and_clones_stay_fresh(self):
        project, features = self.build_v1_consumer("copilot")
        legacy = project / ".specify" / "factory" / "freshness"
        legacy_before = self.tree(legacy)
        artifacts_before = self.tree(project / "specs")
        v2 = project / ".specify" / "factory" / "freshness-v2"

        code, result = self.upgrade(project)

        self.assertEqual(code, 0, result)
        self.assertEqual(result["status"], "complete")
        statuses = {
            (item["feature"], item["artifact"]): item["status"]
            for item in result["migration"]["artifacts"]
        }
        for key in ("001-verified", "006-crlf"):
            for artifact in ("plan.md", "tasks.md"):
                self.assertEqual(statuses[(f"specs/{key}", artifact)], "migrated")
        for key in ("003-malformed", "004-changed-output"):
            self.assertEqual(statuses[(f"specs/{key}", "plan.md")], "unverifiable")
        for (feature, _), value in statuses.items():
            if feature in {"specs/002-absent", "specs/005-foreign"}:
                self.assertNotEqual(value, "migrated")
        self.assertGreaterEqual(result["migration"]["unbound_legacy_record_groups"], 1)
        self.assertEqual(self.tree(project / "specs"), artifacts_before)
        self.assertEqual(self.tree(legacy), legacy_before)
        self.assertEqual(self.report(project, features["001-verified"]),
                         {"plan.md": "fresh", "tasks.md": "fresh"})
        self.assertEqual(self.report(project, features["002-absent"]),
                         {"plan.md": "unknown", "tasks.md": "unknown"})
        self.assertNotEqual(self.report(project, features["004-changed-output"])["plan.md"], "fresh")

        v2_before = self.tree(v2)
        code, repeat = self.upgrade(project)
        self.assertEqual(code, 0, repeat)
        self.assertEqual(self.tree(v2), v2_before)
        self.assertEqual({
            item["status"] for item in repeat["migration"]["artifacts"]
            if item["feature"] in {"specs/001-verified", "specs/006-crlf"}
        }, {"already_migrated"})

        self.commit(project, "migrated v2 evidence")
        for autocrlf in ("false", "true"):
            with self.subTest(autocrlf=autocrlf):
                checkout = self.base / f"copilot-clone-{autocrlf}"
                self.git(self.base, "-c", f"core.autocrlf={autocrlf}", "clone", "-q",
                         "--no-local", str(project), str(checkout))
                installed = self.run_tool([
                    self.specify, "extension", "add", "--force", "--dev",
                    str(FACTORY_PACKAGE), "--priority", "10",
                ], checkout)
                self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
                self.assertFalse((checkout / ".specify" / "factory" / "freshness").exists())
                for key in ("001-verified", "006-crlf"):
                    self.assertEqual(
                        self.report(checkout, checkout / "specs" / key),
                        {"plan.md": "fresh", "tasks.md": "fresh"},
                    )

    def test_generic_command_and_skills_layouts_upgrade(self):
        for label, options in (
            ("commands", "--integration-options=--commands-dir .myagent/commands"),
            ("skills", "--integration-options=--commands-dir .myagent/skills --skills"),
        ):
            with self.subTest(layout=label):
                project = self.init_project(f"generic-{label}", "--integration", "generic", options)
                feature = self.write_spec(project, "001-verified")
                self.author_pair(project, feature)
                self.commit(project, "generic v1")

                code, result = self.upgrade(project)

                self.assertEqual(code, 0, result)
                self.assertEqual(
                    {item["status"] for item in result["migration"]["artifacts"]}, {"migrated"}
                )
                self.assertEqual(self.report(project, feature),
                                 {"plan.md": "fresh", "tasks.md": "fresh"})

    def test_unsupported_integration_stops_before_conversion(self):
        project = self.init_project("claude", "--integration", "claude")
        feature = self.write_spec(project, "001-verified")
        self.author_pair(project, feature)
        legacy = project / ".specify" / "factory" / "freshness"
        legacy_before = self.tree(legacy)

        code, result = self.upgrade(project)

        self.assertEqual(code, 1)
        self.assertEqual(result["status"], "incomplete")
        self.assertNotIn("migration", result)
        self.assertIn("integration", result["error"])
        self.assertFalse((project / ".specify" / "factory" / "freshness-v2").exists())
        self.assertEqual(self.tree(legacy), legacy_before)

    @unittest.skipIf(
        os.name == "nt",
        "Windows process creation resolves only specify.exe, so a PATH shim cannot inject native faults.",
    )
    def test_native_faults_stop_before_conversion_and_recover_without_blind_reinstall(self):
        if os.geteuid() == 0:
            self.skipTest("Permission-based write failures cannot be injected as root.")
        project, _ = self.build_v1_consumer("faults")
        backup = self.base / "faults-backup"
        shutil.copytree(project, backup, symlinks=True)
        legacy = project / ".specify" / "factory" / "freshness"
        legacy_before = self.tree(legacy)
        v2 = project / ".specify" / "factory" / "freshness-v2"
        shim = self.base / "shim"
        shim.mkdir()
        (shim / "specify").write_text(FAULT_SHIM, encoding="utf-8")
        (shim / "specify").chmod(0o755)
        log = self.base / "shim.log"

        def environment(fault=""):
            env = dict(os.environ)
            env.update({
                "PATH": f"{shim}{os.pathsep}{env.get('PATH', '')}",
                "FACTORY_REAL_SPECIFY": self.specify, "FACTORY_SHIM_LOG": str(log),
                "FACTORY_FAULT": fault,
            })
            return env

        def add_calls():
            if not log.exists():
                return 0
            return sum(
                json.loads(line)[:2] == ["extension", "add"]
                for line in log.read_text(encoding="utf-8").splitlines()
            )

        def restore():
            shutil.rmtree(project, onerror=_force_remove)
            shutil.copytree(backup, project, symlinks=True)

        for fault, message in (
            ("add-fail", "Native extension installation failed"), ("add-noop", ""),
            ("stale-skill", "Status"), ("missing-skill", "Status"),
            ("misdirect-hook", "after_plan"), ("drop-handoff", "after_plan"),
        ):
            with self.subTest(fault=fault):
                restore()
                code, result = self.upgrade(project, environment(fault))
                self.assertEqual(code, 1, result)
                self.assertEqual(result["status"], "incomplete")
                self.assertNotIn("migration", result)
                self.assertIn(message, result["error"])
                self.assertFalse(v2.exists())
                self.assertEqual(self.tree(legacy), legacy_before)
                if fault in {"stale-skill", "missing-skill", "misdirect-hook", "drop-handoff"}:
                    calls = add_calls()
                    code, rerun = self.upgrade(project, environment())
                    self.assertEqual(code, 1, rerun)
                    self.assertEqual(add_calls(), calls)
                    self.assertFalse(v2.exists())

        restore()
        v2.mkdir(parents=True)
        v2.chmod(0o555)
        code, failed = self.upgrade(project, environment())
        v2.chmod(0o755)
        self.assertEqual(code, 1, failed)
        statuses = {
            (item["feature"], item["artifact"]): item["status"]
            for item in failed["migration"]["artifacts"]
        }
        self.assertEqual(statuses[("specs/001-verified", "plan.md")], "error")
        self.assertEqual(self.tree(legacy), legacy_before)

        calls = add_calls()
        code, retried = self.upgrade(project, environment())
        self.assertEqual(code, 0, retried)
        self.assertEqual(add_calls(), calls)


if __name__ == "__main__":
    unittest.main()

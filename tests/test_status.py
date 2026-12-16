import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src" / "factory" / "scripts" / "status.py"

_spec = importlib.util.spec_from_file_location("factory_status", SCRIPT)
status = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(status)


class StatusWriterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.spec_path = self.root / "spec.md"

    def tearDown(self):
        self._tmp.cleanup()

    def write_spec(self, content):
        self.spec_path.write_bytes(content)

    def test_updates_each_allowed_target_and_preserves_every_other_byte(self):
        for original_state in ("Draft", "Ready", "Completed"):
            for target in ("Draft", "Ready", "Completed"):
                with self.subTest(original=original_state, target=target):
                    before = (
                        b"---\r\nkey: value\r\n---\r\n"
                        + f"**Status**: {original_state}  \r\n".encode("ascii")
                        + b"body\n"
                    )
                    self.write_spec(before)

                    result = status.update_status(self.spec_path, target)

                    if original_state == target:
                        self.assertEqual(result["status"], "already_matching")
                        self.assertEqual(self.spec_path.read_bytes(), before)
                    else:
                        self.assertEqual(result["status"], "updated")
                        expected = before.replace(
                            f"**Status**: {original_state}".encode("ascii"),
                            f"**Status**: {target}".encode("ascii"),
                        )
                        self.assertEqual(self.spec_path.read_bytes(), expected)

    def test_preserves_lf_and_crlf_and_missing_final_newline(self):
        cases = (
            (b"header\n**Status**: Draft\nbody", b"header\n**Status**: Ready\nbody"),
            (b"header\r\n**Status**: Draft\r\nbody", b"header\r\n**Status**: Ready\r\nbody"),
            (b"header\n**Status**: Draft", b"header\n**Status**: Ready"),
        )
        for before, expected in cases:
            with self.subTest(before=before):
                self.write_spec(before)

                result = status.update_status(self.spec_path, "Ready")

                self.assertEqual(result["status"], "updated")
                self.assertEqual(self.spec_path.read_bytes(), expected)

    def test_missing_duplicate_malformed_and_unrecognized_status_are_not_rewritten(self):
        cases = (
            b"# no status\n",
            b"**Status**: Draft\n**Status**: Ready\n",
            b"**Status**:Draft\n",
            b"**Status**: In Review\n",
        )
        for before in cases:
            with self.subTest(before=before):
                self.write_spec(before)

                result = status.update_status(self.spec_path, "Ready")

                self.assertEqual(result["status"], "skipped")
                self.assertTrue(result["message"])
                self.assertEqual(self.spec_path.read_bytes(), before)

    def test_only_header_value_is_status_metadata(self):
        body = b"\r\n## Example\r\n```\r\n**Status**: Draft\r\n```\r\n"
        original = b"# Feature\r\n\r\n**Status**: Draft \t\r\n" + body
        self.write_spec(original)

        self.assertEqual(status.update_status(self.spec_path, "Ready")["status"], "updated")
        updated = self.spec_path.read_bytes()
        self.assertEqual(updated, b"# Feature\r\n\r\n**Status**: Ready \t\r\n" + body)
        project = status.spec_fingerprint
        self.assertEqual(project(original), project(updated))
        self.assertEqual(project(original), project(updated.replace(b"Ready", b"In Review", 1)))
        self.assertNotEqual(project(original), project(updated.replace(b": Ready", b":  Ready", 1)))
        self.assertNotEqual(project(original), project(updated.replace(b" \t\r\n", b"\r\n", 1)))
        self.assertNotEqual(project(original), project(updated.replace(body, body.replace(b"Draft", b"Ready"))))

        self.write_spec(b"# Feature\r\n" + body)
        self.assertEqual(status.update_status(self.spec_path, "Ready")["status"], "skipped")
        self.assertNotEqual(project(body), project(body.replace(b"Draft", b"Ready")))

    def test_invalid_target_and_unreadable_path_return_explicit_errors(self):
        self.write_spec(b"**Status**: Draft\n")

        invalid_target = status.update_status(self.spec_path, "In Review")
        missing_path = status.update_status(self.root / "missing.md", "Ready")

        self.assertEqual(invalid_target["status"], "error")
        self.assertEqual(missing_path["status"], "error")
        self.assertTrue(invalid_target["message"])
        self.assertTrue(missing_path["message"])
        self.assertEqual(self.spec_path.read_bytes(), b"**Status**: Draft\n")

    def test_replace_failure_returns_error_without_changing_original(self):
        before = b"**Status**: Draft\n"
        self.write_spec(before)

        with mock.patch.object(status.os, "replace", side_effect=OSError("denied")):
            result = status.update_status(self.spec_path, "Ready")

        self.assertEqual(result["status"], "error")
        self.assertIn("denied", result["message"])
        self.assertEqual(self.spec_path.read_bytes(), before)
        self.assertEqual(list(self.root.glob(".spec.md.*.tmp")), [])

    def test_cli_prints_json_and_returns_nonzero_when_status_is_skipped(self):
        self.write_spec(b"# no status\n")

        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "lifecycle"],
            cwd=self.root,
            input=json.dumps({"event": "after_specify", "outcome": "completed",
                              "feature_dir": str(self.root.resolve())}),
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(json.loads(completed.stdout)["status"], "skipped")
        self.assertEqual(self.spec_path.read_bytes(), b"# no status\n")


class FreshnessTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name).resolve()
        self.feature = self.root / "specs" / "001-test"
        self.feature.mkdir(parents=True)
        self.spec = self.feature / "spec.md"
        self.spec.write_bytes(b"# Feature\n\n**Status**: Draft\n\n## Requirements\nKeep A.\n")

    def start(self, operation):
        attempt = status.begin_attempt({"operation": operation})
        return {**attempt, "feature_dir": str(self.feature)}

    def measure(self, attempt, content):
        inputs = status.measure_inputs(self.root, attempt)
        measured = status.measure_output({**attempt, "feature_key": inputs["feature_key"], "content": content})
        self.assertEqual(inputs["buffers"]["spec.md"], self.spec.read_bytes().decode("utf-8"))
        path = Path(measured["output_path"])
        path.write_bytes(content.encode("utf-8"))
        return {
            "attempt_id": attempt["attempt_id"],
            "operation": attempt["operation"],
            "feature_key": inputs["feature_key"],
            "consumed_inputs": inputs["consumed_inputs"],
            "expected_output_sha256": measured["expected_output_sha256"],
            "save_confirmation": {
                "attempt_id": attempt["attempt_id"],
                "output_path": str(path),
                "output_sha256": measured["expected_output_sha256"],
            },
        }

    def publish(self, attempt, receipt):
        return status.publish_baseline(
            self.root, self.feature, attempt["operation"], attempt["attempt_id"], receipt
        )

    def generate(self, operation, content=None):
        attempt = self.start(operation)
        receipt = self.measure(attempt, content or f"# Generated {operation}\r\n")
        self.assertEqual(self.publish(attempt, receipt)["status"], "recorded")
        return next((self.root / ".specify" / "factory" / "freshness").glob(f"*/{operation}.json"))

    def states(self):
        report = status.freshness_report(self.root, self.feature)
        return {name: result["state"] for name, result in report["artifacts"].items()}

    def artifacts(self):
        return {path.name: (path.read_bytes(), path.stat().st_mtime_ns)
                for path in (self.feature / "plan.md", self.feature / "tasks.md")}

    def test_only_confirmed_generation_creates_its_artifact_baseline(self):
        attempt = self.start("plan")
        receipt = self.measure(attempt, "# Plan\u2014exact\r\n")
        self.assertFalse((self.root / ".specify").exists())

        self.spec.write_bytes(self.spec.read_bytes().replace(b"Draft", b"Ready"))
        self.assertEqual(self.publish(attempt, receipt)["status"], "recorded")

        baseline, = (self.root / ".specify" / "factory" / "freshness").glob("*/*.json")
        record = json.loads(baseline.read_bytes())
        self.assertEqual(record["artifact"], "plan.md")
        self.assertEqual(record["output_sha256"], hashlib.sha256("# Plan\u2014exact\r\n".encode("utf-8")).hexdigest())
        self.assertEqual(record["inputs"][".specify/memory/constitution.md"], "missing")

    def test_restored_input_cannot_replace_baseline(self):
        baseline = self.generate("plan")
        record = baseline.read_bytes()
        original = self.spec.read_bytes()
        attempt = self.start("plan")
        self.spec.write_bytes(original.replace(b"Keep A", b"Keep B"))
        receipt = self.measure(attempt, "# A plan made from B\n")
        self.spec.write_bytes(original)

        rejected = self.publish(attempt, receipt)
        self.assertEqual(rejected["status"], "skipped")
        self.assertIn("consumed input", rejected["message"])
        self.assertEqual(baseline.read_bytes(), record)

    def test_substituted_output_or_mismatched_confirmation_cannot_publish(self):
        attempt = self.start("plan")
        receipt = self.measure(attempt, "# Measured output\n")
        cases = (
            {**receipt, "save_confirmation": None},
            {**receipt, "save_confirmation": {
                **receipt["save_confirmation"], "output_path": str(self.feature / "tasks.md")
            }},
            {**receipt, "attempt_id": self.start("plan")["attempt_id"]},
        )
        for invalid in cases:
            with self.subTest(receipt=invalid):
                self.assertEqual(self.publish(attempt, invalid)["status"], "skipped")
        (self.feature / "plan.md").write_bytes(b"# Substituted output\n")
        self.assertIn("pre-save output digest", self.publish(attempt, receipt)["message"])
        self.assertFalse((self.root / ".specify").exists())

    def test_status_only_changes_preserve_fresh_and_stale_states_without_touching_outputs(self):
        plan = self.generate("plan")
        tasks = self.generate("tasks", "- [ ] T001 Do work.\n")
        for mixed in (False, True):
            with self.subTest(mixed=mixed):
                if mixed:
                    self.spec.write_bytes(self.spec.read_bytes().replace(b"Keep A", b"Keep B"))
                    self.generate("plan", "# Plan updated for B\n")
                expected = {"plan.md": "fresh", "tasks.md": "stale" if mixed else "fresh"}
                before = self.artifacts()
                records = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in (plan, tasks)}

                self.assertEqual(self.states(), expected)
                self.spec.write_bytes(self.spec.read_bytes().replace(b"**Status**: Draft", b"**Status**: In Review"))
                self.assertEqual(self.states(), expected)
                self.spec.write_bytes(self.spec.read_bytes().replace(b"**Status**: In Review", b"**Status**: Draft"))
                result = status.apply_lifecycle(self.root, {
                    "event": "after_analyze", "outcome": "completed", "feature_dir": str(self.feature),
                    "analysis_mode": "standalone", "critical": 0,
                })
                self.assertEqual(result["status"], "updated")
                self.assertEqual(self.states(), expected)
                self.assertEqual(self.artifacts(), before)
                self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns) for p in records}, records)
                self.spec.write_bytes(self.spec.read_bytes().replace(b"**Status**: Ready", b"**Status**: Draft"))

    def test_unknown_and_missing_do_not_change_other_artifacts(self):
        self.generate("plan")
        attempt = self.start("tasks")
        receipt = self.measure(attempt, "# Tasks without a confirmed save\n")
        self.assertEqual(self.publish(attempt, {**receipt, "save_confirmation": None})["status"], "skipped")

        report = status.freshness_report(self.root, self.feature)["artifacts"]
        self.assertEqual(report["plan.md"]["state"], "fresh")
        self.assertEqual(report["tasks.md"]["state"], "unknown")
        self.assertTrue(report["tasks.md"]["reason"])
        (self.feature / "tasks.md").unlink()
        self.assertEqual(self.states(), {"plan.md": "fresh", "tasks.md": "missing"})
        self.assertFalse((self.feature / "tasks.md").exists())

    def test_known_change_outweighs_unreadable_input_but_unbound_output_is_unknown(self):
        self.generate("plan")
        self.generate("tasks")
        self.spec.write_bytes(self.spec.read_bytes().replace(b"Keep A", b"Keep B"))
        (self.feature / "research.md").mkdir()
        self.assertEqual(self.states(), {"plan.md": "stale", "tasks.md": "stale"})
        (self.feature / "plan.md").write_bytes(b"# Unrelated plan replacement\n")
        self.assertEqual(self.states(), {"plan.md": "unknown", "tasks.md": "stale"})

    def test_substantive_spec_change_has_same_effect_with_or_without_status(self):
        self.generate("plan")
        self.generate("tasks")
        original = self.spec.read_bytes()
        for edit in (original.replace(b"Keep A", b"Keep B"),
                     original.replace(b"Keep A", b"Keep B").replace(b"Draft", b"Ready")):
            with self.subTest(edit=edit):
                self.spec.write_bytes(edit)
                self.assertEqual(self.states(), {"plan.md": "stale", "tasks.md": "stale"})

    def test_tasks_track_optional_contract_membership_independently_of_plan(self):
        self.generate("plan")
        contracts = self.feature / "contracts"
        contracts.mkdir()
        contract = contracts / "interface.md"
        contract.write_bytes(b"# Interface\n")
        self.generate("tasks")
        contract.unlink()

        report = status.freshness_report(self.root, self.feature)["artifacts"]
        self.assertEqual(report["plan.md"]["state"], "fresh")
        self.assertEqual(report["tasks.md"], {"state": "stale", "changed_inputs": ["contracts/"]})


class LifecycleTests(unittest.TestCase):
    def test_graduate_analyze_cannot_promote_before_finalization(self):
        with tempfile.TemporaryDirectory() as directory:
            feature = Path(directory).resolve()
            spec = feature / "spec.md"
            original = b"# Feature\r\n\r\n**Status**: Draft\r\n"
            spec.write_bytes(original)
            (feature / "tasks.md").write_bytes(b"- [ ] T001 Do work\n")
            base = {"feature_dir": str(feature), "outcome": "completed"}
            finalize = {**base, "event": "graduate-finalization", "readiness": "ready"}
            for phase, payload in (
                ("analyze", {"event": "after_analyze", "analysis_mode": "standalone", "critical": 0, "high": 1}),
                ("analyze", {"event": "after_analyze", "critical": 0}),
                ("analyze", {"event": "after_analyze", "analysis_mode": "graduate-intermediate", "critical": 0, "high": 0}),
                ("analyze", {"event": "after_converge", "tasks_appended": True}),
                ("analyze", finalize),
                ("plan", finalize),
            ):
                with self.subTest(phase=phase, payload=payload), mock.patch.dict(
                    os.environ, {"FACTORY_GRADUATE_PHASE": phase}
                ):
                    result = status.apply_lifecycle(feature, {**base, **payload})
                    self.assertEqual(result["status"], "skipped")
                    self.assertEqual(spec.read_bytes(), original)
            with mock.patch.dict(os.environ):
                os.environ.pop("FACTORY_GRADUATE_PHASE", None)
                self.assertEqual(status.apply_lifecycle(feature, finalize)["status"], "updated")
            self.assertEqual(spec.read_bytes(), original.replace(b": Draft\r\n", b": Ready\r\n"))

    def test_analysis_implementation_and_convergence_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            feature = Path(directory).resolve()
            spec = feature / "spec.md"
            tasks = feature / "tasks.md"
            base = {"feature_dir": str(feature), "outcome": "completed"}
            open_task = b"- [ ] T001 Do work\n"
            completed_task = b"- [X] T001 Do work\n"
            cases = (
                ("after_analyze", {"analysis_mode": "standalone", "critical": 0, "high": 1}, open_task, "Draft", "Ready"),
                ("after_analyze", {"analysis_mode": "standalone", "critical": 1}, None, "Ready", "Draft"),
                ("after_analyze", {"analysis_mode": "graduate-intermediate", "critical": 0, "high": 1}, open_task, "Ready", "Draft"),
                ("after_analyze", {"analysis_mode": "graduate-intermediate", "critical": 0, "high": 0}, open_task, "Draft", None),
                ("after_analyze", {"analysis_mode": "standalone", "critical": False}, open_task, "Draft", None),
                ("after_analyze", {"analysis_mode": "standalone", "critical": 0}, completed_task, "Draft", None),
                ("graduate-finalization", {"readiness": "ready"}, open_task, "Draft", "Ready"),
                ("graduate-finalization", {"readiness": "ready"}, completed_task, "Draft", None),
                ("graduate-finalization", {"readiness": "not ready (findings)"}, None, "Ready", "Draft"),
                ("graduate-finalization", {"readiness": "not ready (clarification)"}, None, "Ready", "Draft"),
                ("graduate-finalization", {"readiness": "unknown"}, open_task, "Draft", None),
                ("after_implement", {}, completed_task, "Ready", "Completed"),
                ("after_implement", {}, completed_task + open_task, "Ready", None),
                ("after_implement", {}, b"# No tasks\n", "Ready", None),
                ("after_converge", {"tasks_appended": True}, open_task, "Completed", "Ready"),
                ("after_converge", {"tasks_appended": False}, open_task, "Completed", None),
                ("after_specify", {"outcome": "cancelled"}, open_task, "Ready", None),
            )
            for event, extra, entries, before, target in cases:
                with self.subTest(event=event, extra=extra, entries=entries):
                    spec.write_text(f"# Feature\n\n**Status**: {before}\n", encoding="utf-8")
                    if entries is not None:
                        tasks.write_bytes(entries)
                    else:
                        tasks.unlink(missing_ok=True)
                    original = spec.read_bytes()

                    result = status.apply_lifecycle(feature, {**base, "event": event, **extra})

                    self.assertEqual(result["status"], "updated" if target else "skipped")
                    self.assertEqual(spec.read_bytes(), original.replace(
                        before.encode(), (target or before).encode()
                    ))


if __name__ == "__main__":
    unittest.main()

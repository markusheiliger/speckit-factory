import hashlib
import importlib.util
import json
import os
import shutil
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


class EvaluationFixture(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name).resolve()
        (self.root / ".specify").mkdir()

    def feature(self, name="example", *, state="Draft", tasks="- [ ] Task\n", dependencies=()):
        folder = self.root / "specs" / name
        folder.mkdir(parents=True)
        header = f"# Feature\n\n**Status**: {state}\n"
        if dependencies:
            header += "\n**Depends on**:\n\n" + "".join(
                f"- [{item}](../{item}/spec.md)\n" for item in dependencies
            )
        (folder / "spec.md").write_text(header, encoding="utf-8")
        (folder / "plan.md").write_text("# Plan\n", encoding="utf-8")
        (folder / "tasks.md").write_text(tasks, encoding="utf-8")
        return folder

    def evidence(self, feature, *, critical=0, high=0):
        for operation in ("plan", "tasks"):
            path = status._record_path(self.root, feature, operation)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({
                "version": status.BASELINE_VERSION, "feature": feature.relative_to(self.root).as_posix(),
                "artifact": f"{operation}.md",
                "inputs": status._snapshot(self.root, feature, operation).fingerprints,
                "output_sha256": status._fingerprint((feature / f"{operation}.md").read_bytes()),
            }), encoding="utf-8")
        path = status._record_path(self.root, feature, "analyze")
        path.write_text(json.dumps({
            "version": status.BASELINE_VERSION, "feature": feature.relative_to(self.root).as_posix(),
            "operation": "analyze", "critical": critical, "high": high,
            "inputs": {name: status._fingerprint((feature / name).read_bytes(), spec=name == "spec.md")
                       for name in ("spec.md", "plan.md", "tasks.md")},
        }), encoding="utf-8")

    def evaluate(self, *features):
        return status.evaluate_status(self.root, {
            "spec_ids": [feature.relative_to(self.root).as_posix() for feature in features],
        })


class UnifiedEvaluationTests(EvaluationFixture):
    def test_unnamed_dependent_reports_blocked_writes_without_hiding_prerequisite_correction(self):
        replace_bytes = status._replace_bytes
        replace_file = status.os.replace
        for failure, code in (("drift", "readiness_inputs_changed"), ("readback", "status_write_failed")):
            with self.subTest(failure=failure):
                base = self.feature(f"base-{failure}", state="Ready")
                other = self.feature(f"other-{failure}", state="Completed", tasks="- [x] Done\n")
                child = self.feature(f"child-{failure}", state="Ready", dependencies=(base.name, other.name))
                for feature in (base, child):
                    self.evidence(feature)
                (base / "tasks.md").write_bytes(b"- [ ] Changed\n")
                child_spec = child / "spec.md"
                initial = child_spec.read_bytes()

                def drift(path, original, updated, verify):
                    if path == child_spec and failure == "drift":
                        (child / "tasks.md").write_bytes(b"- [ ] Concurrent change\n")
                    return replace_bytes(path, original, updated, verify)

                def confirm(source, destination):
                    if destination != child_spec or failure != "readback":
                        replace_file(source, destination)

                with mock.patch.object(status, "_replace_bytes", side_effect=drift), mock.patch.object(
                    status.os, "replace", side_effect=confirm,
                ):
                    confirmed, blocked = self.evaluate(base)
                self.assertEqual((confirmed["role"], confirmed["outcome"], confirmed["status"]),
                                 ("target", "corrected", "Draft"))
                self.assertEqual((blocked["feature"], blocked["role"], blocked["outcome"]),
                                 (f"specs/{child.name}", "dependent", "inconclusive"))
                self.assertIsNone(blocked["status"])
                self.assertIn(code, {reason["code"] for reason in blocked["reasons"]})
                self.assertEqual(child_spec.read_bytes(), initial)

    def test_dependency_declarations_ignore_commented_examples_and_headings(self):
        self.feature("base", state="Completed", tasks="- [x] Done\n")
        for name, header, expected, code in (
            ("example", "<!--\n**Depends on**:\n- [Example](../missing/spec.md)\n-->\n",
             "unchanged", "readiness_verified"),
            ("heading", "<!--\n## Example\n-->\n**Depends on**:\n- [Missing](../missing/spec.md)\n",
             "corrected", "dependency_missing"),
            ("list", "**Depends on**:\n<!--\n- [Example](../missing/spec.md)\n-->\n- [Base](../base/spec.md)\n",
             "unchanged", "readiness_verified"),
        ):
            with self.subTest(name=name):
                feature = self.feature(name, state="Ready")
                path = feature / "spec.md"
                path.write_bytes(path.read_bytes() + b"\n" + header.encode("ascii"))
                self.evidence(feature)
                result, = self.evaluate(feature)
                self.assertEqual(result["outcome"], expected)
                self.assertIn(code, {reason["code"] for reason in result["reasons"]})

    def test_lazy_nested_quotation_does_not_hide_markers_after_the_quote(self):
        feature = self.feature(state="Ready")
        document = feature / "research.md"
        quote = b"- Parent\n\n    > Quoted paragraph\n    [NEEDS CLARIFICATION: quoted continuation]\n"
        document.write_bytes(quote)
        self.evidence(feature)
        result, = self.evaluate(feature)
        self.assertEqual((result["outcome"], result["status"]), ("unchanged", "Ready"))
        document.write_bytes(quote + b"## Outside [NEEDS CLARIFICATION: real]\n")
        result, = self.evaluate(feature)
        self.assertEqual(result["status"], "Draft")
        self.assertIn("clarification_marker", {reason["code"] for reason in result["reasons"]})
        tasks = b"> Quoted paragraph\ncontinuation\n- [x] Actual\n"
        self.assertEqual(status._inventory_from_bytes(tasks), ([b"x"], True))
        for prefix in (b"> Heading\n> ===\n", b"> ```\n> Example\n", b"> <!--\n> Example -->\n"):
            visible, verified = status._visible_lines(prefix + b"[NEEDS CLARIFICATION: outside]\n")
            self.assertTrue(verified)
            self.assertEqual(visible, [b"[NEEDS CLARIFICATION: outside]"])

    def test_completion_cannot_rewrite_commented_or_unreadable_spec_metadata(self):
        examples = (
            b"# Feature\n\n<!--\n**Status**: Draft\n-->\n",
            b"# Feature\n\n**Status**: Draft\n\n## Requirements\n\xff\n",
        )
        for index, content in enumerate(examples):
            with self.subTest(index=index):
                feature = self.feature(f"example-{index}", tasks="- [x] Done\n")
                path = feature / "spec.md"
                path.write_bytes(content)
                result, = self.evaluate(feature)
                self.assertEqual(result["outcome"], "inconclusive")
                self.assertEqual(result["reasons"][0]["rule"], "P1")
                self.assertEqual(path.read_bytes(), content)

    def test_real_status_survives_commented_alternatives_and_headings(self):
        feature = self.feature(tasks="- [x] Done\n")
        path = feature / "spec.md"
        content = b"# Feature\n\n<!--\n## Example\n**Status**: Ready\n-->\n**Status**: Draft\n"
        path.write_bytes(content)
        result, = self.evaluate(feature)
        self.assertEqual(result["status"], "Completed")
        self.assertEqual(path.read_bytes(), content.replace(b"**Status**: Draft", b"**Status**: Completed"))

    def test_markers_and_tasks_in_nested_list_quotes_are_excluded(self):
        feature = self.feature(state="Ready")
        document = feature / "research.md"
        quoted = "- Parent item\n\n    > [NEEDS CLARIFICATION: quoted example]\n"
        document.write_text(quoted, encoding="utf-8")
        self.evidence(feature)
        self.assertEqual(self.evaluate(feature)[0]["outcome"], "unchanged")
        document.write_text(quoted + "\n[NEEDS CLARIFICATION: real]\n", encoding="utf-8")
        corrected, = self.evaluate(feature)
        self.assertEqual(corrected["status"], "Draft")
        self.assertIn("clarification_marker", {reason["code"] for reason in corrected["reasons"]})
        tasks = b"- [x] Actual\n\n    > - [ ] Quoted sample\n"
        self.assertEqual(status._inventory_from_bytes(tasks), ([b"x"], True))

    def test_percent_encoded_dependency_links_resolve_only_within_scope(self):
        self.feature("with space", state="Completed", tasks="- [x] Done\n")
        for name, target, expected, code in (
            ("allowed", "../with%20space/spec.md", "unchanged", None),
            ("outside", "%2e%2e/%2e%2e/%2e%2e/outside/spec.md", "inconclusive",
             "invalid_dependency_declaration"),
        ):
            with self.subTest(target=target):
                feature = self.feature(name, state="Ready")
                path = feature / "spec.md"
                path.write_bytes(path.read_bytes() + f"\n**Depends on**:\n- [Base]({target})\n".encode())
                self.evidence(feature)
                result, = self.evaluate(feature)
                self.assertEqual(result["outcome"], expected)
                if code:
                    self.assertIn(code, {reason["code"] for reason in result["reasons"]})

    def test_multiple_corrections_do_not_rescan_unrelated_specs(self):
        first = self.feature("first", tasks="- [x] Done\n")
        second = self.feature("second", tasks="- [x] Done\n")
        unrelated = self.feature("unrelated") / "spec.md"
        reads = []
        read_bytes = Path.read_bytes

        def capture(path):
            if path == unrelated:
                reads.append(path)
            return read_bytes(path)

        with mock.patch.object(Path, "read_bytes", capture), mock.patch.object(
            status, "discover_specs", wraps=status.discover_specs,
        ) as discovery:
            results = self.evaluate(first, second)
        self.assertEqual([item["status"] for item in results], ["Completed", "Completed"])
        discovery.assert_called_once()
        self.assertEqual(reads, [unrelated])

    def test_scoped_write_guard_detects_new_normalized_alias(self):
        feature = self.feature("caf\u00e9", tasks="- [x] Done\n")
        alias = feature.with_name("cafe\u0301")
        if Path(os.path.normcase(alias)).name == Path(os.path.normcase(feature)).name:
            self.skipTest("Filesystem does not distinguish Unicode normalization forms.")
        replace = status._replace_bytes

        def intervene(path, original, updated, verify):
            try:
                alias.mkdir()
            except FileExistsError:
                self.skipTest("Filesystem does not distinguish Unicode normalization forms.")
            (alias / "spec.md").write_bytes(original)
            return replace(path, original, updated, verify)

        with mock.patch.object(status, "_replace_bytes", side_effect=intervene):
            result, = self.evaluate(feature)
        self.assertEqual(result["outcome"], "inconclusive")
        self.assertIn(b"**Status**: Draft", (feature / "spec.md").read_bytes())

    def test_failed_completion_preserves_analysis_record_and_evaluates_stale_tasks(self):
        feature = self.feature(state="Ready")
        self.evidence(feature)
        path = status._record_path(self.root, feature, "analyze")
        previous = path.read_bytes()
        (feature / "tasks.md").write_text("- [ ] Changed\n", encoding="utf-8")
        result = status.complete_command(self.root, {
            "feature_dir": str(feature), "outcome": "failed", "operation": "analyze",
        })
        self.assertNotIn("evidence", result)
        self.assertEqual(result["specs"][0]["status"], "Draft")
        self.assertEqual(path.read_bytes(), previous)

    def test_analyze_publishes_only_verified_current_findings(self):
        feature = self.feature()
        self.evidence(feature, high=1)
        attempt = status.begin_attempt({"operation": "analyze"})["attempt_id"]
        invocation = {"operation": "analyze", "feature_dir": str(feature), "attempt_id": attempt}
        receipt = status.measure_inputs(self.root, invocation)
        path = status._record_path(self.root, feature, "analyze")
        previous = path.read_bytes()
        for counts in ({"critical": False, "high": 0}, {"critical": 0}, {"critical": 0, "high": -1}):
            rejected = status.complete_command(self.root, {
                **invocation, "outcome": "completed", "receipt": {**receipt, **counts},
            })
            self.assertEqual(rejected["evidence"]["status"], "skipped")
            self.assertEqual(path.read_bytes(), previous)
        result = status.complete_command(self.root, {
            **invocation, "outcome": "completed", "receipt": {**receipt, "critical": 0, "high": 0},
        })
        self.assertEqual(result["evidence"]["status"], "recorded")
        self.assertEqual(result["specs"][0]["status"], "Ready")
        self.assertEqual(json.loads(path.read_bytes())["high"], 0)

    def test_later_write_failure_does_not_hide_earlier_correction(self):
        first = self.feature("first", state="Ready", tasks="- [x] Done\n")
        second = self.feature("second", state="Ready", tasks="- [x] Done\n")
        replace = status._replace_bytes

        def intervene(path, original, updated, verify):
            if path.parent == second:
                (second / "tasks.md").write_text("- [ ] Reopened\n", encoding="utf-8")
            return replace(path, original, updated, verify)

        with mock.patch.object(status, "_replace_bytes", side_effect=intervene):
            confirmed, inconclusive = self.evaluate(first, second)
        self.assertEqual((confirmed["outcome"], confirmed["status"]), ("corrected", "Completed"))
        self.assertEqual(inconclusive["outcome"], "inconclusive")
        self.assertIn(b"Completed", (first / "spec.md").read_bytes())
        self.assertIn(b"Ready", (second / "spec.md").read_bytes())

    def test_unconfirmed_write_is_not_reported_as_a_correction(self):
        first = self.feature("first", state="Ready", tasks="- [x] Done\n")
        second = self.feature("second", state="Ready", tasks="- [x] Done\n")
        replace = status.os.replace

        def drop_second(source, destination):
            if destination.parent != second:
                replace(source, destination)

        with mock.patch.object(status.os, "replace", side_effect=drop_second):
            confirmed, unconfirmed = self.evaluate(first, second)
        self.assertEqual((confirmed["outcome"], confirmed["status"]), ("corrected", "Completed"))
        self.assertEqual(unconfirmed["outcome"], "inconclusive")
        self.assertIn("status_write_failed", {item["code"] for item in unconfirmed["reasons"]})
        self.assertIn(b"Ready", (second / "spec.md").read_bytes())

    def test_converge_completion_uses_task_precedence_and_leaves_evidence_unchanged(self):
        feature = self.feature(state="Completed", tasks="- [x] Done\n")
        self.evidence(feature)
        evidence = {path: path.read_bytes() for path in
                    status._record_path(self.root, feature, "analyze").parent.iterdir()}
        (feature / "tasks.md").write_text("- [x] Done\n- [ ] Appended\n", encoding="utf-8")
        result = status.complete_command(self.root, {"feature_dir": str(feature), "outcome": "completed"})
        self.assertNotIn("evidence", result)
        self.assertEqual(result["specs"][0]["status"], "Ready")
        self.assertEqual(result["specs"][0]["reasons"][0]["rule"], "FR-004a")
        self.assertEqual({path: path.read_bytes() for path in evidence}, evidence)

    def test_malformed_dependency_diagnostic_is_limited_to_readiness_pass(self):
        cases = (("ready-pass", "- [ ] Open\n", "inconclusive", True),
                 ("complete", "- [x] Done\n", "corrected", False),
                 ("ongoing", "- [x] Done\n- [ ] Open\n", "unchanged", False))
        for name, inventory, outcome, has_r7 in cases:
            with self.subTest(name=name):
                feature = self.feature(name, state="Ready", tasks=inventory)
                path = feature / "spec.md"
                path.write_bytes(path.read_bytes() + b'\n**Depends on**: ["specs/old"]\n')
                self.evidence(feature)
                result, = self.evaluate(feature)
                self.assertEqual(result["outcome"], outcome)
                self.assertEqual("R7" in {reason["rule"] for reason in result["reasons"]}, has_r7)

    def test_transitive_corrections_settle_in_either_target_order(self):
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                base = self.feature(f"base-{reverse}")
                middle = self.feature(f"middle-{reverse}", dependencies=(base.name,))
                end = self.feature(f"end-{reverse}", dependencies=(middle.name,))
                for feature in (base, middle, end):
                    self.evidence(feature)
                targets = (end, base) if reverse else (base, end)
                self.assertEqual([item["status"] for item in self.evaluate(*targets)], ["Ready"] * 3)
                (base / "tasks.md").write_text("- [ ] Changed\n", encoding="utf-8")
                results = self.evaluate(*targets)
                self.assertEqual([item["status"] for item in results], ["Draft"] * 3)
                self.assertEqual([item["role"] for item in results], ["target", "target", "dependent"])

    def test_completion_and_implementation_precede_missing_evidence(self):
        done = self.feature("done", state="Ready", tasks="- [x] Done\n")
        ongoing = self.feature("ongoing", state="Completed", tasks="- [x] Done\n- [ ] Open\n")
        draft = self.feature("draft", state="Ready")
        results = self.evaluate(done, ongoing, draft)
        self.assertEqual([result["status"] for result in results], ["Completed", "Ready", "Draft"])
        self.assertEqual([result["reasons"][0]["rule"] for result in results[:2]], ["P2", "FR-004a"])

    def test_promotion_preserves_evidence_and_immediate_rerun_performs_no_writes(self):
        feature = self.feature()
        self.evidence(feature)
        first, = self.evaluate(feature)
        self.assertEqual((first["previous"], first["status"]), ("Draft", "Ready"))
        with mock.patch.object(status, "_replace_bytes") as writer:
            second, = self.evaluate(feature)
        writer.assert_not_called()
        self.assertEqual((second["outcome"], second["status"]), ("unchanged", "Ready"))

    def test_visible_clarification_marker_and_definite_failure_outrank_unverified_rules(self):
        feature = self.feature(state="Ready")
        document = feature / "research.md"
        document.write_text("```\n[NEEDS CLARIFICATION: sample]\n```\n", encoding="utf-8")
        self.evidence(feature)
        self.assertEqual(self.evaluate(feature)[0]["outcome"], "unchanged")
        document.write_text("`[NEEDS CLARIFICATION: real]`\n", encoding="utf-8")
        (feature / "tasks.md").write_bytes(b"\xff")
        result, = self.evaluate(feature)
        self.assertEqual(result["status"], "Draft")
        self.assertIn("R9", {reason["rule"] for reason in result["reasons"]})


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

    def test_cli_reports_inconclusive_for_a_spec_without_status(self):
        project = self.root.resolve()
        (project / ".specify").mkdir()
        feature = project / "specs" / "example"
        feature.mkdir(parents=True)
        path = feature / "spec.md"
        path.write_bytes(b"# no status\n")

        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "evaluate"],
            cwd=self.root,
            input=json.dumps({"feature_dir": str(feature)}),
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0)
        self.assertEqual(json.loads(completed.stdout)["specs"][0]["outcome"], "inconclusive")
        self.assertEqual(path.read_bytes(), b"# no status\n")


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
        return status._record_path(self.root, self.feature, operation)

    def create_legacy_record(self, operation):
        snapshot = status._snapshot(self.root, self.feature, operation, portable=False)
        output = (self.feature / f"{operation}.md").read_bytes()
        record = {
            "version": 1,
            "artifact": f"{operation}.md",
            "inputs": snapshot.fingerprints,
            "output_sha256": hashlib.sha256(output).hexdigest(),
        }
        path = status._legacy_record_path(self.root, self.feature, operation)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record), encoding="ascii")
        return path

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

        baseline = status._record_path(self.root, self.feature, "plan")
        record = json.loads(baseline.read_bytes())
        self.assertEqual(record["version"], 2)
        self.assertEqual(record["feature"], "specs/001-test")
        self.assertEqual(record["artifact"], "plan.md")
        self.assertEqual(record["output_sha256"], status._fingerprint("# Plan\u2014exact\r\n".encode("utf-8")))
        self.assertEqual(record["inputs"][".specify/memory/constitution.md"], "missing")

    def test_portable_evidence_survives_relocated_lf_and_crlf_checkouts(self):
        self.generate("plan", "# Plan\r\n")
        self.generate("tasks", "- [ ] T001 Do work.\r\n")
        destination = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(lambda: shutil.rmtree(destination))
        target_feature = destination / "specs" / "001-test"
        target_feature.mkdir(parents=True)
        for name in ("spec.md", "plan.md", "tasks.md"):
            shutil.copyfile(self.feature / name, target_feature / name)
        source_records = self.root / ".specify" / "factory" / "freshness-v2"
        target_records = destination / ".specify" / "factory" / "freshness-v2"
        shutil.copytree(source_records, target_records)

        self.assertEqual(
            status.freshness_report(destination, target_feature)["artifacts"],
            {"plan.md": {"state": "fresh"}, "tasks.md": {"state": "fresh"}},
        )
        for path in (target_feature / "spec.md", target_feature / "plan.md", target_feature / "tasks.md"):
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n").replace(b"\r\r\n", b"\r\n"))

        self.assertEqual(
            status.freshness_report(destination, target_feature)["artifacts"],
            {"plan.md": {"state": "fresh"}, "tasks.md": {"state": "fresh"}},
        )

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

    def test_platform_line_ending_save_of_the_measured_buffer_publishes(self):
        attempt = self.start("plan")
        receipt = self.measure(attempt, "# Measured output\n\nLine two.\n")
        plan = self.feature / "plan.md"
        plan.write_bytes(plan.read_bytes().replace(b"\n", b"\r\n"))

        self.assertEqual(self.publish(attempt, receipt)["status"], "recorded")
        self.assertEqual(status.freshness_report(self.root, self.feature)["artifacts"]["plan.md"]["state"], "fresh")

        attempt = self.start("plan")
        receipt = self.measure(attempt, "# Measured output\n\nLine two.\n")
        plan.write_bytes(b"# Measured output\r\n\r\nLine two. \r\n")
        self.assertIn("pre-save output digest", self.publish(attempt, receipt)["message"])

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
                result = status.update_status(self.spec, "Ready")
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

    def test_migration_publishes_only_fully_verified_v1_evidence_and_is_repeatable(self):
        self.spec.write_bytes(b"# Feature\n\n**Status**: Ready\n\n## Requirements\nKeep A.\n")
        (self.feature / "plan.md").write_bytes(b"# Plan\r\n")
        legacy = self.create_legacy_record("plan")

        first = status.migrate_legacy(self.root)

        self.assertEqual(first["status"], "complete")
        self.assertEqual(first["artifacts"], [{
            "feature": "specs/001-test", "artifact": "plan.md", "status": "migrated"
        }])
        migrated = status._record_path(self.root, self.feature, "plan")
        self.assertEqual(json.loads(migrated.read_bytes())["version"], 2)
        self.assertEqual(status._freshness(self.root, self.feature, "plan")["state"], "fresh")
        self.assertTrue(legacy.is_file())
        self.assertEqual(status.migrate_legacy(self.root)["artifacts"][0]["status"], "already_migrated")

    def test_migration_accepts_equivalent_line_endings_but_never_guesses(self):
        (self.feature / "plan.md").write_bytes(b"# Plan\n")
        legacy = self.create_legacy_record("plan")
        self.spec.write_bytes(self.spec.read_bytes().replace(b"\n", b"\r\n"))
        (self.feature / "plan.md").write_bytes(b"# Plan\r\n")

        result = status.migrate_legacy(self.root)

        self.assertEqual(result["artifacts"][0]["status"], "migrated")
        self.assertEqual(status._freshness(self.root, self.feature, "plan")["state"], "fresh")
        status._record_path(self.root, self.feature, "plan").unlink()
        (self.feature / "plan.md").write_bytes(b"# Different plan\r\n")

        result = status.migrate_legacy(self.root)

        self.assertEqual(result["artifacts"][0]["status"], "unverifiable")
        self.assertFalse(status._record_path(self.root, self.feature, "plan").exists())
        self.assertTrue(legacy.is_file())
        self.assertEqual(status.migration_diagnostics(result), [
            "specs/001-test: plan.md legacy evidence could not be verified; run the upgrade in "
            "the checkout that recorded it, or rerun /speckit-plan for this feature to record "
            "verified evidence."
        ])
        self.assertIn(
            "original checkout",
            status.migration_diagnostics({"artifacts": [], "unbound_legacy_record_groups": 2})[0],
        )

    def test_migration_write_failure_is_incomplete_and_recovers_without_rewriting_v1(self):
        (self.feature / "plan.md").write_bytes(b"# Plan\n")
        legacy = self.create_legacy_record("plan")
        original_legacy = legacy.read_bytes()

        with mock.patch.object(status.os, "replace", side_effect=OSError("injected")):
            failed = status.migrate_legacy(self.root)

        self.assertEqual(failed["status"], "incomplete")
        self.assertEqual(failed["artifacts"][0]["status"], "error")
        self.assertFalse(status._record_path(self.root, self.feature, "plan").exists())
        self.assertEqual(legacy.read_bytes(), original_legacy)

        recovered = status.migrate_legacy(self.root)

        self.assertEqual(recovered["status"], "complete")
        self.assertEqual(recovered["artifacts"][0]["status"], "migrated")
        self.assertEqual(legacy.read_bytes(), original_legacy)

    def test_bare_report_never_writes_or_migrates_legacy_evidence(self):
        (self.feature / "plan.md").write_bytes(b"# Legacy plan\n")
        legacy = self.create_legacy_record("plan")
        original_legacy = legacy.read_bytes()

        report = status.freshness_report(self.root, self.feature)

        self.assertEqual(report["artifacts"]["plan.md"]["state"], "fresh")
        self.assertEqual(legacy.read_bytes(), original_legacy)
        self.assertFalse((self.root / ".specify" / "factory" / "freshness-v2").exists())


class ProjectScopeTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name).resolve()
        (self.root / ".specify").mkdir()

    def add_spec(self, relative, status="Draft", body=""):
        directory = self.root / relative
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "spec.md").write_text(
            f"# Feature\n\n**Status**: {status}\n\n{body}", encoding="utf-8"
        )
        return directory

    def test_missing_default_root_is_a_verified_empty_scope(self):
        scope = status.discover_specs(self.root)

        self.assertEqual(scope.specs, {})
        self.assertEqual(scope.issues, [])
        self.assertEqual(scope.gaps, [])

    def test_custom_and_overlapping_roots_are_indexed_once_by_project_identity(self):
        self.add_spec("specs/001-default")
        self.add_spec("product/features/custom")
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        (factory / "spec-locations.json").write_text(
            json.dumps({"additional_roots": ["product", "product/features"]}),
            encoding="utf-8",
        )

        scope = status.discover_specs(self.root)

        self.assertEqual(
            set(scope.specs), {"specs/001-default", "product/features/custom"}
        )
        self.assertEqual(
            scope.specs["product/features/custom"].path,
            self.root / "product" / "features" / "custom" / "spec.md",
        )
        self.assertEqual(scope.issues, [])

    def test_invalid_scope_configuration_is_fatal(self):
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        config = factory / "spec-locations.json"
        for value in (b"{", b'{"additional_roots":["../outside"]}',
                      b'{"additional_roots":"product"}'):
            with self.subTest(value=value):
                config.write_bytes(value)
                with self.assertRaises(ValueError):
                    status.discover_specs(self.root)

    def test_dangling_scope_config_link_is_not_treated_as_absent(self):
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        config = factory / "spec-locations.json"
        try:
            config.symlink_to(factory / "missing.json")
        except (OSError, NotImplementedError):
            self.skipTest("File symlinks are unavailable on this host.")

        with self.assertRaises(status.InvalidSpecLocations):
            status.discover_specs(self.root)

    def test_scope_config_inspection_errors_fail_closed(self):
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        config = factory / "spec-locations.json"
        config.write_text('{"additional_roots":[]}', encoding="utf-8")
        original_lstat = Path.lstat

        def fail_config(path):
            if path == config:
                raise PermissionError("injected config inspection failure")
            return original_lstat(path)

        with mock.patch.object(Path, "lstat", fail_config):
            with self.assertRaises(status.InvalidSpecLocations):
                status.discover_specs(self.root)

    def test_missing_configured_root_is_a_discovery_gap_not_an_empty_success(self):
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        (factory / "spec-locations.json").write_text(
            '{"additional_roots":["product/features"]}', encoding="utf-8"
        )

        scope = status.discover_specs(self.root)

        self.assertIn("product/features", scope.gaps)
        self.assertEqual(scope.issues[0]["code"], "discovery_failed")
        self.assertEqual(scope.issues[0]["location"], "product/features")

    def test_unreadable_scope_config_fails_closed(self):
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        config = factory / "spec-locations.json"
        config.write_text('{"additional_roots":[]}', encoding="utf-8")
        original_read_text = Path.read_text

        def fail_config(path, *args, **kwargs):
            if path == config:
                raise PermissionError("injected config read failure")
            return original_read_text(path, *args, **kwargs)

        with mock.patch.object(Path, "read_text", fail_config):
            with self.assertRaises(status.InvalidSpecLocations):
                status.discover_specs(self.root)

    def test_every_configured_root_failing_is_bounded_not_fatal(self):
        self.add_spec("specs/001-default")
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        (factory / "spec-locations.json").write_text(
            '{"additional_roots":["product/features","experiments"]}', encoding="utf-8"
        )

        scope = status.discover_specs(self.root)

        self.assertEqual(sorted(scope.gaps), ["experiments", "product/features"])
        self.assertEqual(
            sorted(issue["location"] for issue in scope.issues
                   if issue["code"] == "discovery_failed"),
            ["experiments", "product/features"],
        )
        self.assertEqual(set(scope.specs), {"specs/001-default"})

    def test_nested_initialized_project_is_not_scanned(self):
        self.add_spec("specs/001-parent")
        self.add_spec("specs/001-parent/nested/specs/002-child")
        (self.root / "specs" / "001-parent" / "nested" / ".specify").mkdir()

        scope = status.discover_specs(self.root)

        self.assertEqual(set(scope.specs), {"specs/001-parent"})

    def test_identity_normalizes_unicode_and_collisions_are_host_independent(self):
        composed = Path("specs") / "\u00e9-feature"
        decomposed = Path("specs") / "e\u0301-feature"

        self.assertEqual(status.portable_identity(composed),
                         status.portable_identity(decomposed))
        self.assertEqual(
            status._identity_collisions(["specs/Feature", "specs/feature"]),
            [["specs/Feature", "specs/feature"]],
        )

    def test_distinct_paths_with_same_nfc_identity_are_ambiguous(self):
        composed = self.root / "specs" / "\u00e9-feature"
        decomposed = self.root / "specs" / "e\u0301-feature"
        if composed.resolve() == decomposed.resolve():
            self.skipTest("The filesystem normalizes these Unicode names to one path.")
        self.add_spec("specs/\u00e9-feature")
        self.add_spec("specs/e\u0301-feature")

        scope = status.discover_specs(self.root)

        self.assertNotIn("specs/\u00e9-feature", scope.specs)
        self.assertEqual(
            [issue for issue in scope.issues if issue["code"] == "ambiguous_spec_identity"],
            [{"code": "ambiguous_spec_identity", "feature": "specs/\u00e9-feature"}],
        )

    def test_unreadable_case_alias_keeps_readable_identity_ambiguous(self):
        readable = self.add_spec("specs/Feature")
        unreadable = self.add_spec("specs/feature")
        if readable.resolve() == unreadable.resolve():
            self.skipTest("The filesystem is case-insensitive.")
        unreadable_spec = unreadable / "spec.md"
        original_read_bytes = Path.read_bytes

        def fail_alias(path):
            if path == unreadable_spec:
                raise PermissionError("injected unreadable alias")
            return original_read_bytes(path)

        with mock.patch.object(Path, "read_bytes", fail_alias):
            scope = status.discover_specs(self.root)

        self.assertNotIn("specs/Feature", scope.specs)
        self.assertIn(
            {"code": "spec_unreadable", "feature": "specs/feature"}, scope.issues
        )
        self.assertEqual(
            {
                (issue["code"], issue.get("feature"))
                for issue in scope.issues
                if issue["code"] == "ambiguous_spec_identity"
            },
            {
                ("ambiguous_spec_identity", "specs/Feature"),
                ("ambiguous_spec_identity", "specs/feature"),
            },
        )

    def test_linked_configured_root_is_rejected_as_a_discovery_gap(self):
        import shutil

        outside = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(outside))
        link = self.root / "linked"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlinks are unavailable on this host.")
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        (factory / "spec-locations.json").write_text(
            '{"additional_roots":["linked"]}', encoding="utf-8"
        )

        scope = status.discover_specs(self.root)

        self.assertIn("linked", scope.gaps)
        self.assertEqual(scope.issues[0]["code"], "discovery_failed")

    def test_dependency_resolution_distinguishes_missing_ambiguous_cycle_and_completed(self):
        missing = self.add_spec(
            "specs/001-missing", status="Ready",
            body="**Depends on**:\n- [Absent](../099-absent/spec.md)\n",
        )
        ambiguous = self.add_spec(
            "specs/002-ambiguous", status="Ready",
            body="**Depends on**:\n- [Feature](../Feature/spec.md)\n",
        )
        first = self.add_spec(
            "specs/003-cycle-a", status="Ready",
            body="**Depends on**:\n- [B](../004-cycle-b/spec.md)\n",
        )
        self.add_spec(
            "specs/004-cycle-b", status="Ready",
            body="**Depends on**:\n- [A](../003-cycle-a/spec.md)\n",
        )
        completed = self.add_spec("specs/005-completed", status="Completed")
        valid = self.add_spec(
            "specs/006-valid", status="Ready",
            body="**Depends on**:\n- [Completed](../005-completed/spec.md)\n",
        )
        scope = status.discover_specs(self.root)
        scope = status.ProjectScope(
            scope.root, scope.additional_roots, scope.specs,
            scope.issues + [
                {"code": "ambiguous_spec_identity", "feature": "specs/feature"}
            ],
            scope.gaps,
        )

        self.assertIn(
            "dependency_missing",
            [item["code"] for item in status._dependency_reasons(
                scope, "specs/001-missing"
            )[0]],
        )
        self.assertIn(
            "dependency_ambiguous",
            [item["code"] for item in status._dependency_reasons(
                scope, "specs/002-ambiguous"
            )[0]],
        )
        self.assertIn(
            "dependency_cycle",
            [item["code"] for item in status._dependency_reasons(
                scope, "specs/003-cycle-a"
            )[0]],
        )
        self.assertEqual(status._dependency_reasons(scope, "specs/006-valid"), ([], False))
        self.assertTrue((completed / "spec.md").is_file())
        self.assertTrue((first / "spec.md").is_file())
        self.assertTrue((missing / "spec.md").is_file())
        self.assertTrue((ambiguous / "spec.md").is_file())


class RevalidationTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name).resolve()
        (self.root / ".specify").mkdir()

    def add_spec(self, name, state="Ready", dependencies=()):
        feature = self.root / "specs" / name
        feature.mkdir(parents=True, exist_ok=True)
        declared = "**Depends on**:\n" + "".join(
            "- [Prerequisite](" + os.path.relpath(self.root / key / "spec.md", feature).replace(os.sep, "/")
            + ")\n" for key in dependencies
        ) if dependencies else ""
        (feature / "spec.md").write_text(
            f"# {name}\n\n**Status**: {state}\n{declared}\n## Requirements\n\nRequirement.\n", encoding="utf-8"
        )
        return feature

    def record(self, feature, operation, output):
        attempt = status.begin_attempt({"operation": operation})
        inputs = status.measure_inputs(
            self.root, {**attempt, "feature_dir": str(feature)}
        )
        measured = status.measure_output({
            **attempt, "feature_dir": str(feature),
            "feature_key": inputs["feature_key"], "content": output,
        })
        path = Path(measured["output_path"])
        path.write_text(output, encoding="utf-8", newline="")
        receipt = {
            **attempt,
            "feature_key": inputs["feature_key"],
            "consumed_inputs": inputs["consumed_inputs"],
            "expected_output_sha256": measured["expected_output_sha256"],
            "save_confirmation": {
                "attempt_id": attempt["attempt_id"], "output_path": str(path),
                "output_sha256": measured["expected_output_sha256"],
            },
        }
        self.assertEqual(
            status.publish_baseline(
                self.root, feature, operation, attempt["attempt_id"], receipt
            )["status"],
            "recorded",
        )

    def make_fresh(self, feature, tasks="- [ ] Work\n"):
        (feature / "tasks.md").write_text(tasks, encoding="utf-8")
        self.record(feature, "plan", "# Plan\n")
        self.record(feature, "tasks", "# Tasks\n" + tasks)
        attempt = status.begin_attempt({"operation": "analyze"})
        receipt = status.measure_inputs(self.root, {**attempt, "feature_dir": str(feature)})
        result = status.publish_analysis(
            self.root, feature, attempt["attempt_id"], {**receipt, "critical": 0, "high": 0},
        )
        self.assertEqual(result["status"], "recorded", result)

    def validate(self, *ids, root=None):
        root = root or self.root
        ids = ids or tuple(sorted(path.parent.relative_to(root).as_posix()
                                  for path in root.rglob("spec.md")))
        return {"specs": status.evaluate_status(root, {"spec_ids": list(ids)})}

    def test_inventory_ignores_literals_comments_and_quotes_and_flags_unterminated_regions(self):
        with tempfile.TemporaryDirectory() as directory:
            feature = Path(directory)
            tasks = feature / "tasks.md"
            tasks.write_text(
                "- [X] Real task\n"
                "  - [x] Nested task\n"
                "> - [ ] Quoted example\n"
                "```markdown\n- [ ] Fenced example\n```\n"
                "<!-- - [ ] Comment example -->\n",
                encoding="utf-8",
            )

            entries, verified = status._task_inventory(feature)

            self.assertTrue(verified)
            self.assertEqual(entries, [b"X", b"x"])
            tasks.write_text("- [X] Actual task\n<!-- unfinished\n- [ ] hidden\n", encoding="utf-8")
            self.assertEqual(status._task_inventory(feature), ([b"X"], False))

    def test_revalidation_demotes_reverse_order_dependency_chain_in_one_run(self):
        dependent = self.add_spec("001-dependent", dependencies=("specs/002-middle",))
        middle = self.add_spec("002-middle", dependencies=("specs/003-prerequisite",))
        prerequisite = self.add_spec("003-prerequisite")
        for feature in (dependent, middle, prerequisite):
            self.make_fresh(feature)
        (prerequisite / "plan.md").write_text("# Changed after generation\n", encoding="utf-8")

        result = self.validate()

        self.assertEqual(
            [(item["feature"], item["outcome"]) for item in result["specs"]],
            [
                ("specs/001-dependent", "corrected"),
                ("specs/002-middle", "corrected"),
                ("specs/003-prerequisite", "corrected"),
            ],
        )
        for feature in (dependent, middle, prerequisite):
            self.assertIn(b"**Status**: Draft", (feature / "spec.md").read_bytes())

    def test_failed_prerequisite_write_defers_dependents_and_recovers(self):
        dependent = self.add_spec("001-dependent", dependencies=("specs/002-prerequisite",))
        prerequisite = self.add_spec("002-prerequisite")
        for feature in (dependent, prerequisite):
            self.make_fresh(feature)
        (prerequisite / "plan.md").write_text("# Changed after generation\n", encoding="utf-8")
        original_replace = status.os.replace

        def fail_prerequisite(source, destination):
            if Path(destination) == prerequisite / "spec.md":
                raise OSError("injected write failure")
            return original_replace(source, destination)

        with mock.patch.object(status.os, "replace", fail_prerequisite):
            failed = self.validate(root=self.root)

        self.assertEqual(
            [(item["feature"], item["outcome"]) for item in failed["specs"]],
            [("specs/001-dependent", "inconclusive"), ("specs/002-prerequisite", "inconclusive")],
        )
        self.assertIn(b"**Status**: Ready", (dependent / "spec.md").read_bytes())
        self.assertIn(b"**Status**: Ready", (prerequisite / "spec.md").read_bytes())

        recovered = self.validate(root=self.root)

        self.assertTrue(all(item["outcome"] == "corrected" for item in recovered["specs"]))

    def test_confirmed_unnamed_prerequisite_failure_corrects_only_the_target(self):
        dependent = self.add_spec("001-target", dependencies=("specs/002-middle",))
        middle = self.add_spec("002-middle", dependencies=("specs/003-prerequisite",))
        prerequisite = self.add_spec("003-prerequisite")
        for feature in (dependent, middle, prerequisite):
            self.make_fresh(feature)
        plan = prerequisite / "plan.md"
        plan.write_bytes(b"# Stale\n")
        unnamed = {feature / "spec.md": (feature / "spec.md").read_bytes()
                   for feature in (middle, prerequisite)}

        result = self.validate("specs/001-target", "specs/099-missing", "specs/001-target")

        self.assertEqual(list(self.outcomes(result).items()), [
            ("specs/001-target", "corrected"), ("specs/099-missing", "inconclusive"),
        ])
        self.assertEqual(self.codes(result, "specs/001-target"), {"dependency_not_ready"})
        self.assertTrue(all(path.read_bytes() == before for path, before in unnamed.items()))

    def test_unnamed_prerequisite_drift_blocks_only_the_dependent_write(self):
        dependent = self.add_spec("001-target", dependencies=("specs/003-prerequisite",))
        independent = self.add_spec("002-independent")
        prerequisite = self.add_spec("003-prerequisite")
        for feature in (dependent, prerequisite):
            self.make_fresh(feature)
        plan = prerequisite / "plan.md"
        fresh = plan.read_bytes()
        plan.write_bytes(b"# Stale\n")
        original_guarded = status._guarded_status

        def restore_before_write(path, content, target, verify):
            if path == dependent / "spec.md":
                plan.write_bytes(fresh)
            return original_guarded(path, content, target, verify)

        with mock.patch.object(status, "_guarded_status", restore_before_write):
            result = self.validate("specs/001-target", "specs/002-independent")

        self.assertEqual(self.outcomes(result), {
            "specs/001-target": "inconclusive", "specs/002-independent": "corrected",
        })
        self.assertIn(b"**Status**: Ready", (dependent / "spec.md").read_bytes())
        self.assertIn(b"**Status**: Draft", (independent / "spec.md").read_bytes())

    def test_all_real_tasks_checked_completes_despite_example_checkboxes(self):
        feature = self.add_spec("001-example")
        self.make_fresh(
            feature,
            "- [X] Actual task\n> - [ ] Quoted example\n```\n- [ ] Fenced example\n```\n"
            "<!-- - [ ] Comment example -->\n",
        )

        result = self.validate()

        self.assertEqual(result["specs"][0]["outcome"], "corrected")
        self.assertEqual(result["specs"][0]["status"], "Completed")
        self.assertEqual(result["specs"][0]["reasons"], [{"rule": "P2", "code": "tasks_complete"}])

    def test_unverified_status_has_an_inconclusive_target_result(self):
        feature = self.add_spec("001-example", state="In Review")

        result = self.validate()

        self.assertEqual(self.outcomes(result), {"specs/001-example": "inconclusive"})
        self.assertEqual(self.codes(result, "specs/001-example"), {"status_unverified"})
        self.assertEqual((feature / "spec.md").read_text(encoding="utf-8").splitlines()[2],
                         "**Status**: In Review")

    def test_concurrent_readiness_input_change_prevents_guarded_demotion(self):
        feature = self.add_spec("001-example")
        self.make_fresh(feature)
        (feature / "plan.md").write_text("# Changed before evaluation\n", encoding="utf-8")
        original_guarded_status = status._guarded_status

        def change_tasks_before_write(path, content, target, verify=None):
            if path == feature / "spec.md":
                (feature / "tasks.md").write_text("- [ ] Changed during evaluation\n", encoding="utf-8")
            return original_guarded_status(path, content, target, verify)

        with mock.patch.object(status, "_guarded_status", change_tasks_before_write):
            result = self.validate()

        self.assertEqual(result["specs"][0]["outcome"], "inconclusive")
        self.assertIn("readiness_inputs_changed", self.codes(result, "specs/001-example"))
        self.assertIn(b"**Status**: Ready", (feature / "spec.md").read_bytes())

    def test_concurrent_freshness_record_change_prevents_guarded_demotion(self):
        feature = self.add_spec("001-example")
        self.make_fresh(feature)
        (feature / "plan.md").write_text("# Changed before evaluation\n", encoding="utf-8")
        record_path = status._record_path(self.root, feature, "plan")
        original_guarded_status = status._guarded_status

        def change_record_before_write(path, content, target, verify=None):
            if path == feature / "spec.md":
                record_path.write_bytes(b'{"version":2}')
            return original_guarded_status(path, content, target, verify)

        with mock.patch.object(status, "_guarded_status", change_record_before_write):
            result = self.validate()

        self.assertEqual(result["specs"][0]["outcome"], "inconclusive")
        self.assertIn("readiness_inputs_changed", self.codes(result, "specs/001-example"))
        self.assertIn(b"**Status**: Ready", (feature / "spec.md").read_bytes())

    def test_concurrent_plan_change_prevents_guarded_demotion(self):
        feature = self.add_spec("001-example")
        self.make_fresh(feature)
        (feature / "tasks.md").write_text("- [ ] Changed before evaluation\n", encoding="utf-8")
        original_guarded_status = status._guarded_status

        def change_plan_before_write(path, content, target, verify=None):
            if path == feature / "spec.md":
                (feature / "plan.md").write_text("# Concurrent plan edit\n", encoding="utf-8")
            return original_guarded_status(path, content, target, verify)

        with mock.patch.object(status, "_guarded_status", change_plan_before_write):
            result = self.validate()

        self.assertEqual(result["specs"][0]["outcome"], "inconclusive")
        self.assertIn("readiness_inputs_changed", self.codes(result, "specs/001-example"))
        self.assertIn(b"**Status**: Ready", (feature / "spec.md").read_bytes())

    def test_unreadable_case_alias_defers_dependency_demotion(self):
        dependent = self.add_spec(
            "001-dependent", dependencies=("specs/Feature",)
        )
        self.make_fresh(dependent)
        readable = self.add_spec("Feature", state="Completed")
        unreadable = self.add_spec("feature", state="Draft")
        if readable.resolve() == unreadable.resolve():
            self.skipTest("The filesystem is case-insensitive.")
        unreadable_spec = unreadable / "spec.md"
        original_read_bytes = Path.read_bytes

        def fail_alias(path):
            if path == unreadable_spec:
                raise PermissionError("injected unreadable alias")
            return original_read_bytes(path)

        with mock.patch.object(Path, "read_bytes", fail_alias):
            result = self.validate("specs/001-dependent")

        self.assertEqual(self.outcomes(result), {"specs/001-dependent": "inconclusive"})
        self.assertEqual(self.codes(result, "specs/001-dependent"), {"dependency_unverified"})
        self.assertIn(b"**Status**: Ready", (dependent / "spec.md").read_bytes())

    def test_unreadable_spec_without_ready_candidate_is_incomplete(self):
        feature = self.add_spec("001-example", state="Draft")
        spec_path = feature / "spec.md"
        original_read_bytes = Path.read_bytes

        def fail_spec_read(path):
            if path == spec_path:
                raise PermissionError("injected read failure")
            return original_read_bytes(path)

        with mock.patch.object(Path, "read_bytes", fail_spec_read):
            result = self.validate()

        self.assertEqual(self.outcomes(result), {"specs/001-example": "inconclusive"})
        self.assertEqual(self.codes(result, "specs/001-example"), {"spec_unreadable"})

    def test_verified_draft_is_unchanged_and_legacy_modes_are_rejected(self):
        feature = self.add_spec("001-example", state="Draft")
        result = self.validate()
        self.assertEqual(self.outcomes(result), {"specs/001-example": "unchanged"})
        for mode in ("revalidate", "report"):
            with self.subTest(mode=mode):
                completed = subprocess.run(
                    [sys.executable, str(SCRIPT), mode],
                    cwd=self.root, capture_output=True, text=True, check=False,
                )
                self.assertNotEqual(completed.returncode, 0)
                self.assertIn("invalid choice", completed.stderr)
        self.assertIn("**Status**: Draft", (feature / "spec.md").read_bytes().decode())

    def test_invalid_configuration_fails_before_status_writes(self):
        feature = self.add_spec("001-example", state="Ready")
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        (factory / "spec-locations.json").write_text(
            '{"additional_roots":["../outside"]}', encoding="utf-8"
        )

        result = self.validate("specs/001-example", "specs/002-missing", "specs/001-example")

        self.assertEqual(list(self.outcomes(result).items()), [
            ("specs/001-example", "inconclusive"), ("specs/002-missing", "inconclusive"),
        ])
        for identity in self.outcomes(result):
            self.assertEqual(self.codes(result, identity), {"invalid_spec_locations"})
        self.assertIn(b"**Status**: Ready", (feature / "spec.md").read_bytes())

    def test_discovery_gap_is_inconclusive_for_the_affected_target_only(self):
        self.add_spec("001-draft", state="Draft")
        factory = self.root / ".specify" / "factory"
        factory.mkdir()
        (factory / "spec-locations.json").write_text(
            '{"additional_roots":["product/features"]}', encoding="utf-8"
        )

        result = self.validate("product/features/missing", "specs/001-draft")

        self.assertEqual(self.outcomes(result), {
            "product/features/missing": "inconclusive", "specs/001-draft": "unchanged",
        })
        self.assertEqual(self.codes(result, "product/features/missing"), {"discovery_failed"})

    def configure_roots(self, *roots):
        factory = self.root / ".specify" / "factory"
        factory.mkdir(exist_ok=True)
        (factory / "spec-locations.json").write_text(
            json.dumps({"additional_roots": list(roots)}), encoding="utf-8"
        )

    def outcomes(self, result):
        return {item["feature"]: item["outcome"] for item in result["specs"]}

    def codes(self, result, feature):
        return {
            reason["code"] for item in result["specs"] if item["feature"] == feature
            for reason in item["reasons"]
        }

    def test_discovery_gap_hides_target_or_conflicting_identity_but_not_unrelated_results(self):
        hidden_target = self.add_spec(
            "001-hidden-target", dependencies=("product/features/002-target",)
        )
        conflicting = self.add_spec("002-conflicting", dependencies=("specs/003-resolved",))
        self.add_spec("003-resolved", state="Completed")
        unrelated_blocked = self.add_spec("004-unrelated", dependencies=("specs/005-draft",))
        self.add_spec("005-draft", state="Draft")
        unrelated_valid = self.add_spec("006-valid")
        for feature in (hidden_target, conflicting, unrelated_blocked, unrelated_valid):
            self.make_fresh(feature)
        self.configure_roots("product/features", "specs/003-resolved/nested")

        result = self.validate(*(
            feature.relative_to(self.root).as_posix()
            for feature in (hidden_target, conflicting, unrelated_blocked, unrelated_valid)
        ))

        self.assertEqual(self.outcomes(result), {
            "specs/001-hidden-target": "inconclusive",
            "specs/002-conflicting": "inconclusive",
            "specs/004-unrelated": "corrected",
            "specs/006-valid": "unchanged",
        })
        self.assertEqual(self.codes(result, "specs/001-hidden-target"), {"dependency_unverified"})
        self.assertEqual(self.codes(result, "specs/002-conflicting"), {"dependency_unverified"})
        self.assertEqual(self.codes(result, "specs/004-unrelated"), {"dependency_draft"})
        for feature in (hidden_target, conflicting, unrelated_valid):
            self.assertIn(b"**Status**: Ready", (feature / "spec.md").read_bytes())

    def test_explicit_target_works_without_selection_and_ignores_existing_selection(self):
        selected = self.add_spec("001-selected")
        other = self.add_spec("002-other")
        for feature in (selected, other):
            self.make_fresh(feature)
        (other / "tasks.md").unlink()
        baseline_root = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(baseline_root, ignore_errors=True))
        shutil.copytree(self.root, baseline_root, dirs_exist_ok=True)
        baseline = self.validate("specs/002-other", root=baseline_root)

        (self.root / ".specify" / "feature.json").write_text(
            json.dumps({"feature_directory": "specs/001-selected"}), encoding="utf-8"
        )
        with mock.patch.dict(os.environ, {"SPECIFY_FEATURE": "001-selected"}):
            result = self.validate("specs/002-other")

        self.assertEqual(result, baseline)
        self.assertEqual(self.outcomes(result), {"specs/002-other": "corrected"})
        self.assertIn(b"**Status**: Ready", (selected / "spec.md").read_bytes())

    def test_revalidation_applies_every_dependency_rule_across_configured_locations(self):
        features = {
            "001-missing": self.add_spec("001-missing", dependencies=("specs/099-absent",)),
            "002-self": self.add_spec("002-self", dependencies=("specs/002-self",)),
            "003-draft": self.add_spec("003-draft", dependencies=("specs/090-draft",)),
            "004-completed": self.add_spec("004-completed", dependencies=("specs/091-completed",)),
            "005-malformed": self.add_spec("005-malformed"),
            "006-transitive": self.add_spec("006-transitive", dependencies=("specs/007-middle",)),
            "007-middle": self.add_spec("007-middle", dependencies=("specs/090-draft",)),
            "008-stale": self.add_spec("008-stale"),
            "009-missing-artifact": self.add_spec("009-missing-artifact"),
            "010-unterminated": self.add_spec("010-unterminated"),
        }
        self.add_spec("090-draft", state="Draft")
        completed = self.add_spec("091-completed", state="Completed")
        (completed / "tasks.md").write_text("- [x] Done\n", encoding="utf-8")
        malformed = features["005-malformed"] / "spec.md"
        malformed.write_text(malformed.read_text(encoding="utf-8").replace(
            "**Status**: Ready\n", "**Status**: Ready\n**Depends on**: specs/090-draft\n"
        ), encoding="utf-8")
        custom = self.root / "product" / "features" / "custom"
        custom.mkdir(parents=True)
        (custom / "spec.md").write_text(
            "# custom\n\n**Status**: Ready\n**Depends on**:\n"
            "- [Completed](../../../specs/004-completed/spec.md)\n\n## Requirements\n",
            encoding="utf-8",
        )
        self.configure_roots("product/features")
        for feature in (*features.values(), custom):
            self.make_fresh(feature)
        self.make_fresh(features["010-unterminated"], "- [ ] Work\n```text\n- [ ] Example\n")
        stale = features["008-stale"] / "spec.md"
        stale.write_bytes(stale.read_bytes().replace(b"Requirement.", b"Changed requirement."))
        (features["009-missing-artifact"] / "tasks.md").unlink()
        before = (features["010-unterminated"] / "spec.md").read_bytes()

        result = self.validate("product/features/custom", *(f"specs/{name}" for name in features))

        self.assertEqual(self.outcomes(result), {
            "product/features/custom": "unchanged",
            "specs/001-missing": "corrected",
            "specs/002-self": "corrected",
            "specs/003-draft": "corrected",
            "specs/004-completed": "unchanged",
            "specs/005-malformed": "inconclusive",
            "specs/006-transitive": "corrected",
            "specs/007-middle": "corrected",
            "specs/008-stale": "corrected",
            "specs/009-missing-artifact": "corrected",
            "specs/010-unterminated": "inconclusive",
        })
        for feature, code in (
            ("specs/001-missing", "dependency_missing"), ("specs/002-self", "dependency_cycle"),
            ("specs/003-draft", "dependency_draft"),
            ("specs/005-malformed", "invalid_dependency_declaration"),
            ("specs/006-transitive", "dependency_draft"), ("specs/008-stale", "artifact_stale"),
            ("specs/009-missing-artifact", "artifact_missing"),
            ("specs/010-unterminated", "tasks_unverified"),
        ):
            self.assertIn(code, self.codes(result, feature), feature)
        self.assertEqual(self.codes(result, "specs/010-unterminated"),
                         {"tasks_unverified", "clarification_unverified"})
        self.assertEqual((features["010-unterminated"] / "spec.md").read_bytes(), before)

    def test_inconclusive_and_failed_prerequisites_defer_dependents_and_recover(self):
        unknown = self.add_spec("001-unknown")
        after_unknown = self.add_spec("002-after-unknown", dependencies=("specs/001-unknown",))
        unreadable = self.add_spec("003-unreadable")
        after_unreadable = self.add_spec(
            "004-after-unreadable", dependencies=("specs/003-unreadable",)
        )
        independent = self.add_spec("005-independent")
        for feature in (unknown, after_unknown, unreadable, after_unreadable, independent):
            self.make_fresh(feature)
        independent_spec = independent / "spec.md"
        independent_spec.write_bytes(
            independent_spec.read_bytes().replace(b"Requirement.", b"Changed requirement.")
        )
        unreadable_plan = unreadable / "plan.md"
        unreadable_baseline = status._record_path(self.root, unknown, "plan")
        original_read_bytes = Path.read_bytes

        def fail_plan(path):
            if path == unreadable_plan:
                raise PermissionError("injected artifact read failure")
            if path == unreadable_baseline:
                raise PermissionError("injected baseline read failure")
            return original_read_bytes(path)

        with mock.patch.object(Path, "read_bytes", fail_plan):
            failed = self.validate(root=self.root)

        self.assertEqual(self.outcomes(failed), {
            "specs/001-unknown": "inconclusive",
            "specs/002-after-unknown": "inconclusive",
            "specs/003-unreadable": "inconclusive",
            "specs/004-after-unreadable": "inconclusive",
            "specs/005-independent": "corrected",
        })
        self.assertEqual(self.codes(failed, "specs/001-unknown"), {"artifact_read_failed"})
        self.assertIn("artifact_read_failed", self.codes(failed, "specs/003-unreadable"))
        self.assertTrue(any(
            "injected artifact read failure" in message
            for item in failed["specs"] for message in item["diagnostics"]
        ))
        for feature in (unknown, after_unknown, unreadable, after_unreadable):
            self.assertIn(b"**Status**: Ready", (feature / "spec.md").read_bytes())

        recovered = self.validate(root=self.root)

        self.assertEqual(set(self.outcomes(recovered).values()), {"unchanged"})
        snapshot = {path: path.read_bytes() for path in self.root.rglob("*.md")}
        repeated = self.validate(root=self.root)
        self.assertEqual(repeated, recovered)
        self.assertEqual({path: path.read_bytes() for path in self.root.rglob("*.md")}, snapshot)

    def test_confirmed_missing_artifact_can_correct_despite_an_unreadable_other_artifact(self):
        feature = self.add_spec("001-target")
        self.make_fresh(feature)
        (feature / "tasks.md").unlink()
        read_bytes = Path.read_bytes

        def guarded_read(path):
            if path == feature / "plan.md":
                raise PermissionError("injected unreadable plan")
            return read_bytes(path)

        with mock.patch.object(Path, "read_bytes", guarded_read):
            result = self.validate("specs/001-target")

        self.assertEqual(self.outcomes(result), {"specs/001-target": "corrected"})
        self.assertIn("artifact_missing", self.codes(result, "specs/001-target"))
        self.assertIn("artifact_read_failed", self.codes(result, "specs/001-target"))


if __name__ == "__main__":
    unittest.main()

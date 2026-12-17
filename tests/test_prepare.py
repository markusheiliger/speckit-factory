"""Prepare helper and workflow tests. None of them need Copilot."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from graduate_harness import require_speckit

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "src" / "factory"
HELPER = EXTENSION / "workflows" / "prepare.py"
WORKFLOW = EXTENSION / "workflows" / "prepare.yml"
BUNDLED = EXTENSION / "github" / "workflows" / "speckit-sync.yml"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def wf(name: str) -> str:
    return f".github/workflows/{name}"


def env(**extra: str) -> dict:
    values = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", **extra}
    if "PREPARE_TEST_FAULT" not in extra:
        values.pop("PREPARE_TEST_FAULT", None)
    return values


class Project:
    """A disposable Spec Kit project plus a skill folder that mirrors the installed resources."""

    def __init__(self, bundle: dict[str, bytes] | None = None):
        self._tmp = tempfile.TemporaryDirectory(prefix="prepare test ")
        base = Path(self._tmp.name)
        self.root = base / "project"
        (self.root / ".specify").mkdir(parents=True)
        self.skill = base / "skill"
        (self.skill / "workflows").mkdir(parents=True)
        shutil.copy(HELPER, self.skill / "workflows" / "prepare.py")
        shutil.copy(WORKFLOW, self.skill / "workflows" / "prepare.yml")
        self.set_bundle(bundle or {"a.yml": b"a: 1\n", "b.yml": b"b: 1\n"})

    def close(self):
        self._tmp.cleanup()

    def set_bundle(self, bundle: dict[str, bytes]):
        source = self.skill / "github" / "workflows"
        shutil.rmtree(source, ignore_errors=True)
        source.mkdir(parents=True)
        for name, data in bundle.items():
            (source / name).write_bytes(data)

    def run(self, mode: str = "apply", **extra: str) -> tuple[int, dict | None, str]:
        proc = subprocess.run([sys.executable, str(self.skill / "workflows" / "prepare.py"), mode],
                              cwd=self.root, stdin=subprocess.DEVNULL, capture_output=True,
                              env=env(**extra), timeout=120)
        stdout = proc.stdout.decode("utf-8")
        return proc.returncode, json.loads(stdout) if stdout.strip() else None, proc.stderr.decode("utf-8")

    def apply(self, **extra: str) -> dict:
        code, report, stderr = self.run(**extra)
        if code != 0:
            raise AssertionError(f"apply failed ({code}): {stderr}")
        return report

    def actions(self, report: dict) -> dict[str, str]:
        return {entry["path"]: entry["action"] for entry in report["files"]}

    def dest(self, name: str) -> Path:
        return self.root / ".github" / "workflows" / name

    @property
    def state(self) -> Path:
        return self.root / ".specify" / "factory" / "prepare"

    def manifest(self) -> dict[str, str]:
        path = self.state / "manifest.json"
        return json.loads(path.read_text(encoding="utf-8"))["files"] if path.exists() else {}

    def write_manifest(self, files: dict[str, str]):
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "manifest.json").write_text(json.dumps({"version": 1, "files": files}), encoding="utf-8")

    def scratch(self) -> list[str]:
        folder = self.root / ".github" / "workflows"
        names = [p.name for p in folder.iterdir() if p.name.startswith(".prepare-")] if folder.exists() else []
        return names + ([] if not (self.state / "pending.json").exists() else ["pending.json"])

    def validate(self, report) -> tuple[int, str]:
        text = report if isinstance(report, str) else json.dumps(report)
        code, _, stderr = self.run("validate", PREPARE_REPORT=text)
        return code, stderr


class ProjectTestCase(unittest.TestCase):
    def project(self, bundle=None) -> Project:
        project = Project(bundle)
        self.addCleanup(project.close)
        return project


class FoundationTests(ProjectTestCase):
    def assert_fails_without_writes(self, project, message):
        code, report, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIsNone(report)
        self.assertIn(message, stderr)
        self.assertFalse((project.root / ".github").exists())

    def test_malformed_manifest_fails_before_workflow_writes(self):
        for text in ("{not json", '{"version": 2, "files": {}}', '{"version": 1, "files": {}, "extra": 1}',
                     '{"version": 1, "files": {".github/workflows/a.yml": "x"}}',
                     '{"version": 1, "files": {}, "files": {}}', "[]"):
            with self.subTest(text=text):
                project = self.project()
                project.state.mkdir(parents=True)
                (project.state / "manifest.json").write_text(text, encoding="utf-8")
                self.assert_fails_without_writes(project, "manifest")

    def test_unsafe_bundle_names_fail_before_workflow_writes(self):
        for name in ("bad name.yml", "con.yml", "notes.txt", ".hidden.yml"):
            with self.subTest(name=name):
                self.assert_fails_without_writes(self.project({"a.yml": b"a\n", name: b"x\n"}), "Bundled workflow")

    def test_case_insensitive_collision_fails(self):
        project = self.project({"a.yml": b"a\n"})
        project.write_manifest({wf("A.yml"): sha(b"a\n")})
        self.assert_fails_without_writes(project, "differ only by case")

    def test_requires_initialized_project_root(self):
        project = self.project()
        (project.root / ".specify").rmdir()
        code, _, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIn("initialized Spec Kit project", stderr)
        self.assertFalse((project.root / ".github").exists())

    def test_validate_accepts_only_well_formed_reports(self):
        project = self.project()
        good = {"files": [{"path": wf("a.yml"), "action": "installed", "reason": "Destination did not exist."},
                          {"path": wf("b.yml"), "action": "retired", "reason": "No longer bundled."}]}
        self.assertEqual(project.validate(good)[0], 0)
        entry = good["files"][0]
        bad = {
            "list": [entry],
            "empty": {"files": []},
            "missing reason": {"files": [{"path": entry["path"], "action": "installed"}]},
            "blank reason": {"files": [{**entry, "reason": "  "}]},
            "unknown action": {"files": [{**entry, "action": "deleted"}]},
            "duplicate path": {"files": [entry, entry]},
            "unsorted": {"files": list(reversed(good["files"]))},
            "outside workflows": {"files": [{**entry, "path": "README.md"}]},
            "extra key": {"files": good["files"], "x": 1},
        }
        for label, report in bad.items():
            with self.subTest(label=label):
                self.assertNotEqual(project.validate(report)[0], 0)
        self.assertNotEqual(project.validate("{not json")[0], 0)
        self.assertNotEqual(project.validate("NaN")[0], 0)


class InstallTests(ProjectTestCase):
    def test_first_run_installs_and_records_then_rerun_changes_nothing(self):
        bundle = {"a.yml": b"a: 1\n", "b.yaml": b"b: 1\r\n"}
        project = self.project(bundle)
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "installed", wf("b.yaml"): "installed"})
        for name, data in bundle.items():
            self.assertEqual(project.dest(name).read_bytes(), data)
        self.assertEqual(project.manifest(), {wf(name): sha(data) for name, data in bundle.items()})
        self.assertEqual(project.scratch(), [])

        tracked = [project.dest(name) for name in bundle] + [project.state / "manifest.json"]
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tracked}
        rerun = project.apply()
        self.assertEqual(set(project.actions(rerun).values()), {"unchanged"})
        self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tracked}, before)
        self.assertFalse((project.state / "pending.json").exists())

    def test_equivalent_inputs_produce_identical_reports_and_files(self):
        first, second = self.project(), self.project()
        self.assertEqual(json.dumps(first.apply()), json.dumps(second.apply()))
        self.assertEqual((first.state / "manifest.json").read_bytes(), (second.state / "manifest.json").read_bytes())

    def test_missing_managed_workflow_is_reinstalled(self):
        project = self.project()
        project.apply()
        project.dest("a.yml").unlink()
        report = project.apply()
        self.assertEqual(project.actions(report)[wf("a.yml")], "installed")
        self.assertEqual(project.dest("a.yml").read_bytes(), b"a: 1\n")

    @unittest.skipUnless(shutil.which("git"), "git is not on PATH")
    def test_run_changes_only_workflows_and_prepare_state(self):
        project = self.project()
        git = lambda *args: subprocess.run(["git", *args], cwd=project.root, capture_output=True,
                                           text=True, check=True).stdout
        git("init", "-q")
        (project.root / "README.md").write_text("x\n", encoding="utf-8")
        git("add", "README.md")
        git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "init")
        head, index = git("rev-parse", "HEAD"), git("ls-files", "--stage")
        project.apply()
        self.assertEqual(git("rev-parse", "HEAD"), head)
        self.assertEqual(git("ls-files", "--stage"), index)
        changed = {line[3:] for line in git("status", "--porcelain", "-uall").splitlines()}
        self.assertEqual(changed, {".github/workflows/a.yml", ".github/workflows/b.yml",
                                   ".specify/factory/prepare/manifest.json",
                                   ".specify/factory/prepare/prepare.lock"})


class UpgradeTests(ProjectTestCase):
    def test_mixed_upgrade_updates_only_unmodified_managed_files(self):
        project = self.project({"keep.yml": b"v1\n", "edit.yml": b"v1\n"})
        project.apply()
        project.dest("edit.yml").write_bytes(b"local edit\n")
        project.dest("mine.yml").parent.mkdir(exist_ok=True)
        project.dest("mine.yml").write_bytes(b"user owned\n")
        recorded = project.manifest()

        project.set_bundle({"keep.yml": b"v2\n", "edit.yml": b"v2\n", "mine.yml": b"v2\n"})
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("edit.yml"): "skipped-modified",
                                                   wf("keep.yml"): "upgraded",
                                                   wf("mine.yml"): "skipped-untracked"})
        self.assertEqual(project.dest("keep.yml").read_bytes(), b"v2\n")
        self.assertEqual(project.dest("edit.yml").read_bytes(), b"local edit\n")
        self.assertEqual(project.dest("mine.yml").read_bytes(), b"user owned\n")
        self.assertEqual(project.manifest(), {**recorded, wf("keep.yml"): sha(b"v2\n")})
        self.assertEqual(project.scratch(), [])

    def test_untracked_file_with_identical_bytes_is_not_adopted(self):
        project = self.project({"a.yml": b"same\n"})
        project.dest("a.yml").parent.mkdir(parents=True)
        project.dest("a.yml").write_bytes(b"same\n")
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "skipped-untracked"})
        self.assertEqual(project.manifest(), {})

    def test_non_regular_destinations_are_preserved(self):
        project = self.project({"a.yml": b"a\n", "b.yml": b"b\n"})
        project.apply()
        project.dest("a.yml").unlink()
        project.dest("a.yml").mkdir()
        project.set_bundle({"a.yml": b"a2\n", "b.yml": b"b\n", "c.yml": b"c\n"})
        project.dest("c.yml").mkdir()
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "skipped-modified", wf("b.yml"): "unchanged",
                                                   wf("c.yml"): "skipped-untracked"})
        self.assertTrue(project.dest("a.yml").is_dir())
        self.assertEqual(project.manifest()[wf("a.yml")], sha(b"a\n"))

    def test_linked_workflow_folder_is_rejected(self):
        project = self.project()
        target = project.root / "elsewhere"
        target.mkdir()
        (project.root / ".github").mkdir()
        try:
            os.symlink(target, project.root / ".github" / "workflows", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not available")
        code, _, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIn("real directory", stderr)
        self.assertEqual(list(target.iterdir()), [])


class RetireAndRecoveryTests(ProjectTestCase):
    def test_retired_workflows_are_reported_and_left_alone(self):
        project = self.project({"a.yml": b"a\n", "b.yml": b"b\n", "c.yml": b"c\n"})
        project.apply()
        project.dest("c.yml").unlink()
        recorded = project.manifest()
        project.set_bundle({"a.yml": b"a\n"})
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "unchanged", wf("b.yml"): "retired",
                                                   wf("c.yml"): "retired"})
        self.assertTrue(project.dest("b.yml").is_file())
        self.assertFalse(project.dest("c.yml").exists())
        self.assertEqual(project.manifest(), recorded)

    def test_failure_before_publication_is_discarded_and_retried(self):
        project = self.project()
        code, report, _ = project.run(PREPARE_TEST_FAULT="before-publish:b.yml")
        self.assertNotEqual(code, 0)
        self.assertIsNone(report)
        self.assertEqual(project.manifest(), {wf("a.yml"): sha(b"a: 1\n")})
        self.assertFalse(project.dest("b.yml").exists())
        self.assertTrue((project.state / "pending.json").exists())

        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "unchanged", wf("b.yml"): "installed"})
        self.assertEqual(project.scratch(), [])

    def test_interrupted_install_is_recognized_without_rewriting(self):
        project = self.project()
        code, _, _ = project.run(PREPARE_TEST_FAULT="after-publish:a.yml")
        self.assertNotEqual(code, 0)
        self.assertTrue(project.dest("a.yml").is_file())
        self.assertEqual(project.manifest(), {})
        published = project.dest("a.yml").stat().st_mtime_ns

        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "unchanged", wf("b.yml"): "installed"})
        self.assertEqual(project.dest("a.yml").stat().st_mtime_ns, published)
        self.assertEqual(project.manifest()[wf("a.yml")], sha(b"a: 1\n"))
        self.assertEqual(project.scratch(), [])

    def test_interrupted_upgrade_is_recognized(self):
        project = self.project({"a.yml": b"v1\n"})
        project.apply()
        project.set_bundle({"a.yml": b"v2\n"})
        self.assertNotEqual(project.run(PREPARE_TEST_FAULT="after-publish:a.yml")[0], 0)
        self.assertEqual(project.dest("a.yml").read_bytes(), b"v2\n")
        self.assertEqual(project.actions(project.apply()), {wf("a.yml"): "unchanged"})
        self.assertEqual(project.manifest(), {wf("a.yml"): sha(b"v2\n")})

    def test_replaced_file_with_same_bytes_is_not_adopted_after_interruption(self):
        project = self.project({"a.yml": b"a\n"})
        self.assertNotEqual(project.run(PREPARE_TEST_FAULT="after-publish:a.yml")[0], 0)
        project.dest("a.yml").unlink()
        project.dest("a.yml").write_bytes(b"a\n")
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "skipped-untracked"})
        self.assertEqual(project.manifest(), {})
        self.assertEqual(project.scratch(), [])

    def test_malformed_pending_record_fails_closed(self):
        project = self.project()
        project.state.mkdir(parents=True)
        (project.state / "pending.json").write_text('{"version": 1, "path": "../x"}', encoding="utf-8")
        code, report, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIsNone(report)
        self.assertIn("interrupted-run record", stderr)
        self.assertFalse((project.root / ".github").exists())

    def test_unsupported_hard_links_fail_explicitly(self):
        project = self.project({"a.yml": b"a\n"})
        code, report, stderr = project.run(PREPARE_TEST_FAULT="link-error:a.yml")
        self.assertNotEqual(code, 0)
        self.assertIsNone(report)
        self.assertIn("hard links", stderr)
        self.assertFalse(project.dest("a.yml").exists())
        self.assertEqual(project.scratch(), [])

    def test_concurrent_run_is_refused(self):
        project = self.project()
        project.state.mkdir(parents=True)
        fd = os.open(project.state / "prepare.lock", os.O_RDWR | os.O_CREAT)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            code, _, stderr = project.run()
        finally:
            os.close(fd)
        self.assertNotEqual(code, 0)
        self.assertIn("Another Prepare run", stderr)
        self.assertFalse((project.root / ".github").exists())


class WorkflowRunTests(ProjectTestCase):
    """Runs the shipped prepare.yml with the real Spec Kit CLI (skipped when unavailable)."""

    def run_workflow(self, project: Project) -> tuple[dict, dict]:
        executable = require_speckit(self)
        proc = subprocess.run([executable, "workflow", "run", str(project.skill / "workflows" / "prepare.yml"),
                               "--json"], cwd=project.root, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=env(), timeout=600)
        result = json.loads(proc.stdout)
        state = json.loads((project.root / ".specify" / "workflows" / "runs" / result["run_id"] /
                            "state.json").read_text(encoding="utf-8"))
        return result, state

    def test_shell_only_run_installs_and_records_outcome(self):
        project = self.project({"speckit-sync.yml": BUNDLED.read_bytes()})
        result, state = self.run_workflow(project)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["step_results"]["validate"]["status"], "completed")
        self.assertEqual(state["step_results"]["apply"]["output"]["data"]["files"],
                         [{"path": wf("speckit-sync.yml"), "action": "installed",
                           "reason": "Destination did not exist."}])
        self.assertEqual(project.dest("speckit-sync.yml").read_bytes(), BUNDLED.read_bytes())

    def test_invalid_report_fails_the_run(self):
        project = self.project()
        workflows = project.skill / "workflows"
        os.replace(workflows / "prepare.py", workflows / "real_prepare.py")
        (workflows / "prepare.py").write_text(
            "import os, runpy, sys\n"
            "if sys.argv[1] == 'apply':\n    print('[]')\n"
            "else:\n    runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "
            "'real_prepare.py'), run_name='__main__')\n", encoding="utf-8")
        result, state = self.run_workflow(project)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(state["step_results"]["validate"]["status"], "failed")


if __name__ == "__main__":
    unittest.main()

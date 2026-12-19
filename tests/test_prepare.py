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

import python_candidates
from graduate_harness import require_speckit
from python_candidates import make_venv

AUTO = object()

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "src" / "factory"
HELPER = EXTENSION / "workflows" / "prepare.py"
WORKFLOW = EXTENSION / "workflows" / "prepare.yml"
BUNDLE = {p.relative_to(EXTENSION / "github" / "workflows").as_posix(): p.read_bytes()
          for p in sorted((EXTENSION / "github" / "workflows").rglob("*")) if p.is_file()}
UNCHANGED = "Managed file already matches the bundled content."
FORCE_REASONS = {
    "overwritten": "Managed file was changed locally; replaced with the bundled content because force was used.",
    "realigned": "Managed file was changed locally to match the bundled content; record updated.",
    "modified": "Managed file was changed locally; left unchanged.",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def wf(name: str) -> str:
    return f".github/workflows/{name}"


def env(**extra: str) -> dict:
    values = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", **extra}
    for key in ("PREPARE_TEST_FAULT", "PREPARE_FORCE", *python_candidates.OVERRIDES):
        if key not in extra:
            values.pop(key, None)
    return values


def force_env(force) -> dict:
    """PREPARE_FORCE for a run: None leaves it unset, a bool becomes true/false, a string is passed as is."""
    if force is None:
        return {}
    return {"PREPARE_FORCE": ("true" if force else "false") if isinstance(force, bool) else force}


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
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            (source / name).write_bytes(data)

    def run(self, mode: str = "apply", force=None, **extra: str) -> tuple[int, dict | None, str]:
        proc = subprocess.run([sys.executable, str(self.skill / "workflows" / "prepare.py"), mode],
                              cwd=self.root, stdin=subprocess.DEVNULL, capture_output=True,
                              env=env(**force_env(force), **extra), timeout=120)
        stdout = proc.stdout.decode("utf-8")
        return proc.returncode, json.loads(stdout) if stdout.strip() else None, proc.stderr.decode("utf-8")

    def apply(self, force=None, **extra: str) -> dict:
        code, report, stderr = self.run(force=force, **extra)
        if code != 0:
            raise AssertionError(f"apply failed ({code}): {stderr}")
        return report

    def actions(self, report: dict) -> dict[str, str]:
        return {entry["path"]: entry["action"] for entry in report["files"]}

    def results(self, report: dict) -> dict[str, tuple[str, str]]:
        return {entry["path"]: (entry["action"], entry["reason"]) for entry in report["files"]}

    def snapshot(self) -> tuple[dict, dict]:
        """Every entry under .github/workflows (bytes, 'dir' or link target) and the manifest."""
        folder = self.root / ".github" / "workflows"
        entries = {}
        for path in sorted(folder.iterdir()) if folder.exists() else []:
            if path.is_symlink():
                entries[path.name] = ("link", os.readlink(path))
            elif path.is_dir():
                entries[path.name] = ("dir",)
            else:
                entries[path.name] = ("file", path.read_bytes())
        return entries, self.manifest()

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

    def validate(self, report, force=None) -> tuple[int, str]:
        text = report if isinstance(report, str) else json.dumps(report)
        code, _, stderr = self.run("validate", force=force, PREPARE_REPORT=text)
        return code, stderr

    def hold_lock(self):
        """Hold prepare.lock the way a concurrent run would; returns the open descriptor."""
        self.state.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.state / "prepare.lock", os.O_RDWR | os.O_CREAT)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd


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
        good = {"force": False,
                "files": [{"path": wf("a.yml"), "action": "installed", "reason": "Destination did not exist."},
                          {"path": wf("b.yml"), "action": "retired", "reason": "No longer bundled."}]}
        self.assertEqual(project.validate(good)[0], 0)
        self.assertEqual(project.validate(good, force=False)[0], 0)
        entry = good["files"][0]
        overwritten = {**entry, "action": "overwritten"}
        self.assertEqual(project.validate({"force": True, "files": [overwritten]}, force=True)[0], 0)
        bad = {
            "list": ([entry], None),
            "empty": ({"force": False, "files": []}, None),
            "missing reason": ({"force": False, "files": [{"path": entry["path"], "action": "installed"}]}, None),
            "blank reason": ({"force": False, "files": [{**entry, "reason": "  "}]}, None),
            "unknown action": ({"force": False, "files": [{**entry, "action": "deleted"}]}, None),
            "duplicate path": ({"force": False, "files": [entry, entry]}, None),
            "unsorted": ({"force": False, "files": list(reversed(good["files"]))}, None),
            "outside workflows": ({"force": False, "files": [{**entry, "path": "README.md"}]}, None),
            "extra key": ({**good, "x": 1}, None),
            "no force": ({"files": good["files"]}, None),
            "string force": ({**good, "force": "false"}, None),
            "number force": ({**good, "force": 0}, None),
            "force differs from run": ({**good, "force": True}, False),
            "force differs from unset run": ({**good, "force": True}, None),
            "report false, run forced": (good, True),
            "overwritten without force": ({"force": False, "files": [overwritten]}, False),
        }
        for label, (report, force) in bad.items():
            with self.subTest(label=label):
                self.assertNotEqual(project.validate(report, force=force)[0], 0)
        self.assertNotEqual(project.validate("{not json")[0], 0)
        self.assertNotEqual(project.validate("NaN")[0], 0)

    def test_invalid_force_value_fails_before_any_state_is_touched(self):
        report = {"force": False, "files": [{"path": wf("a.yml"), "action": "installed", "reason": "x"}]}
        for value in ("True", "TRUE", "yes", "1", "", "force"):
            with self.subTest(value=value):
                project = self.project()
                code, output, stderr = project.run(force=value)
                self.assertEqual(code, 1)
                self.assertIsNone(output)
                self.assertIn("PREPARE_FORCE must be 'true' or 'false'", stderr)
                self.assertFalse((project.root / ".github").exists())
                self.assertFalse((project.root / ".specify" / "factory").exists())
                code, stderr = project.validate(report, force=value)
                self.assertEqual(code, 1)
                self.assertIn("PREPARE_FORCE must be 'true' or 'false'", stderr)

    def test_report_states_force_mode(self):
        for force, expected in ((None, False), (False, False), (True, True)):
            with self.subTest(force=force):
                report = self.project().apply(force=force)
                self.assertEqual(list(report), ["force", "files"])
                self.assertIs(report["force"], expected)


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


class ForceResetTests(ProjectTestCase):
    """Decision table rows 5 and 6: a managed file changed since Prepare wrote it."""

    def test_changed_managed_file_is_kept_without_force_and_overwritten_with_force(self):
        project = self.project({"a.yml": b"a: 1\n", "b.yml": b"b: 1\n"})
        project.apply()
        project.dest("a.yml").write_bytes(b"local edit\n")

        kept = project.apply()
        self.assertEqual(project.results(kept)[wf("a.yml")], ("skipped-modified", FORCE_REASONS["modified"]))
        self.assertEqual(project.dest("a.yml").read_bytes(), b"local edit\n")
        self.assertEqual(project.manifest()[wf("a.yml")], sha(b"a: 1\n"))

        forced = project.apply(force=True)
        self.assertIs(forced["force"], True)
        self.assertEqual(project.results(forced), {
            wf("a.yml"): ("overwritten", FORCE_REASONS["overwritten"]),
            wf("b.yml"): ("unchanged", "Managed file already matches the bundled content.")})
        self.assertEqual(project.dest("a.yml").read_bytes(), b"a: 1\n")
        self.assertEqual(project.manifest(), {wf("a.yml"): sha(b"a: 1\n"), wf("b.yml"): sha(b"b: 1\n")})
        self.assertEqual(project.scratch(), [])

        after = project.apply()
        self.assertEqual(set(project.actions(after).values()), {"unchanged"})

    def test_several_changed_files_are_each_overwritten_and_listed(self):
        bundle = {"a.yml": b"a: 1\n", "b.yml": b"b: 1\n", "c.yml": b"c: 1\n"}
        project = self.project(bundle)
        project.apply()
        project.dest("a.yml").write_bytes(b"edit a\n")
        project.dest("c.yml").write_bytes(b"edit c\n")
        project.set_bundle({name: data + b"# v2\n" for name, data in bundle.items()})
        report = project.apply(force=True)
        self.assertEqual(project.actions(report), {wf("a.yml"): "overwritten", wf("b.yml"): "upgraded",
                                                   wf("c.yml"): "overwritten"})
        for name, data in bundle.items():
            self.assertEqual(project.dest(name).read_bytes(), data + b"# v2\n")
        self.assertEqual(project.manifest(), {wf(name): sha(data + b"# v2\n") for name, data in bundle.items()})
        self.assertEqual(set(project.actions(project.apply()).values()), {"unchanged"})

    def test_changed_file_that_now_matches_the_bundle_is_realigned_without_a_write(self):
        project = self.project({"a.yml": b"v1\n"})
        project.apply()
        project.set_bundle({"a.yml": b"v2\n"})
        project.dest("a.yml").write_bytes(b"v2\n")
        stat_before = project.dest("a.yml").stat()

        kept = project.apply()
        self.assertEqual(project.results(kept), {wf("a.yml"): ("skipped-modified", FORCE_REASONS["modified"])})
        self.assertEqual(project.manifest(), {wf("a.yml"): sha(b"v1\n")})

        forced = project.apply(force=True)
        self.assertEqual(project.results(forced), {wf("a.yml"): ("unchanged", FORCE_REASONS["realigned"])})
        self.assertEqual(project.manifest(), {wf("a.yml"): sha(b"v2\n")})
        stat_after = project.dest("a.yml").stat()
        self.assertEqual(project.dest("a.yml").read_bytes(), b"v2\n")
        self.assertEqual(stat_after.st_mtime_ns, stat_before.st_mtime_ns)
        if os.name != "nt":
            self.assertEqual(stat_after.st_ino, stat_before.st_ino)
        self.assertEqual(project.results(project.apply()),
                         {wf("a.yml"): ("unchanged", "Managed file already matches the bundled content.")})


class ForceProtectionTests(ProjectTestCase):
    """Every other decision table row and both race outcomes are identical with force off and on."""

    def assert_same_in_both_modes(self, setup, expected: dict[str, str], **extra: str):
        outcomes = {}
        for force in (False, True):
            project = self.project({"a.yml": b"a: 1\n"})
            setup(project)
            report = project.apply(force=force, **extra)
            self.assertEqual(project.actions(report), expected, f"force={force}")
            self.assertEqual(project.scratch(), [])
            outcomes[force] = (project.results(report), project.snapshot())
        self.assertEqual(outcomes[False], outcomes[True])

    def test_untracked_files_are_never_overwritten_or_adopted(self):
        for content in (b"user owned\n", b"a: 1\n"):
            with self.subTest(content=content):
                def setup(project, content=content):
                    project.dest("a.yml").parent.mkdir(parents=True)
                    project.dest("a.yml").write_bytes(content)
                self.assert_same_in_both_modes(setup, {wf("a.yml"): "skipped-untracked"})

    def test_recorded_folder_is_never_overwritten(self):
        def setup(project):
            project.apply()
            project.dest("a.yml").unlink()
            project.dest("a.yml").mkdir()
        self.assert_same_in_both_modes(setup, {wf("a.yml"): "skipped-modified"})

    def test_recorded_symbolic_link_is_never_overwritten(self):
        probe = self.project()
        try:
            os.symlink(probe.root / "x", probe.root / "probe-link")
        except (OSError, NotImplementedError):
            self.skipTest("creating symbolic links is not permitted on this machine")

        def setup(project):
            project.apply()
            (project.root / "target.yml").write_bytes(b"elsewhere\n")
            project.dest("a.yml").unlink()
            os.symlink(os.path.join("..", "..", "target.yml"), project.dest("a.yml"))
        self.assert_same_in_both_modes(setup, {wf("a.yml"): "skipped-modified"})

    def test_retired_file_is_neither_deleted_nor_recreated(self):
        def setup(project):
            project.set_bundle({"a.yml": b"a: 1\n", "old.yml": b"old\n", "gone.yml": b"gone\n"})
            project.apply()
            project.dest("old.yml").write_bytes(b"edited\n")
            project.dest("gone.yml").unlink()
            project.set_bundle({"a.yml": b"a: 1\n"})
        self.assert_same_in_both_modes(setup, {wf("a.yml"): "unchanged", wf("gone.yml"): "retired",
                                               wf("old.yml"): "retired"})

    def test_missing_destinations_are_installed_or_reinstalled(self):
        def setup(project):
            project.set_bundle({"a.yml": b"a: 1\n", "b.yml": b"b: 1\n"})
            project.apply()
            project.dest("a.yml").unlink()
            project.set_bundle({"a.yml": b"a: 1\n", "b.yml": b"b: 1\n", "c.yml": b"c: 1\n"})
        self.assert_same_in_both_modes(setup, {wf("a.yml"): "installed", wf("b.yml"): "unchanged",
                                               wf("c.yml"): "installed"})
        project = self.project({"a.yml": b"a: 1\n"})
        project.apply()
        project.dest("a.yml").unlink()
        self.assertEqual(project.results(project.apply(force=True))[wf("a.yml")][1],
                         "Managed destination was missing.")

    def test_unmodified_files_are_kept_or_upgraded(self):
        def setup(project):
            project.set_bundle({"a.yml": b"a: 1\n", "b.yml": b"b: 1\n"})
            project.apply()
            project.set_bundle({"a.yml": b"a: 1\n", "b.yml": b"b: 2\n"})
        self.assert_same_in_both_modes(setup, {wf("a.yml"): "unchanged", wf("b.yml"): "upgraded"})

    def test_destination_appearing_before_an_install_is_kept(self):
        self.assert_same_in_both_modes(lambda project: None, {wf("a.yml"): "skipped-untracked"},
                                       PREPARE_TEST_FAULT="race:a.yml")
        project = self.project({"a.yml": b"a: 1\n"})
        report = project.apply(force=True, PREPARE_TEST_FAULT="race:a.yml")
        self.assertEqual(project.results(report)[wf("a.yml")][1],
                         "Destination appeared during the run; left unchanged.")
        self.assertEqual(project.dest("a.yml").read_bytes(), b"#")
        self.assertEqual(project.manifest(), {})

    def test_change_before_an_upgrade_is_kept(self):
        def setup(project):
            project.apply()
            project.set_bundle({"a.yml": b"a: 2\n"})
        self.assert_same_in_both_modes(setup, {wf("a.yml"): "skipped-modified"}, PREPARE_TEST_FAULT="race:a.yml")

    def test_change_before_a_forced_overwrite_is_kept(self):
        project = self.project({"a.yml": b"a: 1\n"})
        project.apply()
        project.dest("a.yml").write_bytes(b"local edit\n")
        report = project.apply(force=True, PREPARE_TEST_FAULT="race:a.yml")
        self.assertEqual(project.results(report),
                         {wf("a.yml"): ("skipped-modified", "Managed file changed during the run; left unchanged.")})
        self.assertEqual(project.dest("a.yml").read_bytes(), b"local edit\n#")
        self.assertEqual(project.manifest(), {wf("a.yml"): sha(b"a: 1\n")})
        self.assertEqual(project.scratch(), [])


class ForceRecoveryTests(ProjectTestCase):
    """An interrupted forced overwrite recovers like any other run; state guards still apply."""

    def changed(self) -> Project:
        project = self.project({"a.yml": b"a: 1\n"})
        project.apply()
        project.dest("a.yml").write_bytes(b"local edit\n")
        return project

    def test_interruption_after_publication_is_recorded_on_the_next_run(self):
        project = self.changed()
        self.assertEqual(project.run(force=True, PREPARE_TEST_FAULT="after-publish:a.yml")[0], 70)
        self.assertEqual(project.dest("a.yml").read_bytes(), b"a: 1\n")
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("a.yml"): "unchanged"})
        self.assertEqual(project.manifest(), {wf("a.yml"): sha(b"a: 1\n")})
        self.assertEqual(project.scratch(), [])

    def test_interruption_before_publication_keeps_the_local_changes(self):
        project = self.changed()
        self.assertEqual(project.run(force=True, PREPARE_TEST_FAULT="before-publish:a.yml")[0], 70)
        self.assertEqual(project.dest("a.yml").read_bytes(), b"local edit\n")
        self.assertTrue((project.state / "pending.json").exists())
        self.assertEqual(project.actions(project.apply()), {wf("a.yml"): "skipped-modified"})
        self.assertEqual(project.scratch(), [])
        self.assertEqual(project.dest("a.yml").read_bytes(), b"local edit\n")
        self.assertEqual(project.actions(project.apply(force=True)), {wf("a.yml"): "overwritten"})
        self.assertEqual(project.dest("a.yml").read_bytes(), b"a: 1\n")
        self.assertEqual(project.scratch(), [])

    def test_link_failure_during_a_forced_overwrite_fails_explicitly(self):
        project = self.changed()
        code, report, stderr = project.run(force=True, PREPARE_TEST_FAULT="link-error:a.yml")
        self.assertEqual(code, 1)
        self.assertIsNone(report)
        self.assertIn("hard links", stderr)
        self.assertEqual(project.dest("a.yml").read_bytes(), b"local edit\n")
        self.assertEqual(project.scratch(), [])
        self.assertEqual(project.actions(project.apply(force=True)), {wf("a.yml"): "overwritten"})
        self.assertEqual(project.scratch(), [])

    def test_malformed_manifest_stops_a_forced_run_before_any_write(self):
        project = self.changed()
        (project.state / "manifest.json").write_text("{not json", encoding="utf-8")
        files = project.dest("a.yml").read_bytes()
        code, report, stderr = project.run(force=True)
        self.assertEqual(code, 1)
        self.assertIsNone(report)
        self.assertIn("manifest", stderr)
        self.assertEqual(project.dest("a.yml").read_bytes(), files)
        self.assertEqual((project.state / "manifest.json").read_text(encoding="utf-8"), "{not json")
        self.assertFalse((project.state / "pending.json").exists())

    def test_held_lock_refuses_a_forced_run(self):
        project = self.changed()
        before = project.snapshot()
        fd = project.hold_lock()
        try:
            code, report, stderr = project.run(force=True)
        finally:
            os.close(fd)
        self.assertEqual(code, 1)
        self.assertIsNone(report)
        self.assertIn("Another Prepare run", stderr)
        self.assertEqual(project.snapshot(), before)


PLACEHOLDER = (b"# Placeholder installed by Spec Kit Factory's /speckit-factory-prepare.\n"
               b"# It only runs when started manually and performs no synchronization or deployment.\n"
               b"name: Spec Kit sync\n\non:\n  workflow_dispatch:\n\npermissions: {}\n\njobs:\n"
               b"  placeholder:\n    name: Placeholder\n    runs-on: ubuntu-latest\n    steps:\n"
               b"      - name: Report placeholder\n"
               b"        run: echo \"Spec Kit sync is a placeholder. No synchronization or deployment is performed.\"\n")
UNIT = {"s.yml": b"workflow: 2\n", "s/README.md": b"# s\n", "s/a.py": b"a = 1\n", "s/b.py": b"b = 1\n"}


def blocked(path: str, why: str) -> str:
    return f"Not written because {path} {why}; left unchanged."


class WorkflowUnitTests(ProjectTestCase):
    """A workflow and its same-named folder are installed, upgraded or kept as one unit."""

    def installed(self, bundle=None) -> Project:
        project = self.project(bundle or UNIT)
        project.apply()
        return project

    def test_folder_files_are_installed_with_the_workflow(self):
        project = self.project(UNIT)
        report = project.apply()
        self.assertEqual(project.actions(report), {wf(k): "installed" for k in UNIT})
        for key, data in UNIT.items():
            self.assertEqual(project.dest(key).read_bytes(), data)
        self.assertEqual(project.manifest(), {wf(k): sha(v) for k, v in UNIT.items()})
        self.assertEqual(project.validate(report)[0], 0)
        self.assertEqual(set(project.actions(project.apply()).values()), {"unchanged"})

    def test_invalid_bundles_fail_before_any_write(self):
        cases = {
            "nested folder": {**UNIT, "s/deep/x.py": b"x\n"},
            "orphan folder": {"t.yml": b"t\n", "s/a.py": b"a\n"},
            "bad name": {**UNIT, "s/bad name.py": b"x\n"},
            "reserved name": {**UNIT, "s/con.py": b"x\n"},
            "folder with bad name": {"x.yml": b"x\n", ".x/a.py": b"a\n"},
        }
        for label, bundle in cases.items():
            with self.subTest(label=label):
                project = self.project(bundle)
                code, report, stderr = project.run()
                self.assertNotEqual(code, 0)
                self.assertIsNone(report)
                self.assertIn("the extension package is invalid", stderr)
                self.assertFalse((project.root / ".github").exists())
        project = self.project({"s.yml": b"s\n"})
        (project.skill / "github" / "workflows" / "s").mkdir()
        code, _, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIn("is empty; the extension package is invalid", stderr)

    def test_linked_bundle_entry_is_invalid(self):
        project = self.project({"s.yml": b"s\n"})
        target = project.skill / "elsewhere"
        target.mkdir()
        (target / "a.py").write_bytes(b"a\n")
        try:
            os.symlink(target, project.skill / "github" / "workflows" / "s", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not available")
        code, _, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIn("the extension package is invalid", stderr)

    def test_folder_path_that_is_a_file_stops_prepare(self):
        project = self.project(UNIT)
        project.dest("s").parent.mkdir(parents=True)
        project.dest("s").write_bytes(b"not a folder\n")
        code, report, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIsNone(report)
        self.assertIn(".github/workflows/s must be a real directory", stderr)
        self.assertEqual(project.manifest(), {})

    def test_case_collision_covers_folder_files(self):
        project = self.project(UNIT)
        project.write_manifest({wf("s/A.py"): sha(b"a = 1\n")})
        code, _, stderr = project.run()
        self.assertNotEqual(code, 0)
        self.assertIn("differ only by case", stderr)

    def test_unmodified_placeholder_is_upgraded_and_folder_installed(self):
        project = self.installed({"s.yml": PLACEHOLDER})
        project.set_bundle(UNIT)
        report = project.apply()
        self.assertEqual(project.actions(report), {wf("s.yml"): "upgraded", wf("s/README.md"): "installed",
                                                   wf("s/a.py"): "installed", wf("s/b.py"): "installed"})
        self.assertEqual(project.manifest(), {wf(k): sha(v) for k, v in UNIT.items()})

    def test_edited_placeholder_blocks_the_whole_unit(self):
        project = self.installed({"s.yml": PLACEHOLDER})
        project.dest("s.yml").write_bytes(b"local edit\n")
        recorded = project.manifest()
        project.set_bundle(UNIT)
        results = project.results(project.apply())
        self.assertEqual(results[wf("s.yml")], ("skipped-modified", FORCE_REASONS["modified"]))
        for key in ("s/README.md", "s/a.py", "s/b.py"):
            self.assertEqual(results[wf(key)], ("skipped-modified", blocked(wf("s.yml"), "was changed locally")))
        self.assertFalse(project.dest("s").exists())
        self.assertEqual(project.manifest(), recorded)

    def test_edited_helper_blocks_the_unit_and_force_restores_it(self):
        project = self.installed()
        project.dest("s/a.py").write_bytes(b"edited\n")
        project.set_bundle({**UNIT, "s.yml": b"workflow: 3\n", "s/b.py": b"b = 2\n"})
        results = project.results(project.apply())
        self.assertEqual(results[wf("s/a.py")], ("skipped-modified", FORCE_REASONS["modified"]))
        why = blocked(wf("s/a.py"), "was changed locally")
        self.assertEqual(results[wf("s.yml")], ("skipped-modified", why))
        self.assertEqual(results[wf("s/b.py")], ("skipped-modified", why))
        self.assertEqual(results[wf("s/README.md")][0], "unchanged")
        self.assertEqual(project.dest("s.yml").read_bytes(), b"workflow: 2\n")
        self.assertEqual(project.dest("s/b.py").read_bytes(), b"b = 1\n")

        forced = project.actions(project.apply(force=True))
        self.assertEqual(forced, {wf("s.yml"): "upgraded", wf("s/README.md"): "unchanged",
                                  wf("s/a.py"): "overwritten", wf("s/b.py"): "upgraded"})
        self.assertEqual(project.dest("s/a.py").read_bytes(), b"a = 1\n")
        self.assertEqual(project.dest("s/b.py").read_bytes(), b"b = 2\n")

    def test_hand_written_folder_file_blocks_the_unit_even_with_force(self):
        project = self.installed({"s.yml": PLACEHOLDER})
        project.dest("s/README.md").parent.mkdir()
        project.dest("s/README.md").write_bytes(b"mine\n")
        project.set_bundle(UNIT)
        for force in (False, True):
            with self.subTest(force=force):
                results = project.results(project.apply(force=force))
                self.assertEqual(results[wf("s/README.md")][0], "skipped-untracked")
                why = blocked(wf("s/README.md"), "exists but was not installed by Prepare")
                for key in ("s.yml", "s/a.py", "s/b.py"):
                    self.assertEqual(results[wf(key)], ("skipped-untracked", why))
                self.assertEqual(project.dest("s.yml").read_bytes(), PLACEHOLDER)
                self.assertEqual(project.dest("s/README.md").read_bytes(), b"mine\n")
                self.assertFalse(project.dest("s/a.py").exists())

    def test_deleted_folder_file_is_reinstalled(self):
        project = self.installed()
        project.dest("s/b.py").unlink()
        self.assertEqual(project.actions(project.apply()), {wf("s.yml"): "unchanged", wf("s/README.md"): "unchanged",
                                                            wf("s/a.py"): "unchanged", wf("s/b.py"): "installed"})
        self.assertEqual(project.dest("s/b.py").read_bytes(), b"b = 1\n")

    def test_folder_file_no_longer_bundled_is_retired_and_does_not_block(self):
        project = self.installed()
        bundle = {k: v for k, v in UNIT.items() if k != "s/b.py"}
        project.set_bundle({**bundle, "s/a.py": b"a = 2\n"})
        project.dest("s/b.py").write_bytes(b"edited\n")
        actions = project.actions(project.apply())
        self.assertEqual(actions, {wf("s.yml"): "unchanged", wf("s/README.md"): "unchanged",
                                   wf("s/a.py"): "upgraded", wf("s/b.py"): "retired"})
        self.assertEqual(project.dest("s/b.py").read_bytes(), b"edited\n")

    def test_units_are_independent(self):
        project = self.installed({**UNIT, "other.yml": b"o: 1\n"})
        project.dest("s/a.py").write_bytes(b"edited\n")
        project.set_bundle({**UNIT, "s.yml": b"workflow: 3\n", "other.yml": b"o: 2\n"})
        actions = project.actions(project.apply())
        self.assertEqual(actions[wf("other.yml")], "upgraded")
        self.assertEqual(actions[wf("s.yml")], "skipped-modified")

    def test_interrupted_unit_is_completed_by_the_next_run(self):
        project = self.project(UNIT)
        self.assertEqual(project.run(PREPARE_TEST_FAULT="after-publish:s/a.py")[0], 70)
        self.assertTrue(project.dest("s/a.py").is_file())
        self.assertFalse(project.dest("s/b.py").exists())
        self.assertEqual(project.actions(project.apply()), {wf("s.yml"): "unchanged", wf("s/README.md"): "unchanged",
                                                            wf("s/a.py"): "unchanged", wf("s/b.py"): "installed"})
        self.assertEqual(project.manifest(), {wf(k): sha(v) for k, v in UNIT.items()})
        self.assertEqual(project.scratch(), [])

    def test_failure_before_publishing_a_folder_file_is_retried(self):
        project = self.project(UNIT)
        self.assertEqual(project.run(PREPARE_TEST_FAULT="before-publish:s/b.py")[0], 70)
        self.assertTrue((project.state / "pending.json").exists())
        self.assertFalse(project.dest("s/b.py").exists())
        self.assertEqual(project.actions(project.apply())[wf("s/b.py")], "installed")
        self.assertEqual(project.scratch(), [])


class WorkflowRunTests(ProjectTestCase):
    """Runs the shipped prepare.yml unchanged with the real Spec Kit CLI (skipped when unavailable).

    The interpreter comes in through the workflow's `python` input: by default the first working
    candidate on this machine, chosen as the command's preflight does (tests/python_candidates.py).
    """

    def run_workflow(self, project: Project, *inputs: str, python: str | None = AUTO,
                     extra_env: dict | None = None) -> tuple[int, dict | str, dict | None]:
        """Run once; `python` is an allowed input value, AUTO for the selected candidate, or None for none."""
        executable = require_speckit(self)
        args = [executable, "workflow", "run", str(project.skill / "workflows" / "prepare.yml")]
        if python is AUTO:
            candidate = python_candidates.select(project.root, env(**(extra_env or {})))
            if candidate is None:
                self.skipTest("no candidate interpreter runs Python 3 on this machine")
            python = candidate.value
        if python is not None:
            args += ["--input", python_candidates.cli_argument(python)]
        for pair in inputs:
            args += ["--input", pair]
        proc = subprocess.run(args + ["--json"], cwd=project.root, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=env(**(extra_env or {})), timeout=600)
        try:
            result = json.loads(proc.stdout)
        except ValueError:
            return proc.returncode, proc.stdout + proc.stderr, None
        state_file = project.root / ".specify" / "workflows" / "runs" / result["run_id"] / "state.json"
        return proc.returncode, result, json.loads(state_file.read_text(encoding="utf-8"))

    def assert_bundle(self, project: Project) -> None:
        for key, data in BUNDLE.items():
            self.assertEqual(project.dest(key).read_bytes(), data, key)

    def entries(self, action: str, reason: str) -> list[dict]:
        """The report after a run on the installed bundle in which only speckit-sync.yml was changed."""
        return [{"path": wf(key), "action": action if key == "speckit-sync.yml" else "unchanged",
                 "reason": reason if key == "speckit-sync.yml" else UNCHANGED} for key in sorted(BUNDLE)]

    def changed_managed_file(self) -> Project:
        project = self.project(BUNDLE)
        project.apply()
        project.dest("speckit-sync.yml").write_bytes(b"local edit\n")
        return project

    def test_shell_only_run_installs_and_records_outcome(self):
        project = self.project(BUNDLE)
        code, result, state = self.run_workflow(project)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["step_results"]["validate"]["status"], "completed")
        self.assertEqual(state["step_results"]["apply"]["output"]["data"],
                         {"force": False,
                          "files": [{"path": wf(key), "action": "installed", "reason": "Destination did not exist."}
                                    for key in sorted(BUNDLE)]})
        self.assert_bundle(project)

    def test_force_true_overwrites_a_changed_managed_file(self):
        project = self.changed_managed_file()
        code, result, state = self.run_workflow(project, "force=true")
        self.assertEqual(code, 0, result)
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["step_results"]["validate"]["status"], "completed")
        self.assertEqual(state["step_results"]["apply"]["output"]["data"],
                         {"force": True, "files": self.entries("overwritten", FORCE_REASONS["overwritten"])})
        self.assert_bundle(project)
        self.assertEqual(project.manifest(), {wf(key): sha(data) for key, data in BUNDLE.items()})

    def test_force_false_or_omitted_keeps_a_changed_managed_file(self):
        for inputs in ((), ("force=false",)):
            with self.subTest(inputs=inputs):
                project = self.changed_managed_file()
                code, result, state = self.run_workflow(project, *inputs)
                self.assertEqual(code, 0, result)
                self.assertEqual(state["step_results"]["apply"]["output"]["data"],
                                 {"force": False, "files": self.entries("skipped-modified", FORCE_REASONS["modified"])})
                self.assertEqual(project.dest("speckit-sync.yml").read_bytes(), b"local edit\n")

    def test_invalid_force_values_are_refused_before_a_run_starts(self):
        for value in ("True", "yes", ""):
            with self.subTest(value=value):
                project = self.changed_managed_file()
                before = project.snapshot()
                code, output, state = self.run_workflow(project, f"force={value}")
                self.assertNotEqual(code, 0)
                self.assertIsNone(state)
                self.assertIn("['true', 'false']", output)
                self.assertFalse((project.root / ".specify" / "workflows" / "runs").exists())
                self.assertEqual(project.snapshot(), before)

    def test_invalid_report_fails_the_run(self):
        project = self.project()
        workflows = project.skill / "workflows"
        os.replace(workflows / "prepare.py", workflows / "real_prepare.py")
        (workflows / "prepare.py").write_text(
            "import os, runpy, sys\n"
            "if sys.argv[1] == 'apply':\n    print('[]')\n"
            "else:\n    runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "
            "'real_prepare.py'), run_name='__main__')\n", encoding="utf-8")
        code, result, state = self.run_workflow(project)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(state["step_results"]["validate"]["status"], "failed")

    def assert_installed(self, project: Project, code: int, result, state) -> None:
        self.assertEqual(code, 0, result)
        self.assertEqual(state["status"], "completed")
        self.assert_bundle(project)

    def test_override_interpreter_in_a_folder_with_a_space(self):
        project = self.project(BUNDLE)
        interpreter = make_venv(project.root.parent / "py env" / "venv")
        self.assertIn(" ", str(interpreter))
        for variable in python_candidates.OVERRIDES:
            with self.subTest(variable=variable):
                shutil.rmtree(project.root / ".github", ignore_errors=True)
                shutil.rmtree(project.state, ignore_errors=True)
                extra = {variable: str(interpreter)}
                candidate = python_candidates.select(project.root, env(**extra))
                self.assertEqual(candidate.source, f"override ({variable})")
                self.assert_installed(project, *self.run_workflow(project, python=candidate.value,
                                                                  extra_env=extra))

    def test_project_venv_interpreter(self):
        project = self.project(BUNDLE)
        make_venv(project.root / ".venv")
        candidate = python_candidates.select(project.root, env())
        self.assertEqual((candidate.value, candidate.source), (python_candidates.VENV, "project .venv"))
        self.assert_installed(project, *self.run_workflow(project, python=candidate.value))

    def test_shipped_default_without_python_input(self):
        if not python_candidates.works("python3"):
            self.skipTest("python3 does not run Python 3 here")
        project = self.project(BUNDLE)
        self.assert_installed(project, *self.run_workflow(project, python=None))

    def test_refused_python_values_start_no_run(self):
        for value in ("cmd /c echo", "python; echo"):
            with self.subTest(value=value):
                project = self.changed_managed_file()
                before = project.snapshot()
                code, output, state = self.run_workflow(project, f"python={value}", python=None)
                self.assertNotEqual(code, 0)
                self.assertIsNone(state)
                self.assertIn("not in allowed values", output)
                self.assertIn("py -3", output)
                self.assertFalse((project.root / ".specify" / "workflows" / "runs").exists())
                self.assertEqual(project.snapshot(), before)


if __name__ == "__main__":
    unittest.main()

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src" / "speckit-factory" / "scripts" / "timestamp.py"

_spec = importlib.util.spec_from_file_location("timestamp", SCRIPT)
timestamp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(timestamp)

INSTANT_UTC = datetime(2026, 12, 16, 0, 1, 2, tzinfo=timezone.utc)
SKILL = ".github/skills/speckit-specify/SKILL.md"


def artifact_runner(source_path=None, returncode=0, stdout=None, raises=False):
    def run(_root):
        if raises:
            raise FileNotFoundError("specify")
        payload = stdout if stdout is not None else json.dumps(
            {"stack": [{"active": True, "sourcePath": source_path}]})
        return subprocess.CompletedProcess([], returncode, payload, "boom" if returncode else "")
    return run


class ProjectTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".specify" / "integrations").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, relative, content=""):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")

    def install_integration(self, files, name="copilot"):
        self.write(".specify/integration.json", {"integration": name, "default_integration": name})
        self.write(f".specify/integrations/{name}.manifest.json", {"files": {f: "hash" for f in files}})
        for file in files:
            self.write(file)

    def collect(self, run=None, environ=None, now=None):
        return timestamp.collect(self.root, environ=environ or {}, now=now or (lambda: INSTANT_UTC),
                                  run=run or artifact_runner())


class UtcTimestampTests(unittest.TestCase):
    def test_same_instant_gives_utc_prefix_in_positive_and_negative_offsets(self):
        for hours in (14, -10):
            local = INSTANT_UTC.astimezone(timezone(timedelta(hours=hours)))
            self.assertEqual(timestamp.utc_timestamp(lambda: local), "20261216-000102", hours)

    def test_local_date_differs_from_utc_date(self):
        local = INSTANT_UTC.astimezone(timezone(timedelta(hours=-10)))
        self.assertEqual(local.strftime("%Y%m%d"), "20261215")
        self.assertTrue(timestamp.utc_timestamp(lambda: local).startswith("20261216-"))

    def test_default_clock_uses_native_format(self):
        self.assertRegex(timestamp.utc_timestamp(), r"^\d{8}-\d{6}$")


class NumberingAndEnvironmentTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.install_integration([SKILL])

    def test_settings_are_reported_raw(self):
        cases = [
            ({"feature_numbering": "timestamp"}, ("timestamp", None)),
            ({"feature_numbering": "sequential"}, ("sequential", None)),
            ({}, (None, None)),
            ({"branch_numbering": "timestamp"}, (None, "timestamp")),
            ({"feature_numbering": "sequential", "branch_numbering": "timestamp"}, ("sequential", "timestamp")),
        ]
        for options, expected in cases:
            self.write(".specify/init-options.json", options)
            result = self.collect()
            self.assertEqual((result["feature_numbering"], result["branch_numbering"]), expected, options)

    def test_missing_or_unreadable_options_are_not_errors(self):
        self.assertEqual(self.collect()["status"], "ok")
        self.write(".specify/init-options.json", "{not json")
        result = self.collect()
        self.assertEqual((result["status"], result["feature_numbering"]), ("ok", None))

    def test_explicit_directory_is_reported_verbatim(self):
        result = self.collect(environ={"SPECIFY_FEATURE_DIRECTORY": "specs/Custom Dir/"})
        self.assertEqual(result["explicit_feature_directory"], "specs/Custom Dir/")
        self.assertIsNone(self.collect()["explicit_feature_directory"])

    def test_result_has_the_documented_fields(self):
        self.assertEqual(set(self.collect()), {
            "status", "utc_timestamp", "feature_numbering", "branch_numbering",
            "explicit_feature_directory", "specify_skill_path", "specify_skill_source", "error"})


class SkillResolutionTests(ProjectTestCase):
    def test_active_layer_source_path_wins(self):
        self.install_integration([SKILL])
        self.write(".github/skills/speckit-specify-preset/SKILL.md")
        result = self.collect(run=artifact_runner(".github/skills/speckit-specify-preset/SKILL.md"))
        self.assertEqual((result["specify_skill_path"], result["specify_skill_source"]),
                         (".github/skills/speckit-specify-preset/SKILL.md", "artifact"))

    def test_core_layer_falls_back_to_integration_manifest_for_skills_and_commands(self):
        for files, expected in (
            ([".github/skills/speckit-plan/SKILL.md", SKILL], SKILL),
            ([".claude/commands/speckit.plan.md", ".claude/commands/speckit.specify.md"],
             ".claude/commands/speckit.specify.md"),
        ):
            self.install_integration(files)
            result = self.collect()
            self.assertEqual((result["status"], result["specify_skill_path"], result["specify_skill_source"]),
                             ("ok", expected, "integration-manifest"))

    def test_failures_are_errors_without_a_path(self):
        cases = {
            "cli missing": (artifact_runner(raises=True), True),
            "cli fails": (artifact_runner(returncode=2), True),
            "not json": (artifact_runner(stdout="oops"), True),
            "no active layer": (artifact_runner(stdout=json.dumps({"stack": []})), True),
            "no default integration": (artifact_runner(), False),
            "missing source file": (artifact_runner(".github/skills/gone/SKILL.md"), True),
        }
        for label, (run, with_integration) in cases.items():
            if with_integration:
                self.install_integration([SKILL])
            else:
                (self.root / ".specify" / "integration.json").unlink(missing_ok=True)
            result = self.collect(run=run)
            self.assertEqual(result["status"], "error", label)
            self.assertIsNone(result["specify_skill_path"], label)
            self.assertTrue(result["error"], label)

    def test_manifest_without_specify_entry_or_unreadable_is_an_error(self):
        self.install_integration([".github/skills/speckit-plan/SKILL.md"])
        self.assertIn("lists no file", self.collect()["error"])
        self.write(".specify/integrations/copilot.manifest.json", "{bad")
        self.assertIn("missing or unreadable", self.collect()["error"])

    def test_main_prints_json_and_sets_exit_code(self):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT)], cwd=self.root, capture_output=True, text=True, check=False,
            env={"PATH": "", "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")})
        result = json.loads(completed.stdout)
        self.assertEqual((completed.returncode, result["status"]), (1, "error"))
        self.assertRegex(result["utc_timestamp"], r"^\d{8}-\d{6}$")
        self.assertFalse(any((self.root / ".specify").rglob("feature.json")))


if __name__ == "__main__":
    unittest.main()

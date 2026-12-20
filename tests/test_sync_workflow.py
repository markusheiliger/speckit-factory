"""Tests for the bundled GitHub workflow src/factory/github/workflows/speckit-sync.yml.

Static checks read the YAML. Behavior checks run the workflow's helpers in
src/factory/github/workflows/speckit-sync/ directly with this interpreter, in temporary git
repositories with a controlled GITHUB_* environment and Python stand-ins for `gh` and `specify`.
No Copilot and no shell are needed.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

import fake_copilot

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "src" / "factory" / "github" / "workflows" / "speckit-sync.yml"
HELPERS = WORKFLOW.with_suffix("")
HELP_URL = "https://github.com/markusheiliger/speckit-factory/blob/main/docs/scenarios/sync-status-in-ci.md"
SPECKIT_DEFAULT = "git+https://github.com/github/spec-kit.git@v{version}"
FACTORY_DEFAULT = "https://github.com/markusheiliger/speckit-factory/releases/download/v{version}/speckit-factory.zip"
ZERO = "0" * 40

FAKE_GH = """\
import json, os, sys
log = os.environ.get("FAKE_GH_LOG")
if log:
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(sys.argv[1:]) + "\\n")
for rule in json.loads(os.environ.get("FAKE_GH") or "[]"):
    if sys.argv[1:1 + len(rule["match"])] == rule["match"]:
        sys.stdout.write(rule.get("stdout", ""))
        sys.exit(rule.get("exit", 0))
sys.stderr.write("fake gh: no rule\\n")
sys.exit(1)
"""

FAKE_SPECIFY = """\
import json, os, sys
from pathlib import Path
with open(os.environ["FAKE_SPECIFY_LOG"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if args == ["--version"]:
    print("specify " + os.environ.get("FAKE_SPECIFY_VERSION", ""))
    sys.exit(0)
if args[:2] == ["extension", "add"]:
    if "--from" in args and sys.stdin.readline().strip().lower() != "y":
        print("Continue with installation? [y/N]: Aborted.")
        sys.exit(1)
    extension = Path(".specify", "extensions", "factory")
    if os.environ.get("FAKE_SPECIFY_SYNC") == "1":
        (extension / "workflows").mkdir(parents=True, exist_ok=True)
        (extension / "workflows" / "sync.yml").write_text("x\\n", encoding="utf-8")
    registry = Path(".specify", "extensions", ".registry")
    registry.parent.mkdir(parents=True, exist_ok=True)
    version = os.environ.get("FAKE_FACTORY_VERSION", "")
    registry.write_text(json.dumps({"extensions": {"factory": {"version": version}}}), encoding="utf-8")
    sys.exit(int(os.environ.get("FAKE_SPECIFY_EXIT", "0")))
sys.exit(1)
"""


def load_workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def triggers(workflow: dict) -> dict:
    return workflow.get("on", workflow.get(True))


def step(workflow: dict, job: str, step_id: str) -> dict:
    return next(s for s in workflow["jobs"][job]["steps"] if s.get("id") == step_id)


def _force_remove(function, path, _info):
    os.chmod(path, stat.S_IWRITE)
    function(path)


def git(cwd, *args) -> str:
    result = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                             "-c", "core.autocrlf=false", "-c", "init.defaultBranch=main", *args],
                            cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise AssertionError(f"git {args}: {result.stderr}")
    return result.stdout.strip()


def write(root: Path, name: str, text: str = "x\n") -> None:
    path = root.joinpath(*name.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def spec_text(status: str = "Draft") -> str:
    return f"# Spec\n\n**Status**: {status}\n"


class Harness(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="sync-workflow-"))
        self.addCleanup(shutil.rmtree, self.base, onerror=_force_remove)
        self.workflow = load_workflow()
        self.bin = self.base / "bin"
        for name, text in (("gh", FAKE_GH), ("specify", FAKE_SPECIFY)):
            script = self.base / f"fake_{name}.py"
            script.write_text(text, encoding="utf-8")
            fake_copilot.write_launcher(self.bin, name, script)
        self.gh_log = self.base / "gh.log"
        self.specify_log = self.base / "specify.log"
        self.temp = self.base / "runner-temp"
        self.temp.mkdir()

    def env(self, gh_rules=None, **values) -> dict:
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("GITHUB_", "FAKE_", "COPILOT_", "SPECKIT_", "FACTORY_", "SPEC_IDS", "UNSAFE_IDS"))}
        env["PATH"] = os.pathsep.join([str(self.bin), env.get("PATH", "")])
        env["GITHUB_OUTPUT"] = str(self.base / "output.txt")
        env["GITHUB_STEP_SUMMARY"] = str(self.base / "summary.md")
        env["RUNNER_TEMP"] = str(self.temp)
        env["FAKE_GH_LOG"] = str(self.gh_log)
        env["FAKE_GH"] = json.dumps(gh_rules or [])
        env["FAKE_SPECIFY_LOG"] = str(self.specify_log)
        env["PYTHONUTF8"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        for name in ("output.txt", "summary.md"):
            (self.base / name).write_text("", encoding="utf-8")
        env.update({key: value for key, value in values.items() if value is not None})
        return env

    def run_helper(self, helper, *args, cwd, env):
        return subprocess.run([sys.executable, str(HELPERS / helper), *args], cwd=cwd, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")

    def outputs(self) -> dict:
        lines = (self.base / "output.txt").read_text(encoding="utf-8").splitlines()
        return dict(line.split("=", 1) for line in lines if "=" in line)

    def summary(self) -> str:
        return (self.base / "summary.md").read_text(encoding="utf-8")

    def calls(self, log: Path):
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def gh_calls(self):
        return self.calls(self.gh_log)


class StaticTests(Harness):
    def test_triggers(self):
        on = triggers(self.workflow)
        self.assertEqual(set(on), {"push", "workflow_dispatch"})
        self.assertIsNone(on["push"])
        spec_ids = on["workflow_dispatch"]["inputs"]["spec_ids"]
        self.assertIs(spec_ids["required"], True)
        self.assertEqual(spec_ids["type"], "string")

    def test_permissions_concurrency_and_templates(self):
        self.assertEqual(self.workflow["permissions"], {})
        self.assertEqual(self.workflow["concurrency"],
                         {"group": "speckit-sync-${{ github.ref }}", "cancel-in-progress": False})
        jobs = self.workflow["jobs"]
        self.assertEqual(jobs["detect"]["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(jobs["evaluate"]["permissions"], {"contents": "read"})
        self.assertEqual(jobs["apply"]["permissions"], {"contents": "write", "pull-requests": "write"})
        self.assertEqual(self.workflow["env"]["SPECKIT_SOURCE"],
                         f"${{{{ vars.SPECKIT_SOURCE || '{SPECKIT_DEFAULT}' }}}}")
        self.assertEqual(self.workflow["env"]["FACTORY_SOURCE"],
                         f"${{{{ vars.FACTORY_SOURCE || '{FACTORY_DEFAULT}' }}}}")

    def test_jobs_conditions_and_no_matrix(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("matrix", text)
        self.assertNotIn("status.py", text)
        self.assertEqual(text.count("workflows/sync.py"), 1)
        jobs = self.workflow["jobs"]
        self.assertEqual(jobs["detect"]["if"], "github.event_name == 'workflow_dispatch' || "
                                               "github.ref_name == github.event.repository.default_branch")
        self.assertEqual(jobs["evaluate"]["needs"], "detect")
        self.assertEqual(jobs["evaluate"]["if"], "needs.detect.outputs.count != '0'")
        self.assertEqual(jobs["evaluate"]["timeout-minutes"],
                         "${{ fromJSON(needs.detect.outputs.timeout_minutes) }}")
        self.assertEqual(jobs["apply"]["needs"], ["detect", "evaluate"])
        self.assertEqual(jobs["apply"]["if"], "needs.evaluate.outputs.corrections == 'true'")

    def test_every_step_is_an_action_or_one_command(self):
        named = set()
        for job in self.workflow["jobs"].values():
            for item in job["steps"]:
                self.assertNotIn("shell", item)
                if "uses" in item:
                    self.assertNotIn("run", item)
                    continue
                command = item["run"]
                self.assertNotIn("\n", command.strip(), item.get("name"))
                self.assertNotRegex(command, r"\$\{\{")
                self.assertNotRegex(command, r"[;&|]")
                named.update(re.findall(r"\.github/workflows/speckit-sync/([\w.-]+\.py)", command))
        self.assertEqual(named, {"affected.py", "versions.py", "evaluate.py", "apply.py"})
        for helper in named:
            self.assertTrue((HELPERS / helper).is_file(), helper)

    def test_helpers_use_only_the_standard_library_and_no_siblings(self):
        siblings = {p.stem for p in HELPERS.glob("*.py")}
        for path in HELPERS.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            imported = set(re.findall(r"^(?:from|import) ([\w.]+)", text, re.MULTILINE))
            with self.subTest(path.name):
                self.assertFalse({name.split(".")[0] for name in imported} & (siblings | {"yaml"}))
                self.assertNotIn("shell=True", text)
        self.assertEqual(sorted(p.name for p in HELPERS.iterdir()),
                         ["README.md", "affected.py", "apply.py", "evaluate.py", "versions.py"])

    def test_evaluate_order_and_secret_handling(self):
        steps = self.workflow["jobs"]["evaluate"]["steps"]
        self.assertTrue(steps[0]["uses"].startswith("actions/checkout@"))
        self.assertIs(steps[0]["with"]["persist-credentials"], False)
        self.assertEqual(steps[1]["id"], "secret")
        self.assertEqual(steps[1]["run"], "python3 .github/workflows/speckit-sync/evaluate.py secret")
        installs = [i for i, s in enumerate(steps) if "install" in s.get("run", "") or "setup-node" in s.get("uses", "")]
        self.assertTrue(installs and min(installs) > 1)
        secret_steps = [s.get("id") for s in steps if "secrets." in json.dumps(s)]
        self.assertEqual(secret_steps, ["secret", "status"])
        self.assertEqual(step(self.workflow, "evaluate", "status")["env"]["COPILOT_ALLOW_ALL"], "true")
        ids = [s.get("id") for s in steps]
        for earlier, later in (("speckit", "factory"), ("factory", "ids"), ("ids", "status"), ("status", "report")):
            self.assertLess(ids.index(earlier), ids.index(later))
        self.assertEqual(step(self.workflow, "evaluate", "report")["if"], "always()")
        self.assertEqual(step(self.workflow, "evaluate", "ids")["env"]["FACTORY_FROM"],
                         "${{ steps.factory.outputs.factory_from }}")
        self.assertIn('pipx install "$SPECKIT_RESOLVED"', [s.get("run") for s in steps])

    def test_apply_uses_only_the_job_token(self):
        apply = self.workflow["jobs"]["apply"]
        self.assertNotIn("secrets.", json.dumps(apply))
        checkout = apply["steps"][0]
        self.assertEqual(checkout["with"]["token"], "${{ github.token }}")
        self.assertEqual(checkout["with"]["ref"], "${{ github.event.repository.default_branch }}")
        for job in ("detect", "evaluate"):
            self.assertNotIn("contents: write", json.dumps(self.workflow["jobs"][job]))

    def test_spec_ids_input_reaches_helpers_only_through_env(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertEqual(text.count("inputs.spec_ids"), 1)
        self.assertEqual(step(self.workflow, "detect", "affected")["env"]["SPEC_IDS"], "${{ inputs.spec_ids }}")


class AffectedPushTests(Harness):
    def setUp(self):
        super().setUp()
        self.repo = self.base / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")

    def commit(self, message="c"):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.repo, "rev-parse", "HEAD")

    def push(self, before, gh_rules=None, run_id=None):
        after = git(self.repo, "rev-parse", "HEAD")
        env = self.env(gh_rules, EVENT_NAME="push", REF_NAME="main", DEFAULT_BRANCH="main",
                       BEFORE=before, AFTER=after, REPOSITORY="o/r", RUN_ID=run_id, SPEC_IDS="")
        result = self.run_helper("affected.py", cwd=self.repo, env=env)
        return result, self.outputs()

    def ids(self, outputs):
        return json.loads(outputs["spec_ids"])

    def test_changed_specs_are_mapped_and_sorted(self):
        for name in ("specs/001-a", "specs/002-b", "specs/003-c", "specs/with space"):
            write(self.repo, f"{name}/spec.md", spec_text())
        write(self.repo, "docs/x.md")
        before = self.commit()
        write(self.repo, "specs/001-a/contracts/api.md")
        write(self.repo, "specs/002-b/notes/deep/y.md")
        write(self.repo, "specs/with space/plan.md")
        shutil.rmtree(self.repo / "specs" / "003-c")
        write(self.repo, "docs/z.md")
        self.commit()
        result, outputs = self.push(before)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.ids(outputs), ["specs/001-a", "specs/002-b"])
        self.assertEqual(json.loads(outputs["unsafe_ids"]), ["specs/with space"])
        self.assertEqual((outputs["mode"], outputs["base"], outputs["count"]), ("changed", before, "3"))

    def test_nearest_spec_and_stable_order(self):
        for name in ("specs/b-2", "specs/A-1", "specs/a-3", "specs/a-3/sub"):
            write(self.repo, f"{name}/spec.md", spec_text())
        before = self.commit()
        for name in ("specs/b-2", "specs/A-1", "specs/a-3/sub/x"):
            write(self.repo, f"{name}/notes.md")
        self.commit()
        result, outputs = self.push(before)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ids(outputs), ["specs/A-1", "specs/a-3/sub", "specs/b-2"])

    def test_additional_roots_and_nested_projects(self):
        write(self.repo, ".specify/factory/spec-locations.json", json.dumps({"additional_roots": ["design/specs"]}))
        write(self.repo, "design/specs/010-x/spec.md", spec_text())
        write(self.repo, "specs/sub/.specify/memory/x.md")
        write(self.repo, "specs/sub/specs/005-n/spec.md", spec_text())
        before = self.commit()
        write(self.repo, "design/specs/010-x/spec.md", spec_text("Completed"))
        write(self.repo, "specs/sub/specs/005-n/spec.md", spec_text("Completed"))
        self.commit()
        result, outputs = self.push(before)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.ids(outputs), ["design/specs/010-x"])

    def test_invalid_spec_locations_fail(self):
        write(self.repo, ".specify/factory/spec-locations.json", json.dumps({"additional_roots": "x"}))
        before = self.commit()
        self.commit()
        result, _ = self.push(before)
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Cannot use .specify/factory/spec-locations.json:", result.stdout)

    def test_changed_spec_locations_evaluate_all(self):
        write(self.repo, "specs/001-a/spec.md", spec_text())
        write(self.repo, "extra/002-b/spec.md", spec_text())
        before = self.commit()
        write(self.repo, ".specify/factory/spec-locations.json", json.dumps({"additional_roots": ["extra"]}))
        self.commit()
        result, outputs = self.push(before)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((outputs["mode"], outputs["base"]), ("all", ""))
        self.assertEqual(self.ids(outputs), ["extra/002-b", "specs/001-a"])

    def test_first_push_and_unknown_before_evaluate_all(self):
        write(self.repo, "specs/001-a/spec.md", spec_text())
        self.commit()
        for before in (ZERO, "1234567890abcdef1234567890abcdef12345678"):
            result, outputs = self.push(before)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((outputs["mode"], self.ids(outputs)), ("all", ["specs/001-a"]))

    def test_force_push_with_available_before(self):
        write(self.repo, "specs/001-a/spec.md", spec_text())
        write(self.repo, "specs/002-b/spec.md", spec_text())
        root = self.commit()
        write(self.repo, "specs/001-a/x.md")
        old = self.commit()
        git(self.repo, "reset", "-q", "--hard", root)
        write(self.repo, "specs/002-b/x.md")
        self.commit()
        result, outputs = self.push(old)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((outputs["mode"], self.ids(outputs)), ("changed", ["specs/001-a", "specs/002-b"]))

    def test_last_successful_run_is_the_base(self):
        write(self.repo, "specs/001-a/spec.md", spec_text())
        write(self.repo, "specs/002-b/spec.md", spec_text())
        success = self.commit()
        write(self.repo, "specs/001-a/x.md")
        before = self.commit()
        write(self.repo, "specs/002-b/x.md")
        self.commit()
        rules = [{"match": ["api", "repos/o/r/actions/runs/9"], "stdout": "77\n"},
                 {"match": ["api", "--method", "GET", "repos/o/r/actions/workflows/77/runs", "-f", "branch=main",
                            "-f", "event=push", "-f", "status=success", "-f", "per_page=1"],
                  "stdout": success + "\n"}]
        result, outputs = self.push(before, rules, run_id="9")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((outputs["base"], self.ids(outputs)), (success, ["specs/001-a", "specs/002-b"]))

    def test_last_successful_run_off_the_branch_is_ignored(self):
        write(self.repo, "specs/001-a/spec.md", spec_text())
        root = self.commit()
        git(self.repo, "checkout", "-q", "-b", "side")
        write(self.repo, "side.md")
        side = self.commit()
        git(self.repo, "checkout", "-q", "main")
        write(self.repo, "specs/001-a/x.md")
        self.commit()
        rules = [{"match": ["api", "repos/o/r/actions/runs/9"], "stdout": "77\n"},
                 {"match": ["api"], "stdout": side + "\n"}]
        result, outputs = self.push(root, rules, run_id="9")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(outputs["base"], root)

    def test_no_affected_spec(self):
        write(self.repo, "specs/001-a/spec.md", spec_text())
        before = self.commit()
        write(self.repo, "README.md")
        self.commit()
        result, outputs = self.push(before)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((outputs["count"], self.ids(outputs)), ("0", []))


class AffectedDispatchTests(Harness):
    def dispatch(self, spec_ids, ref="main"):
        (self.base / "cwd").mkdir(exist_ok=True)
        write(self.base / "cwd", "specs/001-a/spec.md", spec_text())
        env = self.env(EVENT_NAME="workflow_dispatch", REF_NAME=ref, DEFAULT_BRANCH="main",
                       BEFORE="", AFTER="", SPEC_IDS=spec_ids)
        return self.run_helper("affected.py", cwd=self.base / "cwd", env=env)

    def test_ids_are_kept_verbatim(self):
        result = self.dispatch("001-a  specs/002-b 001-a * ; $HOME {{ inputs.x }} `id`")
        self.assertEqual(result.returncode, 0, result.stderr)
        outputs = self.outputs()
        self.assertEqual(json.loads(outputs["spec_ids"]),
                         ["001-a", "specs/002-b", "*", ";", "$HOME", "{{", "inputs.x", "}}", "`id`"])
        self.assertEqual((outputs["mode"], outputs["base"]), ("requested", ""))

    def test_control_characters_are_unsafe(self):
        result = self.dispatch("ok bad\x07id")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.outputs()["unsafe_ids"]), ["bad\x07id"])
        self.assertEqual(self.outputs()["count"], "2")

    def test_empty_input_fails(self):
        result = self.dispatch("   ")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Provide at least one spec ID", result.stdout)

    def test_other_branch_is_refused(self):
        result = self.dispatch("001-a", ref="feature")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Manual runs must be started from the default branch (main).", result.stdout)


class VersionsTests(Harness):
    def setUp(self):
        super().setUp()
        self.project = self.base / "project"
        self.project.mkdir()

    def record(self, integration=None, init=None, registry="0.9.0", manifest=None):
        if integration is not None:
            write(self.project, ".specify/integration.json", json.dumps({"version": integration}))
        if init is not None:
            write(self.project, ".specify/init-options.json", json.dumps({"speckit_version": init}))
        if registry is not None:
            write(self.project, ".specify/extensions/.registry",
                  json.dumps({"schema_version": "1.0", "extensions": {"factory": {"version": registry}}}))
        if manifest is not None:
            write(self.project, ".specify/extensions/factory/extension.yml",
                  f'schema_version: "1.0"\nextension:\n  id: "factory"\n  version: "{manifest}"\n'
                  'requires:\n  speckit_version: ">=1.4.8"\n  tools:\n    - name: "python"\n      version: ">=3.7"\n')

    def resolve(self, count=1, speckit=SPECKIT_DEFAULT, factory=FACTORY_DEFAULT):
        env = self.env(COUNT=str(count), SPECKIT_SOURCE=speckit, FACTORY_SOURCE=factory)
        result = self.run_helper("versions.py", cwd=self.project, env=env)
        return result, self.outputs()

    def test_integration_json_and_release_source(self):
        self.record(integration="1.4.8", init="1.4.0")
        result, outputs = self.resolve()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(outputs["speckit_version"], "1.4.8")
        self.assertEqual(outputs["speckit_from"], ".specify/integration.json")
        self.assertEqual(outputs["speckit_source"], "git+https://github.com/github/spec-kit.git@v1.4.8")
        self.assertEqual(outputs["factory_version"], "0.9.0")
        self.assertEqual(outputs["factory_committed"], "false")
        self.assertEqual(outputs["factory_source"],
                         "https://github.com/markusheiliger/speckit-factory/releases/download/v0.9.0/speckit-factory.zip")
        self.assertIn("Spec Kit 1.4.8", (self.base / "summary.md").read_text(encoding="utf-8"))

    def test_init_options_fallback_and_templates(self):
        self.record(init="1.4.7")
        result, outputs = self.resolve(speckit="pkg=={version}", factory="https://mirror/factory.zip")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((outputs["speckit_version"], outputs["speckit_from"]), ("1.4.7", ".specify/init-options.json"))
        self.assertEqual(outputs["speckit_source"], "pkg==1.4.7")
        self.assertEqual(outputs["factory_source"], "https://mirror/factory.zip")

    def test_missing_speckit_version(self):
        self.record()
        result, _ = self.resolve()
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::No Spec Kit version is recorded", result.stdout)
        self.assertIn(".specify/integration.json", result.stdout)
        self.assertIn(".specify/init-options.json", result.stdout)

    def test_missing_factory_record(self):
        for registry_text in (None, json.dumps({"extensions": {"other": {"version": "1.0.0"}}})):
            with self.subTest(registry=registry_text):
                shutil.rmtree(self.project / ".specify", ignore_errors=True)
                self.record(integration="1.4.8", registry=None)
                if registry_text:
                    write(self.project, ".specify/extensions/.registry", registry_text)
                result, _ = self.resolve()
                self.assertEqual(result.returncode, 1)
                self.assertIn("::error::Factory is not recorded in .specify/extensions/.registry", result.stdout)

    def test_disagreeing_factory_records(self):
        self.record(integration="1.4.8", registry="0.9.0", manifest="0.8.0")
        result, _ = self.resolve()
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Factory versions disagree", result.stdout)

    def test_development_build(self):
        self.record(integration="1.4.8", registry="0.0.0", manifest="0.0.0")
        result, outputs = self.resolve()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((outputs["factory_committed"], outputs["factory_source"]), ("true", "not needed"))
        (self.project / ".specify" / "extensions" / "factory" / "extension.yml").unlink()
        result, _ = self.resolve()
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Factory 0.0.0 is a development build", result.stdout)

    def test_time_limit(self):
        self.record(integration="1.4.8")
        for count, minutes in ((1, "30"), (50, "30"), (51, "45"), (24 * 50, "360"), (30 * 50, "360")):
            with self.subTest(count=count):
                result, outputs = self.resolve(count)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual(outputs["timeout_minutes"], minutes)


class EvaluateTests(Harness):
    def setUp(self):
        super().setUp()
        self.project = self.base / "project"
        self.project.mkdir()

    def evaluate(self, mode, **values):
        return self.run_helper("evaluate.py", mode, cwd=self.project, env=self.env(**values))

    def test_unknown_mode_shows_usage(self):
        result = self.run_helper("evaluate.py", "other", cwd=self.project, env=self.env())
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: evaluate.py", result.stderr)

    def test_secret(self):
        result = self.evaluate("secret")
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"::error::The repository secret COPILOT_GITHUB_TOKEN is not set. See {HELP_URL}", result.stdout)
        self.assertEqual(self.evaluate("secret", COPILOT_GITHUB_TOKEN="token").returncode, 0)

    def test_ids_keep_values_verbatim(self):
        result = self.evaluate("ids", SPEC_IDS=json.dumps(["specs/001-a", "*", ";", "$HOME", "{{ x }}"]),
                               UNSAFE_IDS=json.dumps(["a b"]), SPECKIT_VERSION="1.4.8",
                               SPECKIT_FROM=".specify/integration.json", FACTORY_VERSION="0.9.0",
                               FACTORY_FROM="committed", SPECKIT_RESOLVED="pkg==1.4.8", FACTORY_RESOLVED="not needed")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads((self.temp / "ids.json").read_text(encoding="utf-8"))
        self.assertEqual(data, {
            "spec_ids": ["specs/001-a", "*", ";", "$HOME", "{{ x }}"], "unsafe_ids": ["a b"],
            "versions": {"speckit": "1.4.8", "speckit_from": ".specify/integration.json",
                         "factory": "0.9.0", "factory_from": "committed"},
            "sources": {"speckit": "pkg==1.4.8", "factory": "not needed"}})

    def test_ids_with_unset_inputs_are_empty(self):
        self.assertEqual(self.evaluate("ids").returncode, 0)
        data = json.loads((self.temp / "ids.json").read_text(encoding="utf-8"))
        self.assertEqual((data["spec_ids"], data["versions"]["factory_from"], data["sources"]["factory"]), ([], "", ""))

    def write_sync(self, summary="| Spec |\n", results=None):
        out = self.temp / "sync"
        out.mkdir(exist_ok=True)
        if summary is not None:
            (out / "summary.md").write_text(summary, encoding="utf-8")
        if results is not None:
            (out / "results.json").write_text(json.dumps(results), encoding="utf-8")

    def test_report_with_results(self):
        self.write_sync(results={"results": [
            {"id": "specs/001-a", "outcome": "corrected", "detail": ""},
            {"id": "specs/002-b", "outcome": "inconclusive", "detail": "no report\nline"}],
            "corrections": ["specs/001-a/spec.md"]})
        result = self.evaluate("report")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("::warning::Status inconclusive for specs/002-b: no report%0Aline", result.stdout)
        self.assertEqual(self.outputs(), {"corrections": "true"})
        self.assertIn("| Spec |", self.summary())

    def test_report_without_corrections(self):
        self.write_sync(results={"results": [{"id": "x", "outcome": "unchanged", "detail": ""}], "corrections": []})
        self.assertEqual(self.evaluate("report").returncode, 0)
        self.assertEqual(self.outputs(), {"corrections": "false"})

    def test_report_after_a_failed_batch(self):
        self.write_sync(summary="Batch 1 failed\n")
        self.assertEqual(self.evaluate("report").returncode, 0)
        self.assertEqual(self.outputs(), {"corrections": "false"})
        self.assertIn("Batch 1 failed", self.summary())

    def test_report_without_summary_does_nothing(self):
        self.write_sync(summary=None, results={"results": [], "corrections": ["x"]})
        self.assertEqual(self.evaluate("report").returncode, 0)
        self.assertEqual((self.outputs(), self.summary()), ({}, ""))

    def test_report_never_fails_on_unreadable_results(self):
        self.write_sync()
        (self.temp / "sync" / "results.json").write_text("{not json", encoding="utf-8")
        result = self.evaluate("report")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.outputs(), {"corrections": "false"})

    def test_speckit_version_check(self):
        self.assertEqual(self.evaluate("speckit", SPECKIT_VERSION="1.4.8", FAKE_SPECIFY_VERSION="1.4.8").returncode, 0)
        result = self.evaluate("speckit", SPECKIT_VERSION="1.4.8", FAKE_SPECIFY_VERSION="1.5.0")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Spec Kit 1.5.0 was installed, but the project records 1.4.8", result.stdout)

    def committed(self, version="0.9.0"):
        write(self.project, ".specify/extensions/factory/extension.yml", f'extension:\n  version: "{version}"\n')
        write(self.project, ".specify/extensions/.registry",
              json.dumps({"extensions": {"factory": {"version": version}}}))

    def factory(self, **values):
        values = {"FACTORY_VERSION": "0.9.0", "FAKE_FACTORY_VERSION": "0.9.0", "FAKE_SPECIFY_SYNC": "1", **values}
        return self.evaluate("factory", **values)

    def test_factory_from_committed_files(self):
        self.committed()
        result = self.factory(FACTORY_COMMITTED="true", FACTORY_RESOLVED="not needed")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        [call] = self.calls(self.specify_log)
        self.assertEqual(call[:3], ["extension", "add", "--dev"])
        self.assertEqual(call[4:], ["--force"])
        self.assertEqual(Path(call[3]).parent, self.temp)
        self.assertTrue((Path(call[3]) / "extension.yml").is_file())
        self.assertEqual(self.outputs(), {"factory_from": "committed"})
        self.assertIn("Factory: reinstalled from the committed files", self.summary())

    def test_factory_from_the_release(self):
        source = "https://example/factory.zip"
        result = self.factory(FACTORY_COMMITTED="false", FACTORY_RESOLVED=source)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.calls(self.specify_log), [["extension", "add", "factory", "--from", source]])
        self.assertEqual(self.outputs(), {"factory_from": "installed"})
        self.assertIn(f"Factory: installed from `{source}`", self.summary())

        self.specify_log.unlink()
        self.assertEqual(self.factory(FACTORY_COMMITTED="false", FACTORY_RESOLVED=source).returncode, 0)
        self.assertEqual(self.calls(self.specify_log), [["extension", "add", "factory", "--from", source, "--force"]])

    def test_factory_without_sync_workflow(self):
        result = self.factory(FACTORY_COMMITTED="false", FACTORY_RESOLVED="x", FAKE_SPECIFY_SYNC="0")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::The installed Factory has no sync workflow", result.stdout)

    def test_factory_version_mismatch(self):
        result = self.factory(FACTORY_COMMITTED="false", FACTORY_RESOLVED="x", FAKE_FACTORY_VERSION="1.0.0")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Factory 1.0.0 was installed, but the project records 0.9.0", result.stdout)


class CommitTests(Harness):
    """apply.py against a local bare remote."""

    PRE_RECEIVE = ('#!/bin/sh\nwhile read old new ref; do\n'
                   '  if [ "$ref" = refs/heads/main ]; then echo "protected branch"; exit 1; fi\n'
                   'done\nexit 0\n')

    def setUp(self):
        super().setUp()
        self.remote = self.base / "remote.git"
        git(self.base, "init", "-q", "--bare", str(self.remote))
        seed = self.base / "seed"
        git(self.base, "clone", "-q", str(self.remote), str(seed))
        write(seed, "specs/001-a/spec.md", spec_text())
        write(seed, "README.md", "readme\n")
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "seed")
        git(seed, "push", "-q", "origin", "HEAD:main")
        write(seed, "specs/001-a/spec.md", spec_text("Completed"))
        self.sync = self.base / "sync"
        self.sync.mkdir()
        diff = subprocess.run(["git", "diff", "--binary", "HEAD"], cwd=seed, capture_output=True, check=True)
        (self.sync / "corrections.patch").write_bytes(diff.stdout)
        (self.sync / "results.json").write_text(json.dumps({"corrections": ["specs/001-a/spec.md"]}), encoding="utf-8")
        (self.sync / "summary.md").write_text("| Spec | Outcome |\n", encoding="utf-8")
        git(seed, "checkout", "-q", "--", ".")
        self.seed = seed
        self.work = self.base / "work"
        git(self.base, "clone", "-q", str(self.remote), str(self.work))

    def run_commit(self, gh_rules=None):
        env = self.env(gh_rules, GH_TOKEN="token", DEFAULT_BRANCH="main", REPOSITORY="o/r", SYNC_DIR=str(self.sync))
        return self.run_helper("apply.py", cwd=self.work, env=env)

    def remote_log(self, ref="main"):
        return git(self.base, "--git-dir", str(self.remote), "log", "--format=%an <%ae>|%s", ref).splitlines()

    def changed_files(self, ref="main"):
        return git(self.base, "--git-dir", str(self.remote), "show", "--name-only", "--format=", ref).splitlines()

    def move_remote(self, name, text, file="README.md"):
        write(self.seed, file, text)
        git(self.seed, "commit", "-q", "-am", f"move {name}")
        git(self.seed, "branch", "-f", name)

    def test_clean_push(self):
        result = self.run_commit()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.remote_log()[0], "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>"
                                               "|Update spec Status (Spec Kit sync)")
        self.assertEqual(self.changed_files(), ["specs/001-a/spec.md"])
        sha = git(self.base, "--git-dir", str(self.remote), "rev-parse", "main")
        self.assertEqual(self.outputs(), {"sha": sha})
        self.assertIn(sha, self.summary())

    def move_after_commit(self, moves):
        """A post-commit hook in the work clone that moves the remote's main after each of the first
        `moves` commits, so the following push is rejected as out of date."""
        counter = (self.base / "commits").as_posix()
        hook = self.work / ".git" / "hooks" / "post-commit"
        hook.write_text(f"""#!/bin/sh
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX
n=$(( $(cat "{counter}" 2>/dev/null || echo 0) + 1 )); echo $n > "{counter}"
if [ $n -le {moves} ]; then git -C "{self.seed.as_posix()}" push -q -f origin "move$n:refs/heads/main"; fi
exit 0
""", encoding="utf-8", newline="\n")
        hook.chmod(0o755)

    def test_moved_branch_is_retried_once(self):
        self.move_remote("move1", "one\n")
        self.move_after_commit(1)
        result = self.run_commit()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        log = self.remote_log()
        self.assertTrue(log[0].endswith("|Update spec Status (Spec Kit sync)"))
        self.assertEqual(log[1].split("|")[1], "move move1")

    def test_moved_twice_fails(self):
        self.move_remote("move1", "one\n")
        self.move_remote("move2", "two\n")
        self.move_after_commit(2)
        result = self.run_commit()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("::error::The default branch moved during the run; re-run the workflow", result.stdout)
        self.assertNotIn("Spec Kit sync", "\n".join(self.remote_log()))

    def test_patch_that_no_longer_applies_fails(self):
        write(self.seed, "specs/001-a/spec.md", spec_text("Ready"))
        git(self.seed, "commit", "-q", "-am", "conflict")
        git(self.seed, "push", "-q", "origin", "HEAD:main")
        result = self.run_commit()
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::The default branch moved during the run; re-run the workflow", result.stdout)
        self.assertNotIn("Spec Kit sync", "\n".join(self.remote_log()))

    def test_files_outside_the_corrections_are_refused(self):
        (self.sync / "results.json").write_text(json.dumps({"corrections": ["specs/002-b/spec.md"]}), encoding="utf-8")
        result = self.run_commit()
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::The corrections change files outside the spec locations", result.stdout)
        self.assertNotIn("Spec Kit sync", "\n".join(self.remote_log()))

    def refuse_main(self):
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text(self.PRE_RECEIVE, encoding="utf-8", newline="\n")
        hook.chmod(0o755)

    def test_refused_push_opens_then_updates_the_pull_request(self):
        self.refuse_main()
        create = [{"match": ["pr", "list"], "stdout": ""},
                  {"match": ["pr", "create"], "stdout": "https://github.com/o/r/pull/1\n"}]
        result = self.run_commit(create)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.changed_files("speckit-sync/status-corrections"), ["specs/001-a/spec.md"])
        self.assertTrue(self.remote_log("speckit-sync/status-corrections")[0].endswith("|Update spec Status (Spec Kit sync)"))
        [listed, created] = self.gh_calls()
        self.assertEqual(created[:2], ["pr", "create"])
        for flag, value in (("--head", "speckit-sync/status-corrections"), ("--base", "main"),
                            ("--title", "Status corrections (Spec Kit sync)"), ("--repo", "o/r")):
            self.assertEqual(created[created.index(flag) + 1], value)
        self.assertEqual(Path(created[created.index("--body-file") + 1]), self.sync / "summary.md")
        self.assertEqual(self.outputs(), {"url": "https://github.com/o/r/pull/1"})
        self.assertIn("pull/1", self.summary())

        self.gh_log.unlink()
        edit = [{"match": ["pr", "list"], "stdout": "1\n"}, {"match": ["pr", "edit"]},
                {"match": ["pr", "view"], "stdout": "https://github.com/o/r/pull/1\n"}]
        result = self.run_commit(edit)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([call[:2] for call in self.gh_calls()], [["pr", "list"], ["pr", "edit"], ["pr", "view"]])

    def test_pull_request_that_cannot_be_created(self):
        self.refuse_main()
        result = self.run_commit([{"match": ["pr", "list"], "stdout": ""}, {"match": ["pr", "create"], "exit": 1}])
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::Cannot open the Status corrections pull request", result.stdout)
        self.assertIn("Allow GitHub Actions to create and approve pull requests", result.stdout)


if __name__ == "__main__":
    unittest.main()

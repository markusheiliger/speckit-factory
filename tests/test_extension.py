import re
import unittest
from pathlib import Path

import yaml

from graduate_harness import load_workflow, walk_steps


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "src" / "factory"


def manifest():
    return yaml.safe_load((EXTENSION / "extension.yml").read_text(encoding="utf-8"))


def steps_by_id(steps):
    return {step["id"]: step for step in walk_steps(steps)}


class ExtensionScaffoldTests(unittest.TestCase):
    def test_manifest_registers_existing_namespaced_commands(self):
        data = manifest()
        self.assertEqual(data["extension"]["id"], "factory")
        self.assertEqual(data["extension"]["name"], "Spec Kit Factory")
        commands = data["provides"]["commands"]
        self.assertCountEqual([command["name"] for command in commands],
                              ["speckit.factory.graduate", "speckit.factory.timestamp",
                               "speckit.factory.status", "speckit.factory.prepare"])
        for command in commands:
            self.assertFalse(command.get("aliases"))
            self.assertTrue((EXTENSION / command["file"]).is_file())
            for resource in command.get("resources", []):
                self.assertTrue((EXTENSION / resource).is_file(), resource)

    def test_portable_status_and_upgrade_helpers_are_shipped(self):
        self.assertTrue((EXTENSION / "scripts" / "status.py").is_file())
        self.assertTrue((EXTENSION / "scripts" / "upgrade.py").is_file())


CHECKOUT = "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683"
SETUP_PYTHON = "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"
SEMVER = "paulhatch/semantic-version@5ae1354e589c5a67345fb2c6e65b025ff676d7c7"


def release_workflow():
    data = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8"))
    data["on"] = data.pop(True, data.get("on"))
    return data


def step_index(steps, predicate):
    return next(i for i, step in enumerate(steps) if predicate(step))


def runs(text):
    return lambda step: text in step.get("run", "")


def uses(action):
    return lambda step: step.get("uses", "").startswith(action)


class ReleaseWorkflowTriggerTests(unittest.TestCase):
    def setUp(self):
        self.workflow = release_workflow()
        self.jobs = self.workflow["jobs"]

    def test_only_push_to_main_and_released_triggers(self):
        self.assertEqual(self.workflow["on"], {"push": {"branches": ["main"]}, "release": {"types": ["released"]}})

    def test_jobs_conditions_and_permissions(self):
        self.assertEqual(set(self.jobs), {"dev-build", "release", "ignored-release"})
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        self.assertEqual(self.jobs["dev-build"]["if"], "github.event_name == 'push'")
        self.assertEqual(self.jobs["release"]["if"],
                         "github.event_name == 'release' && github.event.release.tag_name == 'dev'")
        self.assertEqual(self.jobs["ignored-release"]["if"],
                         "github.event_name == 'release' && github.event.release.tag_name != 'dev'")
        for name in ("dev-build", "release"):
            self.assertEqual(self.jobs[name]["permissions"], {"contents": "write"})
        self.assertNotIn("permissions", self.jobs["ignored-release"])

    def test_concurrency_never_cancels_in_progress_runs(self):
        self.assertEqual(self.jobs["dev-build"]["concurrency"],
                         {"group": "speckit-factory-dev", "cancel-in-progress": False})
        self.assertEqual(self.jobs["release"]["concurrency"],
                         {"group": "speckit-factory-release", "cancel-in-progress": False})

    def test_job_env_uses_only_job_level_contexts(self):
        for name, job in self.jobs.items():
            for key, value in job.get("env", {}).items():
                self.assertNotIn("runner.", str(value), f"{name}.env.{key}")

    def test_no_branch_commits_and_scripts_run_through_bash(self):
        for job in self.jobs.values():
            for step in job["steps"]:
                script = step.get("run", "")
                self.assertNotIn("git commit", script)
                self.assertNotIn("git push", script)
                for line in script.splitlines():
                    if ".github/scripts/" in line:
                        self.assertIn("bash .github/scripts/", line)


class DevBuildJobTests(unittest.TestCase):
    def setUp(self):
        self.steps = release_workflow()["jobs"]["dev-build"]["steps"]

    def test_steps_run_in_guarded_order(self):
        checkout = step_index(self.steps, uses(CHECKOUT))
        self.assertEqual(self.steps[checkout]["with"]["fetch-depth"], 0)
        tagged = step_index(self.steps, runs("git tag --points-at"))
        head = step_index(self.steps, runs("git ls-remote origin refs/heads/main"))
        python = step_index(self.steps, uses(SETUP_PYTHON))
        install = step_index(self.steps, runs("pip install -r requirements-dev.txt"))
        tests = step_index(self.steps, runs("python -m unittest discover -s tests"))
        reachable = step_index(self.steps, runs("git describe --tags --abbrev=0 --match"))
        semver = step_index(self.steps, uses(SEMVER))
        package = step_index(self.steps, runs("bash .github/scripts/package.sh"))
        publish = step_index(self.steps, runs("speckit-factory.zip.next"))
        self.assertEqual(sorted([checkout, tagged, head, python, install, tests, reachable, semver, package, publish]),
                         [checkout, tagged, head, python, install, tests, reachable, semver, package, publish])
        for step in self.steps[head + 1:]:
            if step.get("if") != "always()":
                self.assertIn("steps.guard.outputs.skip == 'false'", step.get("if", ""), step.get("name"))

    def test_semantic_version_inputs(self):
        semver = self.steps[step_index(self.steps, uses(SEMVER))]
        self.assertEqual(semver["with"], {
            "tag_prefix": "v",
            "version_format": "${major}.${minor}.${patch}",
            "bump_each_commit": True,
            "major_pattern": "/(?!)/",
            "minor_pattern": "/(?!)/",
            "search_commit_body": False,
        })

    def test_package_version_is_verified_and_dev_notes_carry_markers(self):
        package = self.steps[step_index(self.steps, runs("bash .github/scripts/package.sh"))]["run"]
        self.assertIn("bash .github/scripts/version.sh packaged", package)
        publish = self.steps[step_index(self.steps, runs("speckit-factory.zip.next"))]["run"]
        for text in ("<!-- dev-commit: ", "<!-- dev-version: ", "--prerelease --latest=false",
                     "git/refs/tags/dev", "force=true"):
            self.assertIn(text, publish)
        self.assertNotIn("gh release create \"v", publish)
        self.assertEqual(self.steps[-1]["if"], "always()")
        self.assertIn("$DEV_URL", self.steps[-1]["run"])
        self.assertEqual(release_workflow()["jobs"]["dev-build"]["env"]["DEV_URL"],
                         "https://github.com/${{ github.repository }}/releases/download/dev/speckit-factory.zip")


class ReleaseJobTests(unittest.TestCase):
    def setUp(self):
        jobs = release_workflow()["jobs"]
        self.steps = jobs["release"]["steps"]
        self.ignored = jobs["ignored-release"]["steps"]

    def test_checks_precede_the_single_release_write(self):
        checkout = self.steps[step_index(self.steps, uses(CHECKOUT))]
        self.assertEqual(checkout["with"]["ref"], "${{ github.sha }}")
        tagged = step_index(self.steps, runs("git tag --points-at"))
        tests = step_index(self.steps, runs("python -m unittest discover -s tests"))
        semver = step_index(self.steps, uses(SEMVER))
        checks = step_index(self.steps, runs("next-minor"))
        creates = [i for i, step in enumerate(self.steps) if 'gh release create "v' in step.get("run", "")]
        self.assertEqual(len(creates), 1)
        self.assertLess(max(tagged, tests, semver, checks), creates[0])
        check_script = self.steps[checks]["run"]
        for text in ("dev-commit", "dev-version", "bash .github/scripts/package.sh",
                     "bash .github/scripts/version.sh packaged", "gh release view", "git ls-remote --tags origin"):
            self.assertIn(text, check_script)
        self.assertLess(tests, step_index(self.steps, runs("bash .github/scripts/package.sh")))

    def test_dev_is_always_restored(self):
        restore = self.steps[step_index(self.steps, runs("gh release edit dev --prerelease --latest=false"))]
        self.assertEqual(restore["if"], "always()")

    def test_ignored_release_makes_no_writes(self):
        script = "\n".join(step.get("run", "") for step in self.ignored)
        for text in ("gh release create", "upload", "package.sh"):
            self.assertNotIn(text, script)


class GraduateManifestTests(unittest.TestCase):
    def test_declares_verified_speckit_baseline(self):
        self.assertEqual(manifest()["requires"]["speckit_version"], ">=1.4.8")
        self.assertEqual(load_workflow()["requires"]["speckit_version"], ">=1.4.8")

    def test_graduate_skill_bundles_its_workflow_and_dependencies(self):
        data = manifest()
        graduate = next(c for c in data["provides"]["commands"] if c["name"] == "speckit.factory.graduate")
        self.assertEqual(graduate["file"], "commands/graduate.md")
        self.assertEqual(graduate["resources"],
                         ["workflows/graduate.yml", "workflows/graduate.py", "workflows/phase.py"])
        self.assertEqual(set(data["requires"]["commands"]),
                         {"speckit.clarify", "speckit.plan", "speckit.tasks", "speckit.analyze"})
        self.assertIn({"name": "copilot", "required": True}, data["requires"]["tools"])
        self.assertNotIn("workflows", data["provides"])


class GraduateWorkflowStructureTests(unittest.TestCase):
    def setUp(self):
        self.workflow = load_workflow()
        self.steps = steps_by_id(self.workflow["steps"])

    def test_workflow_has_no_gates_and_no_answer_inputs(self):
        self.assertFalse([s for s in walk_steps(self.workflow["steps"]) if s.get("type") == "gate"])
        self.assertEqual(set(self.workflow["inputs"]), {"feature", "regenerate", "holder", "python"})
        self.assertTrue(self.workflow["inputs"]["feature"]["required"])
        self.assertEqual(self.workflow["workflow"]["version"], "0.4.0")

    def test_controller_loop_shape(self):
        self.assertEqual([s["id"] for s in self.workflow["steps"]], ["begin", "drive", "end"])
        drive = self.steps["drive"]
        self.assertEqual((drive["type"], drive["max_iterations"]), ("do-while", 64))
        self.assertEqual([s["id"] for s in drive["steps"]], ["decide", "run"])
        self.assertEqual([s["id"] for s in self.steps["run"]["then"]], ["phase", "record"])
        phase_test = "{{ steps.decide.output.data.action == 'phase' }}"
        self.assertEqual(drive["condition"], phase_test)
        self.assertEqual(self.steps["run"]["condition"], phase_test)

    def test_controller_steps_run_the_bundled_controller(self):
        for step_id, subcommand in (("begin", "begin"), ("decide", "next"), ("record", "record"), ("end", "end")):
            step = self.steps[step_id]
            self.assertEqual(step["type"], "shell")
            self.assertIn(f"sys.argv=['graduate.py','{subcommand}']", step["run"])
            self.assertIn("SPECKIT_WORKFLOW_DIR", step["run"])
            self.assertEqual(step["output_format"], "json")
            self.assertEqual(step["env"]["GRADUATE_FEATURE"], "{{ inputs.feature }}")
        for step_id in ("decide", "record", "end"):
            self.assertEqual(self.steps[step_id]["env"]["GRADUATE_HOLDER"], "{{ steps.begin.output.data.holder }}")
        self.assertEqual(self.steps["begin"]["env"]["GRADUATE_HOLDER"], "{{ inputs.holder }}")
        self.assertEqual(self.steps["begin"]["env"]["GRADUATE_REGENERATE"], "{{ inputs.regenerate }}")

    def test_phase_step_uses_the_bundled_launcher_with_a_request_file(self):
        phase = self.steps["phase"]
        self.assertIn("'phase.py'", phase["run"])
        self.assertEqual(phase["env"], {"GRADUATE_REQUEST": "{{ steps.decide.output.data.request }}",
                                        "GRADUATE_FEATURE": "{{ inputs.feature }}"})
        self.assertGreaterEqual(phase["timeout"], 610)


class GraduateSkillInstructionTests(unittest.TestCase):
    """Static prompt checks only; live Copilot behavior is verified in a disposable consumer project."""

    def setUp(self):
        text = (EXTENSION / "commands" / "graduate.md").read_text(encoding="utf-8")
        self.skill = " ".join(text.split())

    def test_skill_instructions_cover_preflight_and_the_run_loop(self):
        for phrase in (
            "`integration` to be `copilot`",
            "`integration_settings.copilot.parsed_options.skills` to be `true`",
            "workflows/graduate.yml",
            "workflows/graduate.py",
            "Never use a copy under `.specify/`",
            "copilot --version",
            "`<controller>` means the selected interpreter's command",
            "followed by `\"<absolute path of workflows/graduate.py>\"`",
            "specify workflow run \"<absolute workflow path>\" --input '<python argument>' "
            "--input feature=<feature dir> --input holder=<token> --json",
            "state the interpreter as `Python: <python value> (<source>)`",
            "complete only checks 1, 2 and 4",
            "confirm that Graduate may regenerate them",
            "--input regenerate=confirmed",
            "--input holder=<token>",
            "Show every question's `prompt` and `choices` unchanged",
            "Record the answers only when every question has a valid answer",
            "Readiness is **unknown**, never ready",
            "**not ready (clarification)**",
            "**not ready (findings)**",
            "Invocation mode: graduate-finalization",
        ):
            self.assertIn(phrase, self.skill)
        for retired in ("specify workflow resume", "_verdict_", "--yolo"):
            self.assertNotIn(retired, self.skill)

    def test_skill_instructions_cover_consent_and_revocation(self):
        for phrase in (
            "consent status",
            "Show the consent `text` unchanged",
            "Ask once",
            "consent grant",
            "If the user declines, record nothing and run nothing",
            "revoke-consent",
            "consent revoke",
        ):
            self.assertIn(phrase, self.skill)

    def test_skill_instructions_cover_recovery(self):
        for phrase in (
            "`lease_held`",
            "when its lease expires",
            "`interrupted`",
            "release the lease",
            "continues without repeating completed phases",
        ):
            self.assertIn(phrase, self.skill)


PYTHON_VALUES = ["python3", "python", "py -3", ".venv\\Scripts\\python.exe", ".venv/bin/python",
                 '"%SPECKIT_PYTHON_EXECUTABLE%"', '"%SPECKIT_PYTHON%"',
                 '"$SPECKIT_PYTHON_EXECUTABLE"', '"$SPECKIT_PYTHON"']
PYTHON_PREFIX = "{{ inputs.python }} "


class WorkflowPythonInputTests(unittest.TestCase):
    """Both helper workflows take the interpreter as a fixed-value input that starts every run line."""

    def workflows(self):
        for name in ("prepare.yml", "graduate.yml"):
            yield name, yaml.safe_load((EXTENSION / "workflows" / name).read_text(encoding="utf-8"))

    def test_python_input_has_exactly_the_allowed_values(self):
        for name, workflow in self.workflows():
            with self.subTest(name):
                python = workflow["inputs"]["python"]
                self.assertEqual(python["type"], "string")
                self.assertEqual(python["default"], "python3")
                self.assertEqual(python["enum"], PYTHON_VALUES)
                self.assertNotIn("required", python)

    def test_every_run_line_starts_with_the_only_placeholder(self):
        for name, workflow in self.workflows():
            shell_steps = [s for s in walk_steps(workflow["steps"]) if s.get("type") == "shell"]
            self.assertTrue(shell_steps, name)
            for step in shell_steps:
                with self.subTest(name, step=step["id"]):
                    self.assertNotIn("strict", step)
                    self.assertTrue(step["run"].startswith(PYTHON_PREFIX), step["run"])
                    self.assertNotIn("{{", step["run"][len(PYTHON_PREFIX):])
                    for value in step.get("env", {}).values():
                        self.assertNotIn("inputs.python", value)


class InterpreterInstructionTests(unittest.TestCase):
    """Prepare and Graduate select a working Python 3 in preflight (spec 016); static prompt checks."""

    def commands(self):
        for name in ("prepare.md", "graduate.md"):
            text = (EXTENSION / "commands" / name).read_text(encoding="utf-8")
            yield name, " ".join(text.split())

    def assert_phrases(self, phrases):
        for name, text in self.commands():
            for phrase in phrases:
                with self.subTest(name, phrase=phrase):
                    self.assertIn(phrase, text)

    def test_candidates_are_tried_in_order_with_a_real_version_check(self):
        self.assert_phrases((
            "`SPECKIT_PYTHON_EXECUTABLE` when it is set and not empty, otherwise `SPECKIT_PYTHON`",
            "`.venv\\Scripts\\python.exe` on Windows, `.venv/bin/python` elsewhere",
            "`python3`", "`python`", "`py -3`, on Windows only",
            "`<candidate> --version` exits 0 and its output starts with `Python 3.`",
            "Being on `PATH` is not enough",
            "`override (SPECKIT_PYTHON_EXECUTABLE)`", "`override (SPECKIT_PYTHON)`", "`project .venv`",
            "`PATH`",
            "`Python: <python value> (<source>)`",
        ))
        for name, text in self.commands():
            order = [text.index(c) for c in ("`SPECKIT_PYTHON_EXECUTABLE` when", "`.venv\\Scripts",
                                              "3. `python3`", "4. `python`", "5. `py -3`")]
            self.assertEqual(order, sorted(order), name)

    def test_python_input_is_passed_as_one_unexpanded_argument(self):
        self.assert_phrases((
            "--input '<python argument>'",
            "`<python argument>` is `python=<python value>`",
            "in single quotes",
            "double every `%`",
            "`python=\"%%SPECKIT_PYTHON_EXECUTABLE%%\"`",
        ))

    def test_stop_when_no_candidate_works(self):
        self.assert_phrases((
            "If no candidate works, stop before running anything or changing any file",
            "every candidate tried with its outcome: `not set`",
            "`not found`", "`failed`", "`not Python 3`",
            "set `SPECKIT_PYTHON_EXECUTABLE` to the path of a working Python 3",
            "App execution aliases (Settings > Apps > Advanced app settings > App execution aliases)",
            "`uv python install`",
            "`uv venv .venv`",
            "https://github.com/markusheiliger/speckit-factory/blob/main/docs/README.md#python",
            "Never create a virtual environment or install Python",
            "An override that is set but does not work is reported as `failed` and the next candidate is tried",
        ))

    def test_timestamp_and_status_keep_spec_kits_interpreter(self):
        for name in ("timestamp.md", "status.md"):
            with self.subTest(name):
                text = (EXTENSION / "commands" / name).read_text(encoding="utf-8")
                front = yaml.safe_load(text.split("---", 2)[1])
                self.assertIn("py", front["scripts"])
                self.assertIn("{SCRIPT}", text.split("---", 2)[2])
        status = " ".join((EXTENSION / "commands" / "status.md").read_text(encoding="utf-8").split())
        self.assertIn("Run the Python resolver with the same interpreter that starts the helper command", status)
        self.assertEqual(status.count("{SCRIPT}"), 1)

    def test_no_hard_coded_python3_invocation(self):
        pattern = re.compile(r'\bpython3\s+(-|")')
        self.assertTrue(pattern.search('run python3 -c "print(1)"'))
        self.assertTrue(pattern.search('python3 "/x/graduate.py"'))
        self.assertFalse(pattern.search("`python3`, `python`"))
        for path in sorted((EXTENSION / "commands").glob("*.md")):
            with self.subTest(path.name):
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")))
        for path in sorted((EXTENSION / "workflows").glob("*.yml")):
            workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
            for step in walk_steps(workflow.get("steps")):
                if "run" in step:
                    with self.subTest(path.name, step=step["id"]):
                        self.assertFalse(step["run"].lstrip().startswith("python3"))


class PythonRequirementTests(unittest.TestCase):
    """Manifest and help state the real Python requirement (spec 016, US4)."""

    def test_manifest_requires_any_python_3(self):
        tools = manifest()["requires"]["tools"]
        self.assertIn({"name": "Python 3", "version": ">=3.7", "required": True}, tools)
        self.assertNotIn("python3", [tool["name"] for tool in tools])

    def test_help_has_one_python_section_linked_from_the_command_pages(self):
        readme = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
        section = readme.split("### Python", 1)[1].split("\n## ", 1)[0]
        for phrase in ("SPECKIT_PYTHON_EXECUTABLE", "py -3", "App execution aliases", "3.7"):
            self.assertIn(phrase, section)
        for page in ("prepare.md", "graduate.md", "timestamp.md"):
            with self.subTest(page):
                self.assertIn("../README.md#python", (ROOT / "docs" / "commands" / page).read_text(encoding="utf-8"))
        for path in (ROOT / "docs").rglob("*.md"):
            with self.subTest(path.name):
                self.assertNotIn("Python 3 as `python3`", path.read_text(encoding="utf-8"))


class PrepareManifestTests(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.safe_load((EXTENSION / "workflows" / "prepare.yml").read_text(encoding="utf-8"))
        self.steps = {step["id"]: step for step in self.workflow["steps"]}

    def test_prepare_skill_bundles_its_workflow_helper_and_github_workflows(self):
        prepare = next(c for c in manifest()["provides"]["commands"] if c["name"] == "speckit.factory.prepare")
        self.assertEqual(prepare["file"], "commands/prepare.md")
        self.assertEqual(prepare["resources"][:2], ["workflows/prepare.yml", "workflows/prepare.py"])
        bundled = sorted(p.relative_to(EXTENSION).as_posix() for p in (EXTENSION / "github").rglob("*")
                         if p.is_file())
        self.assertEqual(sorted(prepare["resources"][2:]), bundled)
        self.assertIn("github/workflows/speckit-sync.yml", bundled)

    def test_status_declares_no_resources_and_the_sync_workflow_ships(self):
        status = next(c for c in manifest()["provides"]["commands"] if c["name"] == "speckit.factory.status")
        self.assertNotIn("resources", status)
        for name in ("sync.yml", "sync.py"):
            self.assertTrue((EXTENSION / "workflows" / name).is_file(), name)

    def test_workflow_is_shell_only_and_validates_the_report_through_env(self):
        self.assertEqual(self.workflow["workflow"]["id"], "speckit-factory-prepare")
        self.assertNotIn("integration", self.workflow["workflow"])
        self.assertEqual(self.workflow["workflow"]["version"], "0.3.0")
        self.assertEqual(list(self.workflow["inputs"]), ["force", "python"])
        force = self.workflow["inputs"]["force"]
        self.assertEqual((force["type"], force["enum"], force["default"]), ("string", ["true", "false"], "false"))
        self.assertEqual(list(self.steps), ["apply", "validate"])
        for mode, step in self.steps.items():
            self.assertEqual(step["type"], "shell")
            self.assertEqual(step["output_format"], "json")
            self.assertIn("os.environ['SPECKIT_WORKFLOW_DIR'], 'prepare.py'", step["run"])
            self.assertIn(f"sys.argv=['prepare.py','{mode}']", step["run"])
        self.assertEqual(self.steps["apply"]["env"], {"PREPARE_FORCE": "{{ inputs.force }}"})
        self.assertEqual(self.steps["validate"]["env"], {"PREPARE_REPORT": "{{ steps.apply.output.stdout }}",
                                                         "PREPARE_FORCE": "{{ inputs.force }}"})

    def test_sync_spec_kit_workflow_runs_status_once(self):
        data = yaml.safe_load((EXTENSION / "workflows" / "sync.yml").read_text(encoding="utf-8"))
        [step] = data["steps"]
        self.assertEqual((step["id"], step["command"], step["capture"]), ("status", "speckit.factory.status", True))
        self.assertNotIn("run", step)

    def test_sync_companion_page(self):
        page = EXTENSION / "github" / "workflows" / "speckit-sync" / "README.md"
        text = page.read_text(encoding="utf-8")
        blocks = re.findall(r"```mermaid\n(.*?)```", text.replace("\r\n", "\n"), re.DOTALL)
        self.assertGreaterEqual(len(blocks), 3)
        for block in blocks:
            self.assertTrue(block.startswith('%%{init: {"flowchart": {"curve": "linear"}}}%%\n'), block[:60])
        links = re.findall(r"\]\(([^)]+)\)", text)
        self.assertTrue(links)
        for link in links:
            with self.subTest(link):
                if link.startswith("https://"):
                    self.assertTrue(link.startswith("https://github.com/markusheiliger/speckit-factory/blob/main/docs/"))
                    target = ROOT / link.split("/blob/main/", 1)[1].split("#", 1)[0]
                    self.assertTrue(target.is_file(), target)
                else:
                    self.assertNotIn("..", link)
                    self.assertTrue((page.parent / link.split("#", 1)[0]).is_file(), link)

    def test_sync_help_page_is_linked(self):
        page = ROOT / "docs" / "scenarios" / "sync-status-in-ci.md"
        self.assertTrue(page.is_file())
        text = page.read_text(encoding="utf-8")
        self.assertIn('%%{init: {"flowchart": {"curve": "linear"}}}%%', text)
        self.assertIn("https://github.com/markusheiliger/speckit-factory/blob/main/src/factory/github/workflows/"
                      "speckit-sync/README.md", text)
        for source, link in ((ROOT / "docs" / "README.md", "scenarios/sync-status-in-ci.md"),
                             (ROOT / "docs" / "commands" / "prepare.md", "../scenarios/sync-status-in-ci.md"),
                             (ROOT / "docs" / "commands" / "status.md", "../scenarios/sync-status-in-ci.md"),
                             (ROOT / "docs" / "scenarios" / "github-actions-workflows.md", "sync-status-in-ci.md"),
                             (ROOT / "docs" / "scenarios" / "track-spec-status.md", "sync-status-in-ci.md")):
            with self.subTest(source.name):
                self.assertIn(f"]({link}", source.read_text(encoding="utf-8"))


class PrepareInstructionTests(unittest.TestCase):
    """Static prompt checks only; live agent behavior is verified in a consumer project."""

    def setUp(self):
        text = (EXTENSION / "commands" / "prepare.md").read_text(encoding="utf-8")
        self.command = " ".join(text.split())

    def test_instructions_cover_preflight_launch_and_reporting(self):
        for phrase in (
            "Never inspect, create, edit, delete or decide anything about workflow files yourself",
            "never commit, push or change GitHub settings",
            "`workflows/prepare.yml` inside this skill's own folder",
            "Never use a copy under `.specify/`",
            "require `specify` on PATH",
            "Copilot CLI is not required",
            "`git rev-parse --show-toplevel`",
            "contain the `.specify/` directory of an initialized Spec Kit project",
            "If `SPECIFY_INIT_DIR` is set to any other directory, stop",
            "Stop before running anything if any check fails",
            "run exactly once with empty, non-interactive standard input",
            "specify workflow run \"<absolute workflow path>\" --input '<python argument>' --json",
            "specify workflow run \"<absolute workflow path>\" --input '<python argument>' --input force=true --json",
            "Pass no input other than `<python argument>` and `force=true`",
            "do not retry automatically",
            "`.specify/workflows/runs/<run_id>/state.json`",
            "`step_results.apply.status` and `step_results.validate.status` are both `completed`",
            "`step_results.apply.output.data.files`",
            "Never reconstruct it by looking at files",
            "first state the interpreter as `Python: <python value> (<source>)`, then whether force mode "
            "was used (from `step_results.apply.output.data.force`)",
            "`overwritten` (force mode only)",
            "Prepare kept no copy",
            "`git diff`",
            "Do not claim whether files were or were not written",
        ):
            self.assertIn(phrase, self.command)

    def test_arguments_are_empty_or_exactly_force(self):
        for phrase in (
            "Trim the whole argument text, then decide before doing anything else",
            "**Empty**: run Prepare normally",
            "**Exactly `force`** (lowercase, nothing else): run Prepare in force mode",
            "ask no questions",
            "**Anything else** (for example `Force`, `--force` or `force now`): stop before running anything",
            "show the usage `/speckit-factory-prepare [force]`",
            "Files Prepare did not write, paths that are not regular files, and files that change during "
            "the run are still never overwritten",
        ):
            self.assertIn(phrase, self.command)
        self.assertNotIn("Ignore any arguments", self.command)
        self.assertNotIn("Do not pass inputs", self.command)
        self.assertLess(self.command.index("Trim the whole argument text"), self.command.index("## 1. Preflight"))


class TimestampManifestTests(unittest.TestCase):
    def test_hook_runs_the_registered_command_automatically_before_specify(self):
        data = manifest()
        self.assertEqual(data["extension"]["version"], "0.0.0")
        command = next(c for c in data["provides"]["commands"] if c["name"] == "speckit.factory.timestamp")
        self.assertEqual(command["file"], "commands/timestamp.md")
        hook = data["hooks"]["before_specify"]
        self.assertEqual(hook["command"], "speckit.factory.timestamp")
        self.assertIs(hook["optional"], False)

    def test_command_runs_the_bundled_helper_as_python_script(self):
        text = (EXTENSION / "commands" / "timestamp.md").read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(text.split("---")[1])
        self.assertEqual(frontmatter["scripts"], {"py": "scripts/timestamp.py"})
        self.assertTrue((EXTENSION / "scripts" / "timestamp.py").is_file())
        self.assertIn("{SCRIPT}", text)


class TimestampInstructionTests(unittest.TestCase):
    """Static prompt checks only; live agent behavior is verified in a consumer project."""

    def setUp(self):
        text = (EXTENSION / "commands" / "timestamp.md").read_text(encoding="utf-8")
        self.command = " ".join(text.split())

    def test_instructions_cover_outcomes_and_boundaries(self):
        for phrase in (
            "Never create directories or files, write `.specify/feature.json`, or create, switch or rename branches",
            "Do not restate or reinterpret the native specify rules",
            "The skill file named below is the only authority",
            "never compute a timestamp yourself",
            "`explicit_feature_directory` is not null, report outcome `skip`",
            "If `feature_numbering` or `branch_numbering` is `timestamp`, report outcome `error`",
            "do not fall back to local time",
            "Otherwise report outcome `skip`",
            "If it is not timestamp, report outcome `skip`",
            "using `utc_timestamp` as the timestamp prefix",
            "the native command will not generate it when a directory is supplied",
            "TIMESTAMP_OUTCOME=<set|skip|error>",
            "must treat `SPECIFY_FEATURE_DIRECTORY` as explicitly provided and use it as-is",
        ):
            self.assertIn(phrase, self.command)


if __name__ == "__main__":
    unittest.main()

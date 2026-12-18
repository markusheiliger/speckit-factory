import re
import unittest
from pathlib import Path

import yaml

from graduate_harness import load_workflow, walk_steps


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "src" / "factory"
POOLS = {"clarify": 5, "fix_spec": 5, "plan": 6, "tasks": 6, "analyze": 6}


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
        self.assertEqual(graduate["resources"], ["workflows/graduate.yml", "workflows/phase.py"])
        self.assertEqual(set(data["requires"]["commands"]),
                         {"speckit.clarify", "speckit.plan", "speckit.tasks", "speckit.analyze"})
        self.assertIn({"name": "copilot", "required": True}, data["requires"]["tools"])
        self.assertNotIn("workflows", data["provides"])


class GraduateWorkflowStructureTests(unittest.TestCase):
    def setUp(self):
        self.workflow = load_workflow()
        self.steps = steps_by_id(self.workflow["steps"])

    def test_both_loops_allow_six_iterations(self):
        for loop in ("clarify_loop", "graduate_loop"):
            self.assertEqual(self.steps[loop]["type"], "do-while")
            self.assertEqual(self.steps[loop]["max_iterations"], 6)

    def test_graduate_loop_phase_order_and_guards(self):
        body = self.steps["graduate_loop"]["steps"]
        self.assertEqual([s["id"] for s in body],
                         ["fix_spec_round", "plan_round", "tasks", "tasks_check", "tasks_decision",
                          "analyze", "analyze_check", "analyze_decision", "validate_analyze"])
        fix_guard = self.steps["fix_spec_round"]["condition"]
        self.assertTrue(fix_guard.startswith("{{ (steps.analyze.output.stdout != None) and"))
        self.assertIn("'clarify'", fix_guard)
        plan_guard = self.steps["plan_round"]["condition"]
        self.assertTrue(plan_guard.startswith("{{ (steps.analyze.output.stdout == None) or"))
        self.assertIn("['clarify', 'plan']", plan_guard)

    def test_route_and_loop_reads_select_continuation_only_for_analyze_decisions(self):
        decision = "(([steps.analyze.output.stdout | from_json] | map('outcome')) == ['decision'])"
        for step_id in ("fix_spec_round", "plan_round", "validate_analyze"):
            condition = self.steps[step_id]["condition"]
            self.assertIn(f"({decision} and", condition)
            self.assertIn(f"((not {decision}) and", condition)
        self.assertIn(f"({decision} and", self.steps["graduate_loop"]["condition"])

    def test_validate_analyze_is_last_and_fails_closed(self):
        body = self.steps["graduate_loop"]["steps"]
        validate = body[-1]
        self.assertEqual(validate["id"], "validate_analyze")
        self.assertEqual(validate["then"], [])
        self.assertEqual([s["id"] for s in validate["else"]], ["analyze_invalid"])
        self.assertTrue(validate["else"][0]["run"].endswith("&& exit 1"))

    def test_non_phase_shell_steps_only_echo_and_exit(self):
        for step in walk_steps(self.workflow["steps"]):
            if step.get("type") == "shell" and "GRADUATE_PHASE" not in step.get("env", {}):
                for part in step["run"].split("&&"):
                    self.assertRegex(part.strip(), r"^(echo [^\"'|<>%$`^&]*|exit 1)$", step["id"])

    def test_native_phases_use_the_bundled_launcher(self):
        commands = [s for s in walk_steps(self.workflow["steps"]) if "GRADUATE_PHASE" in s.get("env", {})]
        self.assertEqual({s["env"]["GRADUATE_PHASE"] for s in commands},
                         {"clarify", "plan", "tasks", "analyze"})
        self.assertTrue(all(s["type"] == "shell" and "phase.py" in s["run"] for s in commands))
        self.assertTrue(all(s["env"]["GRADUATE_FEATURE"] == "{{ inputs.feature }}" for s in commands))


class GraduateGatePoolTests(unittest.TestCase):
    def setUp(self):
        self.workflow = load_workflow()
        self.gates = [s for s in walk_steps(self.workflow["steps"]) if s.get("type") == "gate"]

    def test_pools_have_28_single_use_gates_bound_to_empty_inputs(self):
        ids = [gate["id"] for gate in self.gates]
        self.assertEqual(len(ids), 28)
        self.assertEqual(len(set(ids)), 28)
        expected = {f"{site}_verdict_{n}" for site, size in POOLS.items() for n in range(1, size + 1)}
        self.assertEqual(set(ids), expected)
        inputs = self.workflow["inputs"]
        for gate in self.gates:
            self.assertEqual(gate["verdict_input"], gate["id"])
            self.assertEqual(inputs[gate["id"]], {"type": "string", "default": ""})
        for site in POOLS:
            self.assertEqual(inputs[f"{site}_answers"], {"type": "string", "default": ""})

    def test_pool_chains_check_gates_in_ascending_order(self):
        steps = steps_by_id(self.workflow["steps"])
        for site, size in POOLS.items():
            node = steps[f"{site}_pick_1"]
            for n in range(1, size + 1):
                self.assertEqual(node["condition"], f"{{{{ steps.{site}_verdict_{n}.output.choice != 'approve' }}}}")
                self.assertEqual(node["then"][0]["id"], f"{site}_verdict_{n}")
                if n < size:
                    node = node["else"][0]
            self.assertIn(node["else"][0]["id"], {"clarify_limit", f"{site}_exhausted"})

    def test_continuations_read_only_their_own_answers(self):
        continuations = {"clarify_apply": "clarify", "fix_spec_apply": "fix_spec", "plan_continue": "plan",
                         "tasks_continue": "tasks", "analyze_continue": "analyze"}
        for step in walk_steps(self.workflow["steps"]):
            if "GRADUATE_PHASE" not in step.get("env", {}):
                continue
            used = set(re.findall(r"inputs\.(\w+)_answers", step["env"]["GRADUATE_ARGS"]))
            expected = {continuations[step["id"]]} if step["id"] in continuations else set()
            self.assertEqual(used, expected, step["id"])


class GraduateSkillInstructionTests(unittest.TestCase):
    """Static prompt checks only; live Copilot behavior is verified in the consumer project (T018)."""

    def setUp(self):
        text = (EXTENSION / "commands" / "graduate.md").read_text(encoding="utf-8")
        self.skill = " ".join(text.split())

    def test_skill_instructions_cover_preflight_consent_and_recovery(self):
        for phrase in (
            "`integration` to be `copilot`",
            "`integration_settings.copilot.parsed_options.skills` to be `true`",
            "workflows/graduate.yml",
            "Never use a copy under `.specify/`",
            "copilot --version",
            "Start only after their explicit consent",
            "confirm that Graduate may regenerate them",
            "send neither a verdict nor a resume",
            "The run stays paused at the same gate",
            "Report it as terminal",
            "Readiness is **unknown**, never ready",
            "`validate_analyze` / `analyze_invalid`",
            "**not ready (clarification)**",
            "Never pick `analyze_continue` only because it exists",
        ):
            self.assertIn(phrase, self.skill)


class PrepareManifestTests(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.safe_load((EXTENSION / "workflows" / "prepare.yml").read_text(encoding="utf-8"))
        self.steps = {step["id"]: step for step in self.workflow["steps"]}

    def test_prepare_skill_bundles_its_workflow_helper_and_github_workflows(self):
        prepare = next(c for c in manifest()["provides"]["commands"] if c["name"] == "speckit.factory.prepare")
        self.assertEqual(prepare["file"], "commands/prepare.md")
        self.assertEqual(prepare["resources"], ["workflows/prepare.yml", "workflows/prepare.py",
                                                "github/workflows/speckit-sync.yml"])
        bundled = sorted(p.relative_to(EXTENSION).as_posix() for p in (EXTENSION / "github").rglob("*")
                         if p.is_file())
        self.assertEqual(bundled, ["github/workflows/speckit-sync.yml"])

    def test_workflow_is_shell_only_and_validates_the_report_through_env(self):
        self.assertEqual(self.workflow["workflow"]["id"], "speckit-factory-prepare")
        self.assertNotIn("integration", self.workflow["workflow"])
        self.assertNotIn("inputs", self.workflow)
        self.assertEqual(list(self.steps), ["apply", "validate"])
        for mode, step in self.steps.items():
            self.assertEqual(step["type"], "shell")
            self.assertEqual(step["output_format"], "json")
            self.assertIn("os.environ['SPECKIT_WORKFLOW_DIR'], 'prepare.py'", step["run"])
            self.assertIn(f"sys.argv=['prepare.py','{mode}']", step["run"])
            self.assertNotIn("{{", step["run"])
        self.assertEqual(self.steps["validate"]["env"], {"PREPARE_REPORT": "{{ steps.apply.output.stdout }}"})

    def test_placeholder_is_manual_only_without_permissions_or_actions(self):
        data = yaml.safe_load((EXTENSION / "github" / "workflows" / "speckit-sync.yml").read_text(encoding="utf-8"))
        triggers = data.get("on", data.get(True))
        self.assertEqual(list(triggers), ["workflow_dispatch"])
        self.assertEqual(data["permissions"], {})
        steps = [step for job in data["jobs"].values() for step in job["steps"]]
        self.assertTrue(steps)
        self.assertTrue(all("uses" not in step for step in steps))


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
            "`python3 --version`",
            "Copilot CLI is not required",
            "`git rev-parse --show-toplevel`",
            "contain the `.specify/` directory of an initialized Spec Kit project",
            "If `SPECIFY_INIT_DIR` is set to any other directory, stop",
            "Stop before running anything if any check fails",
            "run exactly once with empty, non-interactive standard input",
            'specify workflow run "<absolute workflow path>" --json',
            "do not retry automatically",
            "`.specify/workflows/runs/<run_id>/state.json`",
            "`step_results.apply.status` and `step_results.validate.status` are both `completed`",
            "`step_results.apply.output.data.files`",
            "Never reconstruct it by looking at files",
            "Do not claim whether files were or were not written",
        ):
            self.assertIn(phrase, self.command)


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

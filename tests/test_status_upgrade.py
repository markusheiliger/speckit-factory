import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "src" / "factory" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import upgrade


class UpgradePreflightTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name).resolve()
        (self.root / ".specify").mkdir()

    def write_hooks(self):
        hooks = {
            event: [{
                "extension": "factory",
                "command": "speckit.factory.status",
                "enabled": True,
                "optional": False,
                "condition": None,
            }]
            for event in upgrade.STATUS_EVENTS
        }
        config = self.root / ".specify" / "extensions.yml"
        config.write_text(
            yaml.safe_dump(
                {
                    "installed": ["factory"],
                    "settings": {"auto_execute_hooks": True},
                    "hooks": hooks,
                },
                sort_keys=False,
            ),
            encoding="utf-8",
        )
        return config

    def write_commands(self, directory, skills, generated_heading=True):
        directory.mkdir(parents=True, exist_ok=True)
        source_path = ROOT / "src" / "factory" / "commands" / "status.md"
        source = source_path.read_text(encoding="utf-8")
        _, source_body = upgrade._frontmatter_body(source, source_path)
        source_body = source_body.strip()
        source_body = source_body.replace(
            "{SCRIPT}", "python .specify/extensions/factory/scripts/status.py"
        )
        if skills:
            status_path = directory / "speckit-factory-status" / "SKILL.md"
            status_path.parent.mkdir()
            generated_body = (
                "\n# Factory Status Skill\n\n" + source_body
                if generated_heading else "\n" + source_body
            )
            status_path.write_text(
                "---\n"
                "name: speckit-factory-status\n"
                "description: Apply Factory lifecycle status or report artifact freshness.\n"
                "compatibility: Requires spec-kit project structure\n"
                "metadata:\n"
                "  author: Markus Heiliger\n"
                "  source: extension:factory\n"
                "  version: 0.0.0\n"
                "---\n" + generated_body,
                encoding="utf-8",
            )
        else:
            status_path = directory / "speckit.factory.status.md"
            status_path.write_text(
                "---\ndescription: Factory Status\n---\n\n\n"
                "<!-- Extension: factory -->\n<!-- Config: .specify/extensions/factory/ -->\n"
                + source_body,
                encoding="utf-8",
            )
        for command in set(upgrade.CORE_COMMANDS.values()):
            if skills:
                path = directory / f"speckit-{command}" / "SKILL.md"
                path.parent.mkdir(parents=True, exist_ok=True)
            else:
                path = directory / f"speckit.{command}.md"
            events = [
                event for event, name in upgrade.CORE_COMMANDS.items() if name == command
            ]
            path.write_text("\n".join(f"hooks.{event}" for event in events), encoding="utf-8")

    def test_verifies_all_mandatory_status_routes(self):
        config = self.write_hooks()

        upgrade._verify_hooks(self.root)

        data = yaml.safe_load(config.read_text(encoding="utf-8"))
        for event in ("after_plan", "before_analyze"):
            with self.subTest(event=event):
                broken = {**data, "hooks": {
                    **data["hooks"], event: [{**data["hooks"][event][0], "command": "speckit.factory.other"}],
                }}
                config.write_text(yaml.safe_dump(broken), encoding="utf-8")
                with self.assertRaisesRegex(upgrade.UpgradeError, event):
                    upgrade._verify_hooks(self.root)

    def test_preflight_yaml_subset_does_not_import_pyyaml(self):
        self.write_hooks()
        original_import = __import__

        def without_yaml(name, *args, **kwargs):
            if name == "yaml":
                raise ModuleNotFoundError("PyYAML intentionally unavailable")
            return original_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=without_yaml):
            upgrade._verify_hooks(self.root)
            self.assertEqual(
                upgrade._extension_metadata(ROOT / "src" / "factory" / "extension.yml"),
                {"id": "factory", "version": "0.0.0"},
            )

    def test_reads_copilot_skill_invocation_and_core_handoffs(self):
        directory = self.root / ".github" / "skills"
        self.write_commands(directory, skills=True)

        upgrade._verify_invocation(
            self.root, ROOT / "src" / "factory", {"status": "ok", "default_integration": "copilot"}
        )

        (directory / "speckit-plan" / "SKILL.md").write_text("stale", encoding="utf-8")
        with self.assertRaises(upgrade.UpgradeError):
            upgrade._verify_invocation(
                self.root, ROOT / "src" / "factory",
                {"status": "ok", "default_integration": "copilot"},
            )

    def test_rejects_stale_rendered_status_skill(self):
        directory = self.root / ".github" / "skills"
        self.write_commands(directory, skills=True)
        path = directory / "speckit-factory-status" / "SKILL.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "Do not resolve or modify the active selection.",
                "Switch the active feature before processing explicit IDs.",
            ),
            encoding="utf-8",
        )

        with self.assertRaises(upgrade.UpgradeError):
            upgrade._verify_invocation(
                self.root, ROOT / "src" / "factory",
                {"status": "ok", "default_integration": "copilot"},
            )

    def test_supports_generic_command_and_skills_layouts_in_custom_directories(self):
        for skills in (False, True):
            with self.subTest(skills=skills):
                directory = self.root / ("custom-skills" if skills else "custom-commands")
                self.write_commands(directory, skills, generated_heading=False)
                report = {
                    "status": "warning",
                    "default_integration": {
                        "key": "generic", "commands_dir": directory.relative_to(self.root).as_posix(),
                        "skills": skills,
                    },
                }

                upgrade._verify_invocation(self.root, ROOT / "src" / "factory", report)

    def test_reads_generic_layout_from_recorded_integration_state(self):
        # Mirrors Spec Kit v1.4.8: the status report names only the integration key and the
        # options live in .specify/integration.json under integration_settings.
        report = {"status": "ok", "default_integration": "generic"}
        state = self.root / ".specify" / "integration.json"
        for skills in (False, True):
            with self.subTest(skills=skills):
                directory = self.root / ".myagent" / ("skills" if skills else "commands")
                self.write_commands(directory, skills, generated_heading=False)
                options = {"commands_dir": directory.relative_to(self.root).as_posix()}
                if skills:
                    options["skills"] = True
                state.write_text(json.dumps({
                    "integration_state_schema": 1, "integration": "generic",
                    "default_integration": "generic",
                    "integration_settings": {"generic": {"parsed_options": options}},
                }), encoding="utf-8")

                upgrade._verify_invocation(self.root, ROOT / "src" / "factory", report)

        state.write_text(json.dumps({
            "integration_state_schema": 2, "default_integration": "generic",
            "integration_settings": {"generic": {"parsed_options": options}},
        }), encoding="utf-8")
        with self.assertRaises(upgrade.UpgradeError):
            upgrade._verify_invocation(self.root, ROOT / "src" / "factory", report)

    def test_rejects_unverifiable_active_integration(self):
        with self.assertRaises(upgrade.UpgradeError):
            upgrade._default_integration({"status": "ok", "default_integration": "unknown-agent"})


if __name__ == "__main__":
    unittest.main()

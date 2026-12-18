import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "src" / "factory"
MANIFEST_PATH = EXTENSION / "extension.yml"
STATUS_EVENTS = (
    "before_plan", "before_tasks", "after_specify", "after_clarify", "after_plan",
    "after_tasks", "after_analyze", "after_implement", "after_converge",
)


class StatusHookManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest_text = MANIFEST_PATH.read_text(encoding="utf-8")
        self.manifest = yaml.safe_load(self.manifest_text)

    def test_status_hooks_use_one_registered_command_and_preserve_timestamp(self):
        hooks = self.manifest["hooks"]
        self.assertCountEqual(hooks, (*STATUS_EVENTS, "before_specify"))
        for event in STATUS_EVENTS:
            with self.subTest(event=event):
                declarations = re.findall(rf"(?m)^  {re.escape(event)}:\s*$", self.manifest_text)
                self.assertEqual(len(declarations), 1)
                self.assertEqual(hooks[event]["command"], "speckit.factory.status")
                self.assertIs(hooks[event]["optional"], False)
        self.assertEqual(hooks["before_specify"]["command"], "speckit.factory.timestamp")
        self.assertIs(hooks["before_specify"]["optional"], False)
        command, = (
            command for command in self.manifest["provides"]["commands"]
            if command["name"].startswith("speckit.factory.status")
        )
        self.assertEqual(command["name"], "speckit.factory.status")
        self.assertTrue((EXTENSION / command["file"]).is_file())

    def test_lifecycle_instructions_require_evidence_and_report_skips(self):
        text = (EXTENSION / "commands" / "status.md").read_text(encoding="utf-8").lower()
        for phrase in ("successful", "ambiguous", "resolved", "spec.md", "skipped", "diagnostic",
                       "save_confirmation", "before the final ordinary native save", "starts a new attempt"):
            self.assertIn(phrase, text)

    def test_direct_command_dispatches_targets_and_not_hook_modes(self):
        text = (EXTENSION / "commands" / "status.md").read_text(encoding="utf-8")
        public = text.split("## Direct user invocation", 1)[1].split("## Before native", 1)[0]
        self.assertIn('{"spec_ids":[', public)
        self.assertIn('{"feature_dir":', public)
        self.assertIn("Do not resolve or modify the active selection", public)
        self.assertIn("show the public\nusage and stop without running the helper", public)
        self.assertNotIn("{SCRIPT} revalidate", text)

    def test_graduate_finalizes_after_workflow_without_changing_captured_json(self):
        text = (EXTENSION / "commands" / "graduate.md").read_text(encoding="utf-8")
        self.assertIn("invoke `/speckit-factory-status`", text)
        self.assertIn("outside all captured native command outputs", text)
        self.assertIn("exactly one valid JSON object", text)


if __name__ == "__main__":
    unittest.main()

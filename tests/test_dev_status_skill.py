import copy
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".github" / "skills" / "dev-spec-status" / "SKILL.md"
EXTENSIONS = ROOT / ".specify" / "extensions.yml"
AGENTS = ROOT / "AGENTS.md"
GENERATED_SKILLS = ROOT / ".github" / "skills"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def lifecycle_events() -> set[str]:
    events = set()
    for skill in GENERATED_SKILLS.glob("speckit-*/SKILL.md"):
        events.update(re.findall(r"hooks\.((?:before|after)_[a-z]+)\b", read(skill)))
    return events


def hook_config_violations(config: dict, events: set[str]) -> list[str]:
    violations = []
    if not isinstance(config, dict):
        return ["configuration is not a mapping"]
    if config.get("installed") != []:
        violations.append(f"installed must be [], got {config.get('installed')!r}")
    if config.get("settings") != {"auto_execute_hooks": True}:
        violations.append(f"settings changed: {config.get('settings')!r}")
    hooks = config.get("hooks")
    if not isinstance(hooks, dict):
        return violations + ["hooks is not a mapping"]
    for event in sorted(events - hooks.keys()):
        violations.append(f"missing event {event}")
    for event in sorted(hooks.keys() - events):
        violations.append(f"unexpected event {event}")
    for event, entries in sorted(hooks.items()):
        if not isinstance(entries, list) or len(entries) != 1:
            violations.append(f"{event}: expected exactly one hook entry")
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict):
                violations.append(f"{event}: entry is not a mapping")
                continue
            if entry.get("extension") != "dev":
                violations.append(f"{event}: extension {entry.get('extension')!r} is not 'dev'")
            if entry.get("command") != "dev-spec-status":
                violations.append(f"{event}: command {entry.get('command')!r} is not allowed")
            if entry.get("enabled") is not True:
                violations.append(f"{event}: hook is not enabled")
            if entry.get("optional") is not False:
                violations.append(f"{event}: hook is not mandatory")
            if entry.get("condition"):
                violations.append(f"{event}: condition is not allowed")
            if "factory" in str(entry).lower():
                violations.append(f"{event}: Factory entry")
    return violations


def frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not match:
        return {}
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and not line.startswith((" ", "\t")):
            fields[key.strip()] = value.strip().strip('"')
    return fields


class SkillContractTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SKILL.is_file(), f"missing {SKILL.relative_to(ROOT)}")
        self.text = read(SKILL)

    def test_frontmatter_and_location(self):
        fields = frontmatter(self.text)
        self.assertEqual(fields.get("name"), "dev-spec-status")
        self.assertTrue(fields.get("description"))
        self.assertFalse(fields["name"].startswith("speckit-"))
        self.assertEqual(list((ROOT / "src" / "factory").rglob("*dev-spec-status*")), [])

    def test_invocation_boundary(self):
        self.assertEqual(len(re.findall(r"src/factory/scripts/status\.py evaluate", self.text)), 1)
        self.assertIn('{"spec_ids":', self.text)
        self.assertIsNone(re.search(r"status\.py\s+(begin|read|measure|complete)\b", self.text))
        self.assertNotIn("feature_dir", self.text)
        self.assertNotIn("/speckit-factory-status", self.text)

    def test_stated_prohibitions(self):
        section = self.text.split("## Prohibitions", 1)
        self.assertEqual(len(section), 2, "missing Prohibitions section")
        prohibitions = section[1].split("\n## ", 1)[0]
        for phrase in ("other modes", "evidence", ".specify/factory/", "hooks",
                       ".specify/feature.json", "Git"):
            self.assertIn(phrase, prohibitions)

    def test_empty_input_stops_with_usage(self):
        self.assertRegex(self.text, r"(?is)no\s+spec\s+IDs.*usage.*stop")

    def test_ready_wording_matches_v2_4_0(self):
        section = self.text.split("## Status without evidence", 1)[1].split("\n## ", 1)[0]
        section = re.sub(r"\s+", " ", section)
        self.assertRegex(section, r"(?i)pre-implementation events.{0,80}author-set `Ready` is "
                                  r"demoted to `Draft`")
        self.assertRegex(section, r"(?i)`Ready` arises only through FR-004a")
        self.assertNotIn("only when that demotion is intended", section)

    def test_failure_reports_without_correction_or_retry(self):
        self.assertRegex(self.text, r"(?is)message.*no\s+correction.*do\s+not\s+retry")

    def hook_section(self) -> str:
        parts = self.text.split("## Hook invocation", 1)
        self.assertEqual(len(parts), 2, "missing Hook invocation section")
        return re.sub(r"\s+", " ", parts[1].split("\n## ", 1)[0])

    def test_hook_invocation_targets_resolved_spec(self):
        section = self.hook_section()
        for pattern in (
            r"EXECUTE_COMMAND: dev-spec-status",
            r"triggering command.{0,80}resolved",
            r"argument",
            r"\.specify/feature\.json.{0,80}branch.{0,80}open file",
            r"prefix.{0,60}event",
            r"(always )?return(s)? control to the triggering command",
        ):
            self.assertRegex(section, re.compile(pattern, re.I))

    def test_hook_invocation_skips_without_spec(self):
        section = self.hook_section()
        for pattern in (
            r"`before_specify`",
            r"`before_constitution`",
            r"`after_constitution`",
            r"no (single )?(resolved|target) spec",
            r"dev-spec-status: skipped \(no spec in scope for <event>\)",
            r"`after_specify`.{0,80}newly created spec",
        ):
            self.assertRegex(section, re.compile(pattern, re.I))


class ExtensionsConfigTests(unittest.TestCase):
    def setUp(self):
        self.text = read(EXTENSIONS)

    def test_only_approved_status_hooks(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed")
        events = lifecycle_events()
        self.assertEqual(len(events), 18)
        config = yaml.safe_load(self.text)
        self.assertEqual(hook_config_violations(config, events), [])

    def test_no_factory_text(self):
        self.assertNotIn("factory", self.text.lower())
        self.assertRegex(self.text, r"(?m)^installed: \[\]\r?$")
        self.assertRegex(self.text, r"(?m)^settings:\r?\n  auto_execute_hooks: true\r?$")


class HookConfigViolationTests(unittest.TestCase):
    def setUp(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed")
        self.config = yaml.safe_load(read(EXTENSIONS))
        self.events = lifecycle_events()

    def assert_violation(self, mutate, expected):
        config = copy.deepcopy(self.config)
        mutate(config)
        violations = hook_config_violations(config, self.events)
        self.assertTrue(any(expected in v for v in violations), violations)

    def test_factory_entry(self):
        self.assert_violation(lambda c: c["hooks"]["after_implement"].append(
            {"extension": "factory", "command": "speckit.factory.status", "enabled": True,
             "optional": False}), "exactly one hook entry")
        self.assert_violation(lambda c: c["hooks"]["after_implement"][0].update(
            extension="factory"), "Factory entry")

    def test_other_command(self):
        self.assert_violation(lambda c: c["hooks"]["after_plan"].append(
            {"extension": "dev", "command": "dev-other", "enabled": True, "optional": False}),
            "exactly one hook entry")
        self.assert_violation(lambda c: c["hooks"]["after_plan"][0].update(command="dev-other"),
                              "is not allowed")

    def test_missing_event(self):
        self.assert_violation(lambda c: c["hooks"].pop("before_tasks"), "missing event before_tasks")

    def test_extra_event(self):
        self.assert_violation(
            lambda c: c["hooks"].__setitem__(
                "after_taskstoissues", copy.deepcopy(c["hooks"]["after_tasks"])),
            "unexpected event after_taskstoissues")

    def test_condition(self):
        self.assert_violation(lambda c: c["hooks"]["before_plan"][0].update(condition="x"),
                              "condition is not allowed")

    def test_installed_extension(self):
        self.assert_violation(lambda c: c.__setitem__("installed", ["dev"]), "installed must be []")


class AgentGuidanceTests(unittest.TestCase):
    def setUp(self):
        text = read(AGENTS)
        match = re.search(r"(?ms)^## Spec Status evaluation\n(.*?)(?=^## |\Z)", text)
        self.assertIsNotNone(match, "missing '## Spec Status evaluation' section in AGENTS.md")
        self.section = re.sub(r"\s+", " ", match.group(1))

    def test_documents_hook_driven_status(self):
        for pattern in (
            r"dev-spec-status",
            r"spec IDs?",
            r"every (Spec Kit )?lifecycle event",
            r"no spec in scope.{0,120}skipped|skipped.{0,80}no spec",
            r"`Draft` → `Completed`",
            r"`Ready` only through FR-004a",
            r"author-set .{0,40}`Ready` .{0,80}demoted",
            r"on demand",
            r"v2\.4\.0",
            r"bounded exception",
            r"not (a )?validation of Factory",
            r"no Factory hooks",
        ):
            self.assertRegex(self.section, re.compile(pattern, re.I))
        self.assertNotRegex(self.section, r"(?i)stays author-set")


if __name__ == "__main__":
    unittest.main()

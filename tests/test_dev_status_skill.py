import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".github" / "skills" / "dev-spec-status" / "SKILL.md"
EXTENSIONS = ROOT / ".specify" / "extensions.yml"
AGENTS = ROOT / "AGENTS.md"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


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

    def test_failure_reports_without_correction_or_retry(self):
        self.assertRegex(self.text, r"(?is)message.*no\s+correction.*do\s+not\s+retry")


class ExtensionsConfigTests(unittest.TestCase):
    def setUp(self):
        self.text = read(EXTENSIONS)

    def test_parses_with_factory_free_normalized_state(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed")
        config = yaml.safe_load(self.text)
        self.assertEqual(config["installed"], [])
        self.assertEqual(config["hooks"], {})
        self.assertIs(config["settings"]["auto_execute_hooks"], True)

    def test_settings_preserved_and_no_factory_text(self):
        self.assertRegex(self.text, r"(?m)^settings:\n  auto_execute_hooks: true$")
        self.assertRegex(self.text, r"(?m)^installed: \[\]$")
        self.assertRegex(self.text, r"(?m)^hooks: \{\}$")
        self.assertNotIn("factory", self.text.lower())


class AgentGuidanceTests(unittest.TestCase):
    def setUp(self):
        text = read(AGENTS)
        match = re.search(r"(?ms)^## Spec Status evaluation\n(.*?)(?=^## |\Z)", text)
        self.assertIsNotNone(match, "missing '## Spec Status evaluation' section in AGENTS.md")
        self.section = re.sub(r"\s+", " ", match.group(1))

    def test_documents_each_fr009_item(self):
        for pattern in (
            r"dev-spec-status",
            r"spec IDs?",
            r"/speckit-implement",
            r"/speckit-converge",
            r"exactly that spec's ID",
            r"`Ready` before implementation starts stays author-set",
            r"demote[sd]? .*`Draft`",
            r"bounded exception",
            r"not (a )?validation of Factory",
            r"no Factory hooks",
        ):
            self.assertRegex(self.section, re.compile(pattern, re.I))


if __name__ == "__main__":
    unittest.main()

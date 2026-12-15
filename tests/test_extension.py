import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "src" / "speckit-factory"


class ExtensionScaffoldTests(unittest.TestCase):
    def test_manifest_registers_existing_namespaced_command(self):
        manifest = (EXTENSION / "extension.yml").read_text()
        extension_id = re.search(r'^  id: "([^"]+)"$', manifest, re.MULTILINE).group(1)
        command = re.search(r'^    - name: "([^"]+)"$', manifest, re.MULTILINE).group(1)
        command_file = re.search(r'^      file: "([^"]+)"$', manifest, re.MULTILINE).group(1)

        self.assertRegex(extension_id, r"^[a-z][a-z0-9-]*$")
        self.assertEqual(command, f"speckit.{extension_id}.hello")
        self.assertTrue((EXTENSION / command_file).is_file())

    def test_release_workflow_packages_the_extension_directory(self):
        workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text()

        self.assertIn("src/speckit-factory/extension.yml", workflow)
        self.assertIn("cp -R src/speckit-factory/.", workflow)
        self.assertIn('cp LICENSE "$package/LICENSE"', workflow)


if __name__ == "__main__":
    unittest.main()

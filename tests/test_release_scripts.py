import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".github" / "scripts"
BASH = shutil.which("bash")


def _tools_available():
    if not BASH:
        return False
    probe = subprocess.run([BASH, "-c", "command -v zip && command -v unzip"], capture_output=True)
    return probe.returncode == 0


TOOLS = _tools_available()
SKIP_REASON = "release script tests need bash, zip and unzip on PATH"
if not TOOLS:
    print(f"SKIP test_release_scripts: {SKIP_REASON}")


def run(script, *args, cwd):
    return subprocess.run([BASH, f".github/scripts/{script}", *args], cwd=cwd,
                          capture_output=True, text=True)


@unittest.skipUnless(TOOLS, SKIP_REASON)
class VersionScriptTests(unittest.TestCase):
    def version(self, *args):
        return run("version.sh", *args, cwd=ROOT)

    def test_validate_accepts_major_minor_build(self):
        for value in ("0.0.1", "12.0.7"):
            self.assertEqual(self.version("validate", value).returncode, 0, value)

    def test_validate_rejects_other_formats(self):
        for value in ("0.1", "v0.1.0", "0.1.0-dev.1", ""):
            result = self.version("validate", value)
            self.assertNotEqual(result.returncode, 0, value)
            self.assertIn("error", result.stderr)

    def test_next_minor_resets_build(self):
        self.assertEqual(self.version("next-minor", "0.0.7").stdout.strip(), "0.1.0")
        self.assertEqual(self.version("next-minor", "1.9.3").stdout.strip(), "1.10.0")

    def test_packaged_reads_manifest_version_from_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "fixture.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("extension.yml", 'schema_version: "1.0"\nextension:\n  id: "x"\n  version: "1.2.3"\n')
            result = self.version("packaged", str(archive))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "1.2.3")

    def test_unknown_command_fails(self):
        self.assertNotEqual(self.version("bump", "0.0.1").returncode, 0)


@unittest.skipUnless(TOOLS, SKIP_REASON)
class PackageScriptTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        shutil.copytree(ROOT / "src" / "factory", self.repo / "src" / "factory",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(SCRIPTS, self.repo / ".github" / "scripts")
        shutil.copy(ROOT / "LICENSE", self.repo / "LICENSE")
        self.manifest = self.repo / "src" / "factory" / "extension.yml"

    def tearDown(self):
        self._tmp.cleanup()

    def package(self, version, env=None):
        return subprocess.run([BASH, ".github/scripts/package.sh", version, "out.zip"], cwd=self.repo,
                              capture_output=True, text=True, env=env)

    def test_inherited_zip_option_variables_are_ignored(self):
        env = dict(os.environ, ZIP="dist/speckit-factory.zip", ZIPOPT="-x")
        result = self.package("0.0.4", env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.repo / "out.zip").is_file())

    def test_package_contains_extension_and_license_with_stamped_version(self):
        before = self.manifest.read_bytes()
        source = self.repo / "src" / "factory"
        expected = {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()} | {"LICENSE"}
        cache = source / "scripts" / "__pycache__"
        cache.mkdir()
        (cache / "timestamp.cpython-312.pyc").write_bytes(b"test cache")

        result = self.package("0.0.4")
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(self.repo / "out.zip") as zf:
            names = {n for n in zf.namelist() if not n.endswith("/")}
            manifest = yaml.safe_load(zf.read("extension.yml"))
        self.assertEqual(names, expected)
        self.assertTrue({"commands/prepare.md", "workflows/prepare.yml", "workflows/prepare.py",
                         "github/workflows/speckit-sync.yml"} <= names)
        self.assertFalse(any(name.startswith(".specify/") for name in names))

        packaged = run("version.sh", "packaged", "out.zip", cwd=self.repo)
        self.assertEqual(packaged.stdout.strip(), "0.0.4", packaged.stderr)
        self.assertEqual(self.manifest.read_bytes(), before)
        self.assertEqual(manifest["extension"]["id"], "factory")

    def test_fails_without_placeholder_line(self):
        text = self.manifest.read_text(encoding="utf-8").replace('  version: "0.0.0"', '  version: "0.3.0"')
        self.manifest.write_text(text, encoding="utf-8")
        result = self.package("0.0.4")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('version: "0.0.0"', result.stderr)
        self.assertFalse((self.repo / "out.zip").exists())

    def test_fails_for_invalid_version(self):
        result = self.package("v0.0.4")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.repo / "out.zip").exists())


if __name__ == "__main__":
    unittest.main()

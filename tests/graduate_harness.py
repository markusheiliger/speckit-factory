"""Stub-workflow harness for the graduate workflow (structural evidence only).

Derives a copy of the shipped workflow in a temporary consumer project, replaces each native
command step with a fixture dispatcher call and runs it with the real Spec Kit CLI.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "src" / "factory" / "workflows" / "graduate.yml"
DISPATCHER = Path(__file__).resolve().parent / "graduate_dispatch.py"
SPECKIT_MINIMUM = (1, 4, 8)


def load_workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def walk_steps(steps):
    """Yield every step mapping, including nested loop and branch bodies."""
    for step in steps or []:
        yield step
        for key in ("steps", "then", "else"):
            yield from walk_steps(step.get(key))


def launcher(key: str, shell: str) -> str:
    if shell == "cmd":
        return f'"%GRADUATE_TEST_PYTHON%" graduate_dispatch.py {key}'
    return f'"$GRADUATE_TEST_PYTHON" graduate_dispatch.py {key}'


def _stub(steps, shell):
    for index, step in enumerate(steps or []):
        if "GRADUATE_PHASE" in step.get("env", {}):
            steps[index] = {
                "id": step["id"],
                "type": "shell",
                "run": launcher(step["id"], shell),
                "env": {"GRADUATE_ARGS": step["env"]["GRADUATE_ARGS"]},
            }
        else:
            for key in ("steps", "then", "else"):
                _stub(step.get(key), shell)


def derive_workflow(shell: str) -> dict:
    workflow = copy.deepcopy(load_workflow())
    _stub(workflow["steps"], shell)
    return workflow


def specify_executable() -> str | None:
    return shutil.which("specify")


def speckit_version(executable: str) -> tuple[int, ...] | None:
    result = subprocess.run([executable, "version"], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", env=_utf8_env())
    for token in result.stdout.replace("v", " ").split():
        parts = token.strip().split(".")
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            return tuple(int(p) for p in parts)
    return None


def require_speckit(test: unittest.TestCase) -> str:
    executable = specify_executable()
    if executable is None:
        test.skipTest("Spec Kit CLI 'specify' is not on PATH; harness tests did not run")
    version = speckit_version(executable)
    if version is None or version < SPECKIT_MINIMUM:
        test.skipTest(f"Spec Kit {SPECKIT_MINIMUM} or later is required; found {version}")
    return executable


def _utf8_env() -> dict:
    return {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


class GraduateRun:
    """One temporary consumer project running the derived workflow."""

    def __init__(self, executable: str, fixtures: dict[str, list], shell: str | None = None, mutate=None):
        self.executable = executable
        self.shell = shell or ("cmd" if os.name == "nt" else "sh")
        self._tmp = tempfile.TemporaryDirectory()
        self.project = Path(self._tmp.name)
        (self.project / ".specify").mkdir()
        self.fixtures = self.project / "fixtures"
        self.fixtures.mkdir()
        shutil.copy(DISPATCHER, self.project / "graduate_dispatch.py")
        for key, queue in fixtures.items():
            (self.fixtures / f"{key}.json").write_text(json.dumps(queue), encoding="utf-8")
        self.workflow = self.project / "graduate.yml"
        derived = derive_workflow(self.shell)
        if mutate is not None:
            mutate(derived)
        self.workflow.write_text(yaml.safe_dump(derived, sort_keys=False, width=10000), encoding="utf-8")
        self.run_id: str | None = None
        self.result: dict = {}

    def close(self):
        self._tmp.cleanup()

    def _env(self) -> dict:
        return {**_utf8_env(), "GRADUATE_TEST_PYTHON": sys.executable,
                "GRADUATE_FIXTURES": str(self.fixtures)}

    def _invoke(self, args: list[str]) -> dict:
        proc = subprocess.run([self.executable, *args, "--json"], input="", capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              cwd=self.project, env=self._env(), timeout=600)
        try:
            self.result = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise AssertionError(
                f"specify returned no JSON (exit {proc.returncode}): {proc.stdout}\n{proc.stderr}") from exc
        self.run_id = self.result.get("run_id", self.run_id)
        return self.result

    def start(self, feature: str = "specs/001-demo", **inputs: str) -> dict:
        args = ["workflow", "run", str(self.workflow), "--input", f"feature={feature}"]
        for key, value in inputs.items():
            args += ["--input", f"{key}={value}"]
        return self._invoke(args)

    def status_report(self) -> dict:
        proc = subprocess.run([self.executable, "workflow", "status", self.run_id, "--json"], input="",
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              cwd=self.project, env=self._env(), timeout=120)
        return json.loads(proc.stdout)

    def resume(self, **inputs: str) -> dict:
        args = ["workflow", "resume", self.run_id]
        for key, value in inputs.items():
            args += ["--input", f"{key}={value}"]
        return self._invoke(args)

    def answer(self, gate: str, answers_input: str, answers: dict) -> dict:
        payload = json.dumps({"gate": gate, "answers": answers}, ensure_ascii=False)
        return self.resume(**{gate: "approve", answers_input: payload})

    @property
    def status(self) -> str:
        return self.result.get("status")

    @property
    def pending_gate(self) -> str | None:
        step = self.result.get("current_step_id") or ""
        parts = step.split(":")
        return parts[1] if len(parts) == 3 else step or None

    def dispatches(self) -> list[dict]:
        log = self.fixtures / "dispatch.log"
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def keys(self) -> list[str]:
        return [entry["key"] for entry in self.dispatches()]

    def state(self) -> dict:
        path = self.project / ".specify" / "workflows" / "runs" / self.run_id / "state.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def step_ran(self, step_id: str) -> bool:
        return step_id in self.state()["step_results"]

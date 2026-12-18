"""End-to-end harness for the graduate workflow with scripted phase outcomes.

Derives a copy of the shipped workflow in a temporary consumer project, replaces only the phase
step with the fixture dispatcher, runs it with the real Spec Kit CLI, and calls the real
controller (graduate.py) the way the Graduate command does.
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

import python_candidates

AUTO = object()
ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / "src" / "factory" / "workflows"
WORKFLOW = WORKFLOWS / "graduate.yml"
CONTROLLER = WORKFLOWS / "graduate.py"
DISPATCHER = Path(__file__).resolve().parent / "graduate_dispatch.py"
SPECKIT_MINIMUM = (1, 4, 8)
FEATURE = "specs/001-demo"


def load_workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def walk_steps(steps):
    """Yield every step mapping, including nested loop and branch bodies."""
    for step in steps or []:
        yield step
        for key in ("steps", "then", "else"):
            yield from walk_steps(step.get(key))


def derive_workflow(max_iterations: int | None = None) -> dict:
    """The shipped workflow with only the phase step's command replaced by the test double."""
    workflow = copy.deepcopy(load_workflow())
    phase = next(s for s in walk_steps(workflow["steps"]) if s.get("id") == "phase")
    phase["run"] = "{{ inputs.python }} graduate_dispatch.py"
    if max_iterations:
        next(s for s in workflow["steps"] if s["id"] == "drive")["max_iterations"] = max_iterations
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
    """One temporary consumer project, graduated by repeated workflow runs like the command does."""

    def __init__(self, executable: str, fixtures: dict[str, list], *, consent: bool = True,
                 max_iterations: int | None = None, artifacts=()):
        self.executable = executable
        self._tmp = tempfile.TemporaryDirectory()
        self.project = Path(self._tmp.name)
        (self.project / ".specify").mkdir()
        feature = self.project / FEATURE
        feature.mkdir(parents=True)
        (feature / "spec.md").write_text("# Spec\n", encoding="utf-8")
        for name in artifacts:
            (feature / name).write_text(f"# {name}\n", encoding="utf-8")
        self.fixtures = self.project / "fixtures"
        self.fixtures.mkdir()
        self.queue(fixtures)
        bundle = self.project / "skill" / "workflows"
        bundle.mkdir(parents=True)
        shutil.copy(CONTROLLER, bundle / "graduate.py")
        shutil.copy(DISPATCHER, self.project / "graduate_dispatch.py")
        self.workflow = bundle / "graduate.yml"
        self.workflow.write_text(
            yaml.safe_dump(derive_workflow(max_iterations), sort_keys=False, width=10000),
            encoding="utf-8")
        self.result: dict = {}
        self.runs: list[dict] = []
        if consent:
            self.controller("consent", "grant")

    def close(self):
        self._tmp.cleanup()

    def queue(self, fixtures: dict[str, list]) -> None:
        for phase, items in fixtures.items():
            path = self.fixtures / f"{phase}.json"
            existing = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
            path.write_text(json.dumps(existing + list(items)), encoding="utf-8")

    def _env(self, extra: dict | None = None) -> dict:
        base = {k: v for k, v in _utf8_env().items() if k not in python_candidates.OVERRIDES}
        return {**base, "GRADUATE_FIXTURES": str(self.fixtures), **(extra or {})}

    def controller(self, *args: str, check: bool = True, env: dict | None = None) -> dict:
        proc = subprocess.run([sys.executable, str(CONTROLLER), *args], input="", capture_output=True,
                              text=True, encoding="utf-8", cwd=self.project, env=self._env(env), timeout=60)
        result = json.loads(proc.stdout)
        if check and proc.returncode:
            raise AssertionError(f"controller {args} failed: {result}")
        return result

    def start(self, holder: str = "", env: dict | None = None, python: str | None | object = AUTO,
              **inputs: str) -> dict:
        """One `specify workflow run`, as the command starts it.

        `python` is an allowed input value, AUTO for the candidate the command would select on this
        machine, or None to pass no `python` input.
        """
        args = ["workflow", "run", str(self.workflow), "--input", f"feature={FEATURE}"]
        if python is AUTO:
            candidate = python_candidates.select(self.project, self._env(env))
            if candidate is None:
                raise unittest.SkipTest("no candidate interpreter runs Python 3 on this machine")
            python = candidate.value
        if python is not None:
            args += ["--input", python_candidates.cli_argument(python)]
        if holder:
            args += ["--input", f"holder={holder}"]
        for key, value in inputs.items():
            args += ["--input", f"{key}={value}"]
        proc = subprocess.run([self.executable, *args, "--json"], input="", capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              cwd=self.project, env=self._env(env), timeout=600)
        try:
            self.result = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise AssertionError(
                f"specify returned no JSON (exit {proc.returncode}): {proc.stdout}\n{proc.stderr}") from exc
        self.runs.append(self.result)
        if holder and self.result.get("status") != "completed":
            self.controller("end", "--feature", FEATURE, "--holder", holder, check=False)
        return self.result

    def status(self) -> dict:
        return self.controller("status", "--feature", FEATURE)

    def answer(self, answers: dict, check: bool = True) -> dict:
        payload = json.dumps({"answers": answers}, ensure_ascii=False)
        return self.controller("answer", "--feature", FEATURE, "--payload", payload, check=check)

    def graduate(self, answers=None, limit: int = 40, python=AUTO, env: dict | None = None,
                 **inputs: str) -> dict:
        """Run and answer until the graduation stops, as the command does.

        `answers` maps a phase to a list of answer dicts used in order; without one, questions stay
        pending and the loop stops. `python` and `env` apply to every run.
        """
        queues = {phase: list(items) for phase, items in (answers or {}).items()}
        for attempt in range(limit):
            self.start(holder=f"run-{len(self.runs)}", env=env, python=python, **inputs)
            inputs = {}
            status = self.status()
            if status["state"] != "waiting":
                return status
            pending = status["pending"]
            if not queues.get(pending["phase"]):
                return status
            self.answer(queues[pending["phase"]].pop(0))
        raise AssertionError("graduation did not stop")

    def dispatches(self) -> list[dict]:
        log = self.fixtures / "dispatch.log"
        if not log.is_file():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def keys(self) -> list[str]:
        return [entry["key"] for entry in self.dispatches()]

    def state(self) -> dict:
        folders = list((self.project / ".specify" / "factory" / "local" / "graduate").glob("*/state.json"))
        assert len(folders) == 1, folders
        return json.loads(folders[0].read_text(encoding="utf-8"))

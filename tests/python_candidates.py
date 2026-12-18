"""Test-only: pick a Python 3 interpreter the way the Prepare and Graduate preflight does.

Mirrors data-model.md `Interpreter candidate` of spec 016, so workflow-run tests pass the shipped
run lines a `python` input instead of rewriting them.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

WINDOWS = os.name == "nt"
OVERRIDES = ("SPECKIT_PYTHON_EXECUTABLE", "SPECKIT_PYTHON")
VENV = ".venv\\Scripts\\python.exe" if WINDOWS else ".venv/bin/python"


@dataclass(frozen=True)
class Candidate:
    command: tuple[str, ...]
    value: str
    source: str


def override_value(variable: str) -> str:
    """The allowed `python` input text that references an override variable."""
    return f'"%{variable}%"' if WINDOWS else f'"${variable}"'


def candidates(project_root: Path | str = ".", env: Mapping[str, str] | None = None) -> list[Candidate]:
    environ = os.environ if env is None else env
    found: list[Candidate] = []
    for variable in OVERRIDES:
        path = environ.get(variable, "")
        if path:
            found.append(Candidate((path,), override_value(variable), f"override ({variable})"))
            break
    found.append(Candidate((str(Path(project_root) / VENV),), VENV, "project .venv"))
    found += [Candidate(("python3",), "python3", "PATH"), Candidate(("python",), "python", "PATH")]
    if WINDOWS:
        found.append(Candidate(("py", "-3"), "py -3", "PATH"))
    return found


def runs_python3(command: tuple[str, ...] | list[str], env: Mapping[str, str] | None = None) -> bool:
    try:
        proc = subprocess.run([*command, "--version"], capture_output=True, text=True, errors="replace",
                              stdin=subprocess.DEVNULL, env=None if env is None else dict(env), timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0 and any(
        stream.strip().startswith("Python 3.") for stream in (proc.stdout, proc.stderr))


def works(command: str) -> bool:
    """Whether a plain command name (for example `python3`) runs Python 3 here."""
    return runs_python3(tuple(command.split()))


def select(project_root: Path | str = ".", env: Mapping[str, str] | None = None) -> Candidate | None:
    for candidate in candidates(project_root, env):
        if runs_python3(candidate.command, env):
            return candidate
    return None


def input_value(candidate: Candidate) -> str:
    return candidate.value


def cli_argument(candidate_or_value: Candidate | str) -> str:
    """The text after `--input`; on Windows `%` is doubled because Spec Kit's CLI expands variables."""
    value = candidate_or_value.value if isinstance(candidate_or_value, Candidate) else candidate_or_value
    return "python=" + (value.replace("%", "%%") if WINDOWS else value)


def make_venv(folder: Path) -> Path:
    """A virtual environment without pip, made by the running interpreter; returns its interpreter."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(folder)], check=True,
                   capture_output=True, timeout=300)
    return folder / ("Scripts/python.exe" if WINDOWS else "bin/python")

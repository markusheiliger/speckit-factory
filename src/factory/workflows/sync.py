"""Evaluate the Status of named specs in batches with Factory's sync workflow.

Run from the project root by the bundled GitHub workflow speckit-sync.yml:

    python3 .specify/extensions/factory/workflows/sync.py --ids-file <path> --out <dir>

Each batch runs `specify workflow run sync.yml`, whose single command step runs the public Status
command headlessly. Corrections are measured on disk; the captured plain-text report only decides
between `unchanged` and `inconclusive` and supplies the diagnostic.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

BATCH_SIZE = 50
RUN_TIMEOUT = 1200
EXTRA_ARGS_ENV = "SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS"
EXTRA_ARGS = ("--silent", "--no-ask-user")
OUTCOMES = ("inconclusive", "corrected", "unchanged")
DELIMITERS = r"\s`*|(),:"
RUN_ID = re.compile(r"[A-Za-z0-9_-]+")
NO_REPORT = "The Status report has no result for this spec"
UNSAFE = "Spec ID contains whitespace or control characters"


class SyncError(Exception):
    pass


class UsageError(Exception):
    pass


def load_status_helper(here: Path, root: Path):
    for candidate in (here.parent / "scripts" / "status.py",
                      root / ".specify" / "extensions" / "factory" / "scripts" / "status.py"):
        if candidate.is_file():
            spec = importlib.util.spec_from_file_location("factory_status", candidate)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    raise UsageError("Factory's Status helper scripts/status.py was not found; reinstall Factory.")


def read_ids(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        raise UsageError(f"Cannot read the ids file {path}: {error}") from error
    if not isinstance(data, dict):
        raise UsageError("The ids file must contain a JSON object.")
    for key in ("spec_ids", "unsafe_ids"):
        value = data.get(key, [])
        if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
            raise UsageError(f"The ids file field {key!r} must be a list of non-empty strings.")
    for key in ("versions", "sources"):
        if not isinstance(data.get(key, {}), dict):
            raise UsageError(f"The ids file field {key!r} must be an object.")
    return data


class Project:
    def __init__(self, root: Path, helper):
        self.root = root
        self.helper = helper
        self.locations: tuple[str, ...] = ("specs",)

    def statuses(self) -> dict[str, str | None]:
        try:
            scope = self.helper.discover_specs(self.root)
        except ValueError as error:
            raise SyncError(f"Cannot discover specs: {error}") from error
        self.locations = ("specs", *scope.additional_roots)
        return {identity: entry.status for identity, entry in scope.specs.items()}

    def resolve(self, spec_id: str, known: dict[str, str | None]) -> str | None:
        candidate = spec_id.replace("\\", "/").strip("/")
        if candidate.endswith("/spec.md"):
            candidate = candidate[: -len("/spec.md")]
        options = [candidate] + ([] if "/" in candidate else [f"specs/{candidate}"])
        for option in options:
            if option in known:
                return option
        folded = {identity.casefold(): identity for identity in known}
        for option in options:
            if option.casefold() in folded:
                return folded[option.casefold()]
        return None

    def git(self, *args: str) -> str:
        return self.git_bytes(*args).decode("utf-8", errors="replace")

    def git_bytes(self, *args: str) -> bytes:
        result = subprocess.run(["git", *args], cwd=self.root, capture_output=True, check=False)
        if result.returncode:
            error = result.stderr.decode("utf-8", errors="replace").strip()
            raise SyncError(f"git {' '.join(args[:2])} failed: {error}")
        return result.stdout


def report_line(report: str, names: list[str]) -> tuple[str, str] | None:
    patterns = [re.compile(rf"(?:^|[{DELIMITERS}]){re.escape(name)}(?=$|[{DELIMITERS}])")
                for name in dict.fromkeys(names)]
    words = re.compile(r"\b(" + "|".join(OUTCOMES) + r")\b", re.IGNORECASE)
    for line in reversed(report.splitlines()):
        if any(pattern.search(line) for pattern in patterns):
            word = words.search(line)
            if word:
                return word.group(1).lower(), line.strip()
    return None


def run_batch(specify: str, workflow: Path, root: Path, ids: list[str]) -> str:
    env = dict(os.environ)
    existing = env.get(EXTRA_ARGS_ENV, "").split()
    env[EXTRA_ARGS_ENV] = " ".join([*existing, *(flag for flag in EXTRA_ARGS if flag not in existing)])
    args = [specify, "workflow", "run", str(workflow), "--json", "--input", "spec_ids=" + " ".join(ids)]
    try:
        result = subprocess.run(args, cwd=root, env=env, input="", capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=RUN_TIMEOUT, check=False)
    except subprocess.TimeoutExpired as error:
        raise SyncError(f"specify workflow run did not finish within {RUN_TIMEOUT} seconds.") from error
    try:
        outcome = json.loads(result.stdout)
    except ValueError as error:
        detail = (result.stderr or result.stdout).strip()[-2000:]
        raise SyncError(f"specify workflow run returned no JSON (exit {result.returncode}): {detail}") from error
    if not isinstance(outcome, dict):
        raise SyncError("specify workflow run returned an unexpected JSON value.")
    if outcome.get("status") != "completed":
        error = outcome.get("error") or result.stderr.strip()[-2000:] or outcome.get("status")
        raise SyncError(f"The sync workflow run {outcome.get('run_id', '')} did not complete: {error}")
    run_id = outcome.get("run_id")
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise SyncError("Cannot read the Status output of the run: run_id")
    state_path = root / ".specify" / "workflows" / "runs" / run_id / "state.json"
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        raise SyncError(f"Cannot read the Status output of run {run_id}: state.json") from error
    output = state
    for field in ("step_results", "status", "output"):
        output = output.get(field) if isinstance(output, dict) else None
        if output is None:
            raise SyncError(f"Cannot read the Status output of run {run_id}: {field}")
    stdout = output.get("stdout") if isinstance(output, dict) else None
    if not isinstance(stdout, str):
        raise SyncError(f"Cannot read the Status output of run {run_id}: stdout")
    if output.get("exit_code") != 0:
        raise SyncError(f"The Status output of run {run_id} is incomplete: exit_code")
    for flag in ("stdout_truncated", "timed_out"):
        if output.get(flag) is True:
            raise SyncError(f"The Status output of run {run_id} is incomplete: {flag}")
    if not stdout.strip():
        raise SyncError(f"The Status output of run {run_id} is empty.")
    return stdout


def classify(project: Project, spec_id: str, initial: dict, after: dict, report: str) -> dict:
    identity = project.resolve(spec_id, after) or project.resolve(spec_id, initial)
    previous = initial.get(identity) if identity else None
    resulting = after.get(identity) if identity else None
    result = {"id": spec_id, "outcome": "inconclusive", "role": "requested",
              "previous": previous, "resulting": resulting, "detail": NO_REPORT}
    if identity and identity in initial and identity in after and previous != resulting:
        result.update(outcome="corrected", detail="")
        return result
    found = report_line(report, [spec_id, *([identity] if identity else [])])
    if found is None:
        return result
    word, line = found
    if word == "corrected":
        result["detail"] = f"The Status report says corrected, but the Status did not change: {line}"
    elif word == "unchanged":
        result.update(outcome="unchanged", detail="")
    else:
        result["detail"] = line
    return result


def cell(text) -> str:
    return " ".join(str(text if text is not None else "—").split()).replace("|", "\\|")


def summary(results: list[dict], failure: str = "") -> str:
    lines = ["### Spec Kit sync: Status results", ""]
    if failure:
        return "\n".join([*lines, f"**Failed**: {cell(failure)}", "", "Nothing was committed.", ""])
    requested = [r for r in results if r["role"] == "requested"]
    dependent = [r for r in results if r["role"] == "dependent"]
    lines += ["| Spec | Outcome | Status | Detail |", "|---|---|---|---|"]
    for r in requested:
        status = (f"{cell(r['previous'])} → {cell(r['resulting'])}" if r["outcome"] == "corrected"
                  else cell(r["resulting"]))
        lines.append(f"| `{cell(r['id'])}` | {r['outcome']} | {status} | {cell(r['detail']) if r['detail'] else ''} |")
    if dependent:
        lines += ["", "#### Dependent corrections", "", "| Spec | Status |", "|---|---|"]
        lines += [f"| `{cell(r['id'])}` | {cell(r['previous'])} → {cell(r['resulting'])} |" for r in dependent]
    return "\n".join([*lines, ""])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids-file", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    try:
        options = parser.parse_args(argv)
    except SystemExit as exit_:
        return 2 if exit_.code else 0
    out: Path = options.out
    try:
        root = Path.cwd().resolve()
        if not (root / ".specify").is_dir():
            raise UsageError("Run sync.py from the project root (the folder that contains .specify).")
        here = Path(__file__).resolve().parent
        workflow = here / "sync.yml"
        if not workflow.is_file():
            raise UsageError(f"The sync workflow {workflow} is missing; reinstall Factory.")
        data = read_ids(options.ids_file)
        project = Project(root, load_status_helper(here, root))
        out.mkdir(parents=True, exist_ok=True)
    except UsageError as error:
        print(f"sync.py: {error}", file=sys.stderr)
        return 2

    spec_ids = list(dict.fromkeys(data.get("spec_ids", [])))
    unsafe_ids = list(dict.fromkeys(data.get("unsafe_ids", [])))
    batch = 0
    try:
        initial = project.statuses()
        current = initial
        results: list[dict] = []
        if spec_ids:
            specify = shutil.which("specify")
            if specify is None:
                raise SyncError("The Spec Kit CLI 'specify' is not on PATH.")
            for start in range(0, len(spec_ids), BATCH_SIZE):
                batch += 1
                ids = spec_ids[start:start + BATCH_SIZE]
                print(f"Batch {batch}: evaluating {len(ids)} spec(s).", flush=True)
                report = run_batch(specify, workflow, root, ids)
                current = project.statuses()
                results += [classify(project, spec_id, initial, current, report) for spec_id in ids]
        results += [{"id": spec_id, "outcome": "inconclusive", "role": "requested", "previous": None,
                     "resulting": None, "detail": UNSAFE} for spec_id in unsafe_ids]
        requested = {project.resolve(r["id"], current) for r in results if r["role"] == "requested"}
        for identity in sorted(current, key=lambda item: (item.casefold(), item)):
            if identity in initial and identity not in requested and initial[identity] != current[identity]:
                results.append({"id": identity, "outcome": "corrected", "role": "dependent",
                                "previous": initial[identity], "resulting": current[identity], "detail": ""})
        patch = project.git_bytes("diff", "--binary", "HEAD", "--", *project.locations) if spec_ids else b""
        corrections = sorted(name for name in project.git(
            "-c", "core.quotePath=false", "diff", "--name-only", "-z", "HEAD", "--", *project.locations
        ).split("\0") if name) if patch else []
    except SyncError as error:
        where = f"Batch {batch}: " if batch else ""
        (out / "summary.md").write_text(summary([], f"{where}{error}"), encoding="utf-8")
        print(f"sync.py: {where}{error}", file=sys.stderr)
        return 1

    payload = {"versions": data.get("versions", {}), "sources": data.get("sources", {}),
               "results": results, "corrections": corrections}
    (out / "results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "corrections.patch").write_bytes(patch)
    (out / "summary.md").write_text(summary(results), encoding="utf-8")
    counts = {outcome: sum(r["outcome"] == outcome for r in results) for outcome in OUTCOMES}
    print(f"{counts['corrected']} corrected, {counts['unchanged']} unchanged, "
          f"{counts['inconclusive']} inconclusive; {len(corrections)} file(s) changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

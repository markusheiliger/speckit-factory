#!/usr/bin/env python3
"""Find the specs a Spec Kit sync run evaluates (job `detect`, step `affected`).

Inputs (environment): EVENT_NAME, REF_NAME, DEFAULT_BRANCH, BEFORE, AFTER, SPEC_IDS (manual
starts), GH_TOKEN, REPOSITORY, RUN_ID, GITHUB_OUTPUT, GITHUB_STEP_SUMMARY.
Outputs: spec_ids and unsafe_ids (JSON lists), count, mode (requested, changed or all), base.
How it decides: README.md next to this file.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

LOCATIONS_FILE = ".specify/factory/spec-locations.json"


def fail(message: str) -> None:
    print(f"::error::{message}")
    sys.exit(1)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), capture_output=True, check=False)


def nfc(path: str) -> str:
    return "/".join(unicodedata.normalize("NFC", part) for part in path.split("/"))


def spec_locations() -> list[str]:
    path = Path(LOCATIONS_FILE)
    prefix = f"Cannot use {LOCATIONS_FILE}: "
    if not path.exists() and not path.is_symlink():
        return ["specs"]
    if path.is_symlink():
        fail(prefix + "it must not be a symlink.")
    if not path.is_file():
        fail(prefix + "it must be a regular file.")
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        fail(prefix + f"{error}")
    roots = config.get("additional_roots") if isinstance(config, dict) else None
    if not isinstance(roots, list) or any(not isinstance(item, str) for item in roots):
        fail(prefix + "it must contain an additional_roots array.")
    locations = ["specs"]
    for item in roots:
        if ("\\" in item or item.startswith("/") or re.match(r"^[A-Za-z]:", item)
                or any(part in {"", ".", ".."} for part in item.split("/"))):
            fail(prefix + f"invalid project-relative spec root {item!r}.")
        if nfc(item) not in locations:
            locations.append(nfc(item))
    return locations


def spec_of(path: str, locations: list[str]) -> str | None:
    """The nearest folder with a spec.md that contains path, inside a spec location."""
    parts = path.split("/")
    for location in locations:
        depth = len(location.split("/"))
        if parts[:depth] != location.split("/") or len(parts) <= depth:
            continue
        if any(Path(*parts[:end], ".specify").is_dir() for end in range(depth + 1, len(parts))):
            return None
        for end in range(len(parts) - 1, depth - 1, -1):
            if Path(*parts[:end], "spec.md").is_file():
                return nfc("/".join(parts[:end]))
    return None


def all_specs(locations: list[str]) -> set[str]:
    found = set()
    for location in locations:
        top = Path(*location.split("/"))
        if not top.is_dir() or top.is_symlink():
            continue
        for folder, dirs, files in os.walk(top):
            current = Path(folder)
            if current != top and (current / ".specify").is_dir():
                dirs[:] = []
                continue
            dirs[:] = [name for name in dirs if not (current / name).is_symlink()]
            if "spec.md" in files:
                found.add(nfc(current.as_posix()))
    return found


def has_commit(sha: str) -> bool:
    return (bool(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha or ""))
            and run("git", "cat-file", "-e", f"{sha}^{{commit}}").returncode == 0)


def last_success(after: str, default: str) -> str | None:
    """The head commit of this workflow's last successful push run, if it is an ancestor of after."""
    gh = shutil.which("gh")
    repository, run_id = os.environ.get("REPOSITORY", ""), os.environ.get("RUN_ID", "")
    if not gh or not repository or not run_id:
        return None
    current = run(gh, "api", f"repos/{repository}/actions/runs/{run_id}", "--jq", ".workflow_id")
    workflow = current.stdout.decode("utf-8", "replace").strip()
    if current.returncode or not workflow.isdigit():
        return None
    runs = run(gh, "api", "--method", "GET", f"repos/{repository}/actions/workflows/{workflow}/runs",
               "-f", f"branch={default}", "-f", "event=push", "-f", "status=success", "-f", "per_page=1",
               "--jq", ".workflow_runs[0].head_sha // empty")
    sha = runs.stdout.decode("utf-8", "replace").strip()
    if runs.returncode or not has_commit(sha):
        return None
    if run("git", "merge-base", "--is-ancestor", sha, after).returncode:
        return None
    return sha


def push_base(after: str, default: str) -> str | None:
    base = last_success(after, default)
    if base:
        return base
    before = os.environ.get("BEFORE", "")
    if not before or set(before) == {"0"}:
        return None
    if not has_commit(before):
        run("git", "fetch", "--no-tags", "--quiet", "origin", before)
    return before if has_commit(before) else None


def unsafe(spec_id: str) -> bool:
    return any(char.isspace() or unicodedata.category(char) == "Cc" for char in spec_id)


def requested(default: str) -> list[str]:
    if os.environ.get("REF_NAME", "") != default:
        fail(f"Manual runs must be started from the default branch ({default}).")
    ids = list(dict.fromkeys(os.environ.get("SPEC_IDS", "").split()))
    if not ids:
        fail("Provide at least one spec ID, separated by spaces, for example: specs/001-example 002-other")
    return ids


def pushed(default: str) -> tuple[str, str, list[str]]:
    after = os.environ.get("AFTER", "")
    locations = spec_locations()
    base = push_base(after, default)
    changed: list[str] = []
    if base:
        diff = run("git", "-c", "core.quotePath=false", "diff", "--name-only", "-z", "--no-renames", base, after, "--")
        if diff.returncode:
            base = None
        else:
            changed = [name for name in diff.stdout.decode("utf-8", "surrogateescape").split("\0") if name]
    if not base or LOCATIONS_FILE in changed:
        mode, base, found = "all", "", all_specs(locations)
    else:
        mode, found = "changed", {spec for spec in (spec_of(name, locations) for name in changed) if spec}
    return mode, base, sorted(found, key=lambda item: (item.casefold(), item))


def main() -> int:
    default = os.environ.get("DEFAULT_BRANCH", "")
    if os.environ.get("EVENT_NAME", "") == "workflow_dispatch":
        mode, base, ids = "requested", "", requested(default)
    else:
        mode, base, ids = pushed(default)
    unsafe_ids = [spec_id for spec_id in ids if unsafe(spec_id)]
    spec_ids = [spec_id for spec_id in ids if not unsafe(spec_id)]
    count = len(spec_ids) + len(unsafe_ids)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.write(f"spec_ids={json.dumps(spec_ids)}\nunsafe_ids={json.dumps(unsafe_ids)}\n"
                     f"count={count}\nmode={mode}\nbase={base}\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
        handle.write(f"### Spec Kit sync: affected specs\n\nMode: `{mode}`"
                     + (f", compared with `{base}`" if base else "") + f". Specs: {count}.\n\n")
    print(f"{count} affected spec(s), mode {mode}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

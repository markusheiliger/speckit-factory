#!/usr/bin/env python3
"""Resolve the recorded Spec Kit and Factory versions (job `detect`, step `versions`).

Inputs (environment): SPECKIT_SOURCE, FACTORY_SOURCE (templates with {version}), COUNT,
GITHUB_OUTPUT, GITHUB_STEP_SUMMARY.
Outputs: speckit_version, speckit_from, factory_version, factory_committed, speckit_source,
factory_source, timeout_minutes.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

REGISTRY = ".specify/extensions/.registry"
MANIFEST = ".specify/extensions/factory/extension.yml"
BATCH = 50


def fail(message: str) -> None:
    print(f"::error::{message}")
    sys.exit(1)


def read_json(name: str) -> dict | None:
    try:
        data = json.loads(Path(name).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def manifest_version(path: Path) -> str | None:
    """extension.version from extension.yml, read without a YAML library."""
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^extension:\s*$", line):
            inside = True
        elif inside and re.match(r"^\S", line):
            break
        elif inside:
            match = re.match(r"^\s+version:\s*[\"']?([^\"'\s#]+)", line)
            if match:
                return match.group(1)
    return None


def main() -> int:
    speckit = speckit_from = None
    for name, key in ((".specify/integration.json", "version"), (".specify/init-options.json", "speckit_version")):
        value = (read_json(name) or {}).get(key)
        if isinstance(value, str) and value.strip():
            speckit, speckit_from = value.strip(), name
            break
    if not speckit:
        fail("No Spec Kit version is recorded in .specify/integration.json (version) or "
             ".specify/init-options.json (speckit_version). Commit the .specify folder that specify init created.")

    extensions = (read_json(REGISTRY) or {}).get("extensions")
    entry = extensions.get("factory") if isinstance(extensions, dict) else None
    factory = entry.get("version") if isinstance(entry, dict) else None
    if not isinstance(factory, str) or not factory.strip():
        fail(f"Factory is not recorded in {REGISTRY}. Install Factory with specify extension add "
             "and commit the .specify folder.")
    factory = factory.strip()
    committed = Path(MANIFEST).is_file()
    if committed:
        recorded = manifest_version(Path(MANIFEST))
        if recorded != factory:
            fail(f"Factory versions disagree: {REGISTRY} records {factory}, {MANIFEST} records {recorded}. "
                 "Reinstall Factory and commit both files.")
    elif factory == "0.0.0":
        fail("Factory 0.0.0 is a development build and has no release. Commit .specify/extensions/factory, "
             "or install a released Factory and commit the .specify folder.")

    speckit_source = os.environ.get("SPECKIT_SOURCE", "").replace("{version}", speckit)
    factory_source = "not needed" if committed else os.environ.get("FACTORY_SOURCE", "").replace("{version}", factory)
    count = int(os.environ.get("COUNT") or "0")
    batches = math.ceil(count / BATCH)
    timeout = min(360, 15 + 15 * batches)
    values = {"speckit_version": speckit, "speckit_from": speckit_from, "factory_version": factory,
              "factory_committed": "true" if committed else "false", "speckit_source": speckit_source,
              "factory_source": factory_source, "timeout_minutes": str(timeout)}
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.writelines(f"{key}={value}\n" for key, value in values.items())
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
        handle.write("### Spec Kit sync: versions\n\n"
                     f"- Spec Kit {speckit} (from `{speckit_from}`), source `{speckit_source}`\n"
                     f"- Factory {factory} (from `{REGISTRY}`), source "
                     + ("not needed: committed files are used\n" if committed else f"`{factory_source}`\n")
                     + f"- Batches: {batches}, time limit: {timeout} minutes\n\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

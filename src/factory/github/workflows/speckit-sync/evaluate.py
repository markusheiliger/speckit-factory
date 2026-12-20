#!/usr/bin/env python3
"""Steps of the job `evaluate` in a Spec Kit sync run.

    evaluate.py secret    fail early when COPILOT_GITHUB_TOKEN is empty
    evaluate.py speckit   check that the installed Spec Kit is SPECKIT_VERSION
    evaluate.py factory   install Factory (committed files or FACTORY_RESOLVED) and check it
    evaluate.py ids       write $RUNNER_TEMP/ids.json for the Spec Kit workflow sync.yml
    evaluate.py report    publish $RUNNER_TEMP/sync/summary.md and set the output corrections

Every value arrives through the environment. Failures print ::error:: and exit 1; report never fails.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HELP = "https://github.com/markusheiliger/speckit-factory/blob/main/docs/scenarios/sync-status-in-ci.md"
REGISTRY = Path(".specify", "extensions", ".registry")
EXTENSION = Path(".specify", "extensions", "factory")
USAGE = "usage: evaluate.py secret|speckit|factory|ids|report\n"


def fail(message: str) -> None:
    print(f"::error::{message}")
    sys.exit(1)


def env(name: str) -> str:
    return os.environ.get(name, "")


def output(**values: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.writelines(f"{key}={value}\n" for key, value in values.items())


def summary(text: str) -> None:
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
        handle.write(text)


def specify(*args: str, answer: str = "") -> subprocess.CompletedProcess:
    program = shutil.which("specify")
    if not program:
        fail("The specify command is not on PATH after installing Spec Kit.")
    return subprocess.run([program, *args], input=answer, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False)


def registered_factory() -> str | None:
    try:
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
        version = data["extensions"]["factory"]["version"]
    except (OSError, UnicodeError, ValueError, KeyError, TypeError):
        return None
    return version if isinstance(version, str) else None


def secret() -> None:
    if not env("COPILOT_GITHUB_TOKEN"):
        fail(f"The repository secret COPILOT_GITHUB_TOKEN is not set. See {HELP}")


def speckit() -> None:
    proc = specify("--version")
    match = re.search(r"\d+\.\d+\.\d+", (proc.stdout or "") + (proc.stderr or ""))
    installed, recorded = match.group(0) if match else "", env("SPECKIT_VERSION")
    if installed != recorded:
        fail(f"Spec Kit {installed or '(unknown)'} was installed, but the project records {recorded}. "
             "Check the SPECKIT_SOURCE repository variable.")


def factory() -> None:
    resolved = env("FACTORY_RESOLVED")
    if env("FACTORY_COMMITTED") == "true":
        copy = Path(env("RUNNER_TEMP"), "factory-extension")
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(EXTENSION, copy)
        args = ["extension", "add", "--dev", str(copy), "--force"]
        source, line = "committed", "Factory: reinstalled from the committed files"
    else:
        args = ["extension", "add", "factory", "--from", resolved]
        if registered_factory() is not None:
            args.append("--force")
        source, line = "installed", f"Factory: installed from `{resolved}`"
    # specify asks to confirm every --from install; the configured source is the confirmation.
    proc = specify(*args, answer="y\n" if source == "installed" else "")
    sys.stdout.write(proc.stdout or "")
    sys.stdout.write(proc.stderr or "")
    if proc.returncode:
        fail(f"Installing Factory failed (specify exit code {proc.returncode}).")
    if not (EXTENSION / "workflows" / "sync.yml").is_file():
        fail("The installed Factory has no sync workflow (.specify/extensions/factory/workflows/sync.yml). "
             "Upgrade Factory and commit the extension files.")
    installed, recorded = registered_factory(), env("FACTORY_VERSION")
    if installed != recorded:
        fail(f"Factory {installed or '(unknown)'} was installed, but the project records {recorded}. "
             "Check the FACTORY_SOURCE repository variable.")
    output(factory_from=source)
    summary(f"{line}\n\n")


def ids() -> None:
    data = {
        "spec_ids": json.loads(env("SPEC_IDS") or "[]"),
        "unsafe_ids": json.loads(env("UNSAFE_IDS") or "[]"),
        "versions": {"speckit": env("SPECKIT_VERSION"), "speckit_from": env("SPECKIT_FROM"),
                     "factory": env("FACTORY_VERSION"), "factory_from": env("FACTORY_FROM")},
        "sources": {"speckit": env("SPECKIT_RESOLVED"), "factory": env("FACTORY_RESOLVED")},
    }
    Path(env("RUNNER_TEMP"), "ids.json").write_text(json.dumps(data), encoding="utf-8")


def report() -> None:
    out = Path(env("RUNNER_TEMP"), "sync")
    summary_file, results = out / "summary.md", out / "results.json"
    if not summary_file.is_file():
        return
    try:
        summary(summary_file.read_text(encoding="utf-8") + "\n")
        corrections = False
        if results.is_file():
            data = json.loads(results.read_text(encoding="utf-8"))
            for result in data.get("results", []):
                if result.get("outcome") == "inconclusive":
                    text = f"{result.get('id')}: {result.get('detail')}"
                    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
                    print(f"::warning::Status inconclusive for {text}")
            corrections = bool(data.get("corrections"))
        output(corrections="true" if corrections else "false")
    except (OSError, UnicodeError, ValueError, AttributeError) as error:
        print(f"::warning::Cannot read the Status results: {error}")
        output(corrections="false")


MODES = {"secret": secret, "speckit": speckit, "factory": factory, "ids": ids, "report": report}


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in MODES:
        sys.stderr.write(USAGE)
        return 2
    MODES[argv[1]]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

#!/usr/bin/env python3
"""Commit the Status corrections of a Spec Kit sync run (job `apply`, step `commit`).

Inputs (environment): DEFAULT_BRANCH, GH_TOKEN, REPOSITORY, SYNC_DIR (the downloaded artifact
with corrections.patch, results.json and summary.md), GITHUB_OUTPUT, GITHUB_STEP_SUMMARY.
Pushes one commit to the default branch, retrying once when the branch moved; when the branch
refuses the push, opens or updates the corrections pull request instead.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BRANCH = "speckit-sync/status-corrections"
TITLE = "Status corrections (Spec Kit sync)"
MESSAGE = "Update spec Status (Spec Kit sync)"
BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
SETTING_HINT = ('Enable "Allow GitHub Actions to create and approve pull requests" in the repository '
                "settings (Actions > General > Workflow permissions).")


def fail(message: str) -> None:
    print(f"::error::{message}")
    sys.exit(1)


def moved() -> None:
    fail("The default branch moved during the run; re-run the workflow.")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, check=False)


def git_ok(*args: str) -> str:
    proc = git(*args)
    if proc.returncode:
        sys.stdout.write(proc.stdout.decode("utf-8", "replace") + proc.stderr.decode("utf-8", "replace"))
        fail(f"git {args[0]} failed (exit code {proc.returncode}).")
    return proc.stdout.decode("utf-8", "replace")


def gh(*args: str) -> tuple[int, str]:
    program = shutil.which("gh")
    if not program:
        return 127, ""
    proc = subprocess.run([program, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False)
    return proc.returncode, (proc.stdout or "").strip()


def output(**values: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.writelines(f"{key}={value}\n" for key, value in values.items())


def summary(text: str) -> None:
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
        handle.write(text)


class Apply:
    def __init__(self):
        self.default = os.environ["DEFAULT_BRANCH"]
        self.repository = os.environ.get("REPOSITORY", "")
        sync = Path(os.environ["SYNC_DIR"])
        self.patch, self.results, self.body = sync / "corrections.patch", sync / "results.json", sync / "summary.md"
        self.expected = sorted(json.loads(self.results.read_text(encoding="utf-8"))["corrections"])

    def commit_on_default(self) -> None:
        """Commit the patch on the current head of the default branch."""
        git_ok("fetch", "-q", "origin", f"+refs/heads/{self.default}:refs/remotes/origin/{self.default}")
        git_ok("reset", "-q", "--hard", f"origin/{self.default}")
        if git("apply", "--check", "--index", str(self.patch)).returncode:
            moved()
        git_ok("apply", "--index", str(self.patch))
        names = git_ok("-c", "core.quotePath=false", "diff", "--cached", "--name-only", "-z")
        if sorted(name for name in names.split("\0") if name) != self.expected:
            fail("The corrections change files outside the spec locations; nothing was committed.")
        git_ok("commit", "-q", "-m", MESSAGE)

    def open_pull_request(self) -> None:
        self.commit_on_default()
        if git("push", "-q", "--force", "origin", f"HEAD:refs/heads/{BRANCH}").returncode:
            fail(f"Cannot open the Status corrections pull request: pushing {BRANCH} failed.")
        repo = ["--repo", self.repository]
        code, number = gh("pr", "list", *repo, "--head", BRANCH, "--base", self.default, "--state", "open",
                          "--json", "number", "--jq", ".[0].number // empty")
        url = ""
        if code == 0 and number:
            code, _ = gh("pr", "edit", number, *repo, "--title", TITLE, "--body-file", str(self.body))
            if code == 0:
                code, url = gh("pr", "view", number, *repo, "--json", "url", "--jq", ".url")
                url = url if code == 0 else ""
        else:
            code, url = gh("pr", "create", *repo, "--head", BRANCH, "--base", self.default,
                           "--title", TITLE, "--body-file", str(self.body))
            url = url if code == 0 else ""
        if not url:
            fail(f"Cannot open the Status corrections pull request. {SETTING_HINT}")
        output(url=url)
        summary(f"The default branch refused the push. Status corrections pull request: {url}\n")

    def run(self) -> int:
        git_ok("config", "user.name", BOT_NAME)
        git_ok("config", "user.email", BOT_EMAIL)
        for _ in range(2):
            self.commit_on_default()
            push = git("push", "origin", f"HEAD:refs/heads/{self.default}")
            text = push.stdout.decode("utf-8", "replace") + push.stderr.decode("utf-8", "replace")
            if push.returncode == 0:
                sha = git_ok("rev-parse", "HEAD").strip()
                output(sha=sha)
                summary(f"Status corrections committed to {self.default}: {sha}\n")
                return 0
            sys.stdout.write(text)
            if "[remote rejected]" in text:
                self.open_pull_request()
                return 0
            if "[rejected]" not in text:
                fail(f"Cannot push the Status corrections to {self.default}.")
        moved()
        return 1


if __name__ == "__main__":
    sys.exit(Apply().run())

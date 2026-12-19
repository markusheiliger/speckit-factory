---
description: "Install or safely upgrade the GitHub Actions workflows bundled with Spec Kit Factory."
---

# Prepare

Install the GitHub Actions workflows bundled with this skill into the project's `.github/workflows/`
folder, or safely upgrade them after a Factory upgrade. A Spec Kit workflow bundled with this skill
does all the work deterministically: its helper decides every file action, writes files and records
ownership. You only check prerequisites, start that workflow once and report its recorded outcome.
Never inspect, create, edit, delete or decide anything about workflow files yourself, and never
commit, push or change GitHub settings.

## User Input

```text
$ARGUMENTS
```

Trim the whole argument text, then decide before doing anything else:

- **Empty**: run Prepare normally.
- **Exactly `force`** (lowercase, nothing else): run Prepare in force mode. The argument is the user's
  explicit confirmation; ask no questions.
- **Anything else** (for example `Force`, `--force` or `force now`): stop before running anything,
  say the argument is not supported, and show the usage `/speckit-factory-prepare [force]`.

Force mode changes one case only: a workflow file Prepare wrote earlier and the user changed since is
replaced with the bundled version, and Prepare keeps no copy of the local changes. Files Prepare did
not write, paths that are not regular files, and files that change during the run are still never
overwritten.

## 1. Preflight

Stop before running anything if any check fails. Report what is missing and how to fix it. Never fall
back to another workflow location.

1. **Workflow resource**: the workflow is the file `workflows/prepare.yml` inside this skill's own
   folder, next to this `SKILL.md`. In a standard Copilot project that is
   `.github/skills/speckit-factory-prepare/workflows/prepare.yml`. Resolve its absolute path from this
   skill's location, not from the current working directory. Never use a copy under `.specify/`. The
   sibling helper `workflows/prepare.py` and at least one workflow file under `github/workflows/` in
   the same skill folder must also exist (a workflow may come with a same-named folder of files it
   uses, such as `github/workflows/speckit-sync/`). If any is missing, report that the extension must
   be reinstalled or the skill regenerated using the documented Factory install checks.
2. **CLIs**: require `specify` on PATH (`specify version`). Copilot CLI is not required.
3. **Project root**: run `git rev-parse --show-toplevel`. The current working directory must be that
   repository root, and it must contain the `.specify/` directory of an initialized Spec Kit project.
   If `SPECIFY_INIT_DIR` is set to any other directory, stop: it would redirect the run and its state.
4. **Python 3**: select the interpreter for the workflow steps as described below.

### Python 3 interpreter

From the repository root, try these candidates in order and use the first that works:

1. Override: `SPECKIT_PYTHON_EXECUTABLE` when it is set and not empty, otherwise `SPECKIT_PYTHON`
   when it is set and not empty. Only one of the two is tried; check the path it names, quoted for
   your shell (in PowerShell, call it with `&`).
2. Project virtual environment: `.venv\Scripts\python.exe` on Windows, `.venv/bin/python` elsewhere.
3. `python3`.
4. `python`.
5. `py -3`, on Windows only.

A candidate works only when `<candidate> --version` exits 0 and its output starts with `Python 3.`
(on stdout or stderr). Being on `PATH` is not enough: on Windows, `python3` is often the Microsoft
Store shortcut, which fails this check. An override that is set but does not work is reported as
`failed` and the next candidate is tried.

The selected candidate determines the `python` value and its source:

| Candidate | `python` value | Source |
|---|---|---|
| `SPECKIT_PYTHON_EXECUTABLE` | Windows: `"%SPECKIT_PYTHON_EXECUTABLE%"`; elsewhere: `"$SPECKIT_PYTHON_EXECUTABLE"` | `override (SPECKIT_PYTHON_EXECUTABLE)` |
| `SPECKIT_PYTHON` | Windows: `"%SPECKIT_PYTHON%"`; elsewhere: `"$SPECKIT_PYTHON"` | `override (SPECKIT_PYTHON)` |
| Project virtual environment | the path as listed above | `project .venv` |
| `python3`, `python`, `py -3` | the name as listed above | `PATH` |

The workflow input `<python argument>` is `python=<python value>`. Pass it as one argument in single
quotes so your shell does not expand it. On Windows, double every `%` in it, for example
`python="%%SPECKIT_PYTHON_EXECUTABLE%%"`: Spec Kit's command line expands `%VAR%` in arguments on
Windows and passes the workflow the single-`%` value. The workflow refuses any other value before a
run starts.

Never create a virtual environment or install Python.

If no candidate works, stop before running anything or changing any file.
List every candidate tried with its outcome: `not set` (override variable unset or empty),
`not found`, `failed` (non-zero exit, for example the Microsoft Store shortcut) or `not Python 3`.
Then name the remedies, and tell the user to run Prepare again afterwards:

- set `SPECKIT_PYTHON_EXECUTABLE` to the path of a working Python 3;
- on Windows, turn off the `python3.exe` and `python.exe` App execution aliases (Settings > Apps >
  Advanced app settings > App execution aliases);
- install Python, for example with `uv python install`;
- create a project virtual environment with `uv venv .venv` or `<python> -m venv .venv`.

Link to the Factory help:
https://github.com/markusheiliger/speckit-factory/blob/main/docs/README.md#python

## 2. Run

From the repository root, run exactly once with empty, non-interactive standard input. Without
force mode:

```text
specify workflow run "<absolute workflow path>" --input '<python argument>' --json
```

In force mode:

```text
specify workflow run "<absolute workflow path>" --input '<python argument>' --input force=true --json
```

Pass no input other than `<python argument>` and `force=true`, and do not retry automatically. The
result is one JSON object with `run_id` and `status`.

## 3. Read the outcome

1. `run_id` must be a single path component of letters, digits, `.`, `_` or `-`, and not `.` or `..`.
   Otherwise report failure.
2. Read `.specify/workflows/runs/<run_id>/state.json`. Its `run_id` must match and its `status` must
   equal the CLI `status`.
3. The run succeeded only when the CLI exit code is 0, both statuses are `completed`, and
   `step_results.apply.status` and `step_results.validate.status` are both `completed`. Any other
   status, including `paused`, is a failure.
4. The per-file outcome is `step_results.apply.output.data.files`: a list of entries with `path`,
   `action` and `reason`. Never reconstruct it by looking at files. Whether force mode was used is
   `step_results.apply.output.data.force`.

## 4. Report

On success, first state the interpreter as `Python: <python value> (<source>)`, then whether force
mode was used (from `step_results.apply.output.data.force`).
Then show one table row per entry in the given order with its path, action and reason, and summarize
the counts per action. Explain what needs the user's attention:

- `installed` / `upgraded`: the file was written; review and commit it when ready.
- `unchanged`: nothing to do. In force mode this includes a file the user had edited to match the
  bundled version exactly; only its record was updated.
- `overwritten` (force mode only): the file had local changes; they were replaced with the bundled
  version and Prepare kept no copy. Review the result with `git diff`, and recover the changes from
  version control (the commit or stash made beforehand) if they are still needed.
- `skipped-modified`: the file was changed locally after Prepare wrote it, so Prepare kept it. Merge
  the bundled version by hand if wanted, or run `/speckit-factory-prepare force` to replace it. When
  the reason says it is not a regular file or changed during the run, force does not apply.
- `skipped-untracked`: a file Prepare did not install already exists at that path, so Prepare kept it
  and does not manage it. To let Prepare manage it, move or remove it and run Prepare again.
- `retired`: the current Factory release no longer ships this workflow. Prepare neither deleted nor
  recreated it; remove it yourself if it is no longer needed.

A workflow and the files in its same-named folder are written together or not at all. When a reason
starts with `Not written because <path>`, that file was kept only because `<path>` in the same
workflow folder is `skipped-modified` or `skipped-untracked`; resolving `<path>` resolves it too.

Remind the user that Prepare only changed local files, recorded ownership in
`.specify/factory/prepare/manifest.json` (commit it with the workflows), and did not commit or push.

On failure, report the run ID, the status, and the error from the CLI JSON `error`, the state's
`error`, or the failing step's `stderr`. Do not claim whether files were or were not written. Explain
that Prepare can be run again safely once the cause is fixed: files written before the failure stay
recorded, and an interrupted write is recovered or discarded on the next run.

# Spec Kit Factory help

Spec Kit Factory is a [Spec Kit extension](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/overview.md)
(ID `factory`) that automates spec-driven development. It drives specifications to a
ready-to-implement state, keeps each spec's `Status` accurate through the Spec Kit lifecycle,
names spec directories with UTC timestamps and installs GitHub Actions workflows into your
project.

## Prerequisites

- [Spec Kit CLI](https://github.com/github/spec-kit#installation) 1.4.8 or later (`specify` on
  `PATH`) and a project initialized with `specify init`. Factory's compatibility baseline is
  Spec Kit v1.4.8.
- An integration that generates skills. Graduate requires the Copilot integration installed with
  skills (`specify integration install copilot --integration-options="--skills"`); Prepare needs
  a skills layout such as that one. The examples in this help use Copilot skill names.
- A working Python 3; see [Python](#python).
- [Copilot CLI](https://github.com/github/copilot-cli) (`copilot`) for
  [Graduate](commands/graduate.md).
- Git for [Prepare](commands/prepare.md).

### Python

Factory's helpers need Python 3.7 or later and use only the standard library. Any working
interpreter will do; it does not have to be called `python3`.

[Prepare](commands/prepare.md) and [Graduate](commands/graduate.md) choose the interpreter each
time they run. They try these candidates in order and use the first whose `--version` really
reports Python 3:

1. The path in `SPECKIT_PYTHON_EXECUTABLE` (or, when that is unset or empty, `SPECKIT_PYTHON`),
   Spec Kit's interpreter override.
2. The project's virtual environment: `.venv\Scripts\python.exe` on Windows, `.venv/bin/python`
   elsewhere.
3. `python3`, then `python`, then `py -3` (Windows only) on `PATH`.

Both report the result, for example `Python: python (PATH)`. If no candidate works, they stop
before running anything and list each candidate with why it failed.

[Timestamp](commands/timestamp.md) and [Status](commands/status.md) get their interpreter from
Spec Kit when Factory is installed or upgraded: the project's `.venv`, then `python3`, then
`python`, otherwise the Python that runs Spec Kit. The override does not apply to them. If you
change your Python setup later, reinstall or upgrade Factory so these two pick it up.

#### Troubleshooting: python3 resolves to the Microsoft Store shortcut

On Windows, `python3` and `python` are often App execution aliases that open the Microsoft Store
instead of running Python. Prepare or Graduate then lists `python3` (and possibly `python`) as
`failed`. Any one of these fixes it:

- Set `SPECKIT_PYTHON_EXECUTABLE` to the full path of a working `python.exe`.
- Turn off the `python.exe` and `python3.exe` aliases under Settings > Apps > Advanced app
  settings > App execution aliases, and make sure a real Python is on `PATH`.
- Install Python, for example with `uv python install` or the python.org installer, which also
  provides `py -3`.
- Create a project virtual environment with `uv venv .venv` or `python -m venv .venv`.

Then run the command again. Factory never installs Python or creates a virtual environment
itself.

## Install, upgrade and remove

- [Install Factory](install.md#fresh-install)
- [Upgrade an existing install](install.md#upgrade-an-existing-factory-install)
- [Verify an install or upgrade](install.md#verify-the-result)
- [Use a development build](install.md#development-builds)
- [Remove Factory](install.md#remove-factory)

## Commands

| Command | What it does |
|---|---|
| [`/speckit-factory-graduate`](commands/graduate.md) | Drives the selected spec through Clarify, Plan, Tasks and Analyze until it is ready to implement. |
| [`/speckit-factory-status`](commands/status.md) | Checks and corrects the recorded `Status` of the selected spec or of named specs. |
| [`/speckit-factory-timestamp`](commands/timestamp.md) | Uses UTC for timestamp prefixes of new spec directories. Runs automatically before `/speckit-specify`. |
| [`/speckit-factory-prepare`](commands/prepare.md) | Installs and safely upgrades the GitHub Actions workflows bundled with Factory. |

## Scenarios

- [Get a spec ready for implementation](scenarios/ready-to-implement.md)
- [Track spec Status through the lifecycle](scenarios/track-spec-status.md)
- [Declare dependencies between specs](scenarios/spec-dependencies.md)
- [Share readiness evidence with your team](scenarios/readiness-evidence.md)
- [Add Factory's GitHub Actions workflows](scenarios/github-actions-workflows.md)
- [Keep spec Status current in CI](scenarios/sync-status-in-ci.md)
- [Name spec directories with UTC timestamps](scenarios/utc-spec-directories.md)

## Contributing

To develop or release Factory itself, see the [contributor guide](../CONTRIBUTING.md).

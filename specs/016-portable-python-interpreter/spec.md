# Feature Specification: Portable Python interpreter

**Feature Branch**: `016-portable-python-interpreter`
**Created**: 2026-12-18
**Status**: Draft
**Input**: User description: "Make every Spec Kit Factory command work on machines where `python3` is missing or is the Windows Microsoft Store shortcut, by choosing a working Python 3 interpreter instead of hard-coding `python3`."

## Background

Prepare and Graduate run their bundled helpers through Spec Kit workflows whose shell steps start
with the fixed command `python3`, and their commands require `python3 --version` before they start.
On Windows, `python3` is often only the Microsoft Store shortcut: it exists on the path but does
not run Python. Prepare then stops with "python3 resolves to the Microsoft Store shortcut" even
though a working `python` or `py -3` is installed.

Spec Kit already picks a working interpreter for command scripts declared with `scripts: py:`: the
project's `.venv` interpreter, then `python3`, then `python`, and on Windows it actually runs each
candidate so that the Store shortcut is skipped. Timestamp and Status use that mechanism and are not
affected. Spec Kit's own scripts follow one convention for this problem: the user can name any
interpreter in the environment variable `SPECKIT_PYTHON_EXECUTABLE` (or its older alias
`SPECKIT_PYTHON`), and otherwise `python3`, `python` and `py -3` are tried, each accepted only when
it actually runs Python 3. Workflow shell steps, however, run their command text unchanged through
the platform shell, so Factory has to choose the interpreter for Prepare and Graduate itself, and
does so by following that convention.

## Clarifications

### Session 2026-12-18

- Q: Should Prepare and Graduate follow Spec Kit's interpreter convention, honoring the
  `SPECKIT_PYTHON_EXECUTABLE` override first, and should Factory ever create a virtual environment
  itself? → A: Follow Spec Kit's convention: the override (`SPECKIT_PYTHON_EXECUTABLE`, else the
  older `SPECKIT_PYTHON`) first when set and working, then the project `.venv`, `python3`, `python`
  and `py -3`. Factory never creates a virtual environment; the stop message and troubleshooting
  list the remedies instead.
- Q: Which Python 3 versions count as a working interpreter? → A: Any Python 3, like Spec Kit (the
  version check requires only major version 3); the documentation names Python 3.7 as the oldest
  version the helpers support.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Prepare and Graduate run with whatever working Python is installed (Priority: P1)

A Windows user whose `python3` is the Microsoft Store shortcut, but who has a working `python` or
`py -3`, runs `/speckit-factory-prepare` or `/speckit-factory-graduate`. The command finds the
working interpreter on its own and completes as it would on a machine with a working `python3`.

**Why this priority**: today both commands stop before doing anything on such machines, so
Prepare and Graduate are unusable for a common Windows setup.

**Independent Test**: on a Windows machine where `python3` is the Store shortcut and `python` works,
run Prepare and Graduate in a disposable consumer project; both complete, and their reports name the
interpreter they used.

**Acceptance Scenarios**:

1. **Given** `python3` is the Store shortcut and `python` runs Python 3, **When** the user runs
   Prepare, **Then** Prepare uses `python`, the workflow completes, and the result matches a run on
   a machine with a working `python3`.
2. **Given** the project has a working `.venv` interpreter, **When** the user runs Prepare or
   Graduate, **Then** the `.venv` interpreter is used even if `python3` also works.
3. **Given** only the Windows launcher `py -3` runs Python 3, **When** the user runs Prepare or
   Graduate, **Then** `py -3` is used.
4. **Given** `SPECKIT_PYTHON_EXECUTABLE` (or, when that is unset or empty, `SPECKIT_PYTHON`) names a working
   Python 3, **When** the user runs Prepare or Graduate, **Then** that interpreter is used, even if
   a `.venv` or `python3` also works, and it is reported as coming from that variable.
5. **Given** `python3` works and no override is set, **When** the user runs Prepare or Graduate on
   Linux or macOS, **Then** behavior is unchanged from today apart from the reported interpreter.
6. **Given** Graduate needs to run its controller directly (outside the workflow), **When** it
   does, **Then** it uses the same interpreter it passed to the workflow.

---

### User Story 2 - Clear stop when no working Python exists (Priority: P1)

A user with no working Python 3 runs Prepare or Graduate. The command stops before running anything,
lists every candidate it tried and why each failed, and says how to fix it.

**Why this priority**: a vague failure, or a failure halfway through a run, is worse than a clear
stop; this is the only failure mode the feature adds.

**Independent Test**: on a machine (or test environment) where none of the candidates runs
Python 3, run either command; it stops in preflight, no workflow run is created, and the message
lists all candidates.

**Acceptance Scenarios**:

1. **Given** no candidate runs Python 3, **When** the user runs Prepare or Graduate, **Then** the
   command stops before starting the workflow, changes no files, lists each candidate tried, and
   lists the remedies: set `SPECKIT_PYTHON_EXECUTABLE` to a working Python 3, turn off the Microsoft
   Store `python3` shortcut on Windows, install a real Python (for example with `uv python install`),
   or create a project `.venv`.
2. **Given** a candidate exists on the path but fails its version check (for example the Store
   shortcut, a broken `.venv`, or Python 2), **When** preflight runs, **Then** that candidate is
   skipped and the next one is tried.

---

### User Story 3 - Direct workflow runs stay safe and compatible (Priority: P2)

A maintainer or automation runs the bundled Prepare or Graduate workflow directly with
`specify workflow run`. Without choosing an interpreter, the workflow behaves as today. With the new
`python` input, only the listed interpreter values are accepted.

**Why this priority**: direct runs are a supported, documented path, and the new input must not
open a way to inject arbitrary commands into a shell step.

**Independent Test**: run each workflow directly without the input, with each allowed value
available on the machine, and with values outside the list.

**Acceptance Scenarios**:

1. **Given** no `python` input, **When** the workflow is run directly, **Then** its shell steps use
   `python3`, as today.
2. **Given** `--input python=<allowed value>`, **When** the workflow runs, **Then** every shell step
   uses that interpreter.
3. **Given** a value outside the allowed list (for example `cmd /c echo` or `python; echo`),
   **When** the workflow is started, **Then** Spec Kit refuses it before a run exists and no file is
   changed.

---

### User Story 4 - Accurate requirements and troubleshooting (Priority: P3)

A user reading Factory's help or `specify extension info factory` learns that Factory needs a
working Python 3, not specifically a command named `python3`, and finds a troubleshooting entry for
the Microsoft Store shortcut.

**Why this priority**: the current wording sends Windows users to fix a problem they do not have to
fix once this feature ships.

**Independent Test**: read the help overview, the Prepare and Graduate pages and the extension's
tool requirements; none says `python3` is required by that name, and the troubleshooting entry
explains the Store shortcut and when Timestamp and Status choose their interpreter.

**Acceptance Scenarios**:

1. **Given** the help overview and the command pages, **When** a user reads the prerequisites,
   **Then** they state the requirement as a working Python 3, named by `SPECKIT_PYTHON_EXECUTABLE`
   or found as the project's `.venv`, `python3`, `python`, or `py -3` on Windows.
2. **Given** the Store shortcut problem, **When** a user reads the troubleshooting entry, **Then** it
   explains the symptom, that Prepare and Graduate choose an interpreter on every run, and that
   Timestamp and Status choose theirs when Factory is installed or upgraded, so changing Python
   afterwards needs a reinstall or upgrade of Factory for those two.

---

### Edge Cases

- **Store shortcut**: exists on the path, but its version check does not report Python 3; it is
  skipped.
- **Override set but not working** (missing file, not Python 3): skipped like any other candidate
  and listed in the stop message if nothing else works; `SPECKIT_PYTHON` is used only when
  `SPECKIT_PYTHON_EXECUTABLE` is unset or empty. An override variable set to an empty value counts
  as unset.
- **Override path with spaces or special characters**: the shell step reads it from the
  environment variable inside fixed quotes, so the path is never inserted into the command text.
- **Broken or Python 2 `.venv`**: skipped; the next candidate is tried.
- **`python3` is Python 3 but `python` is Python 2**: `python3` is tried first and used.
- **The `py` launcher exists but has no Python 3**: `py -3` fails its check and is skipped.
- **Non-Windows systems**: `py -3` and the Windows `.venv` path are not candidates; the POSIX
  `.venv/bin/python` path is.
- **A Windows-only value passed on another platform (or the reverse)**: it is in the allowed list,
  so Spec Kit accepts it, and the shell step fails explicitly because the interpreter does not
  exist; the commands never pass such a value.
- **Python changes between preflight and the run**: the run fails explicitly at its first shell
  step; nothing is retried automatically.
- **Paths with spaces**: the project path may contain spaces; the `.venv` candidates are relative
  to the project root, which is the shell steps' working directory, so no quoting of absolute paths
  is needed.
- **Status fallback script**: when Status runs Spec Kit's `check_prerequisites.py` itself, it uses
  the interpreter at the start of its own rendered script command, never a hard-coded `python3`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Prepare and Graduate MUST, during preflight, try these interpreter candidates in this
  order and select the first one whose version check succeeds and reports Python 3: the interpreter
  named by `SPECKIT_PYTHON_EXECUTABLE`, or by `SPECKIT_PYTHON` when the former is unset or empty (Spec Kit's
  override convention); the project's `.venv` interpreter (`.venv\Scripts\python.exe` on Windows,
  `.venv/bin/python` elsewhere); `python3`; `python`; and on Windows only `py -3`.
- **FR-002**: A candidate counts as working only if running it with a version check succeeds and
  reports major version 3; being present on the path MUST NOT be enough.
- **FR-003**: If no candidate works, Prepare and Graduate MUST stop before starting any workflow
  run or changing any file, and MUST report every candidate tried, why each failed, and the
  remedies: set `SPECKIT_PYTHON_EXECUTABLE` to a working Python 3, turn off the Microsoft Store
  `python3` shortcut on Windows, install a real Python (for example with `uv python install`), or
  create a project `.venv`. Factory MUST NOT create a virtual environment or install Python itself.
- **FR-004**: The Prepare and Graduate workflows MUST each accept an optional input `python` with
  default `python3`, whose allowed values are exactly these fixed texts: `python3`, `python`,
  `py -3`, `.venv\Scripts\python.exe`, `.venv/bin/python`, and, for the override, a reference to
  the environment variable that supplied it in each platform shell's syntax
  (`"%SPECKIT_PYTHON_EXECUTABLE%"` and `"%SPECKIT_PYTHON%"` for Windows,
  `"$SPECKIT_PYTHON_EXECUTABLE"` and `"$SPECKIT_PYTHON"` elsewhere). The override's path itself MUST
  never be passed as an input value.
- **FR-005**: Every shell step in both workflows MUST start with the `python` input as its
  interpreter. That input MUST be the only placeholder in any shell step's command text; all other
  inputs MUST still reach the helpers only through environment variables.
- **FR-006**: A `python` value outside the allowed list MUST be refused by Spec Kit before a run is
  created, so no step runs and no file changes.
- **FR-007**: Prepare and Graduate MUST pass the selected interpreter to their workflow as
  `--input python=<value>`. Prepare MUST still pass `force=true` only in force mode, and Graduate
  MUST keep its existing inputs unchanged.
- **FR-008**: Wherever Graduate runs its controller directly, it MUST use the same interpreter it
  selected in preflight.
- **FR-009**: Prepare and Graduate MUST state in their result which interpreter was used and, when
  it came from the override, which environment variable named it.
- **FR-010**: Running either workflow directly without the `python` input MUST behave as today and
  use `python3`.
- **FR-011**: No Factory command or workflow MUST invoke a hard-coded `python3` other than as an
  allowed value or the default of the `python` input.
- **FR-012**: Timestamp and Status MUST keep using Spec Kit's resolved script interpreter
  (`scripts: py:` with `{SCRIPT}`). When Status runs Spec Kit's `check_prerequisites.py` itself, it
  MUST use the interpreter at the start of its rendered `{SCRIPT}` command.
- **FR-013**: Before changing the extension's tool requirements, the plan MUST confirm at the Spec
  Kit `v1.4.8` tag how an extension's `requires.tools` list is used. The `python3` entry MUST then be
  replaced so it no longer implies that this exact command name is required, with a comment stating
  that a working Python 3 is required.
- **FR-014**: The versions of both workflows MUST be increased.
- **FR-015**: Automated tests that need no Copilot MUST cover:
  - both workflows declare the `python` input with exactly the allowed values and default `python3`;
  - every shell step starts with that input, and no other placeholder appears in any command text;
  - the Prepare and Graduate command texts describe the candidate order, the real version check,
    the stop message and passing `--input python=<value>`;
  - no command or workflow text invokes a hard-coded `python3` outside the input definition;
  - Timestamp and Status still use `scripts: py:` with `{SCRIPT}`, and the Status fallback names the
    `{SCRIPT}` interpreter;
  - the shipped Prepare and Graduate workflows run with the real Spec Kit CLI using
    `--input python=<value>` with the first working candidate on the test machine (found in the
    FR-001 order), without rewriting their command text, and are skipped with a reason when no
    candidate works. The one exception is Graduate's `phase` step, whose command the test harness
    replaces with a Copilot test double; that replacement still starts with the `python` input;
  - one run of each shipped workflow without the input, skipped with a reason where `python3` does
    not run Python 3;
  - a run of each shipped workflow with the override: `SPECKIT_PYTHON_EXECUTABLE` set to the test
    interpreter and the matching variable reference passed as the `python` input;
  - an invalid `python` value (for example `cmd /c echo`) is refused before a run exists.
  Tests MUST pass on Windows, including where `python3` is the Microsoft Store shortcut, and on
  Linux.
- **FR-016**: Documentation MUST be updated: the prerequisites in the help overview and in the
  Prepare and Graduate pages state the actual requirement (FR-001), including the
  `SPECKIT_PYTHON_EXECUTABLE` override and Python 3.7 as the oldest supported version; the preflight node in both "How it runs" flowcharts names
  the interpreter selection; and a troubleshooting entry covers the Microsoft Store shortcut, the
  remedies of FR-003, and when Timestamp and Status choose their interpreter.

### Key Entities

- **Interpreter candidate**: one of the fixed values of FR-001, with the platforms on which it is
  tried. Never an arbitrary command; an override path is only ever referenced through its
  environment variable.
- **Selected interpreter**: the first working candidate, chosen per command run, passed to the
  workflow as the `python` input and reported in the result, including whether it came from the
  override.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a Windows machine where `python3` is the Microsoft Store shortcut and `python` or
  `py -3` works, Prepare and Graduate complete in 100% of runs that would complete on a machine with
  a working `python3`.
- **SC-002**: When no working Python 3 is available, 100% of Prepare and Graduate runs stop before
  any workflow run is created, and the message names every candidate tried.
- **SC-003**: 100% of attempted `python` values outside the allowed list are refused before a run
  exists, with no file changed.
- **SC-004**: On machines where `python3` works and no override is set, outcomes of Prepare and
  Graduate are identical to today apart from the reported interpreter.
- **SC-005**: Zero Factory command or workflow texts invoke `python3` other than as an allowed value
  or default of the `python` input.
- **SC-006**: The full automated test suite passes on Windows, with `python3` being the Store
  shortcut, and on Linux.

## Assumptions

- Spec Kit 1.4.8 remains the compatibility baseline. Its workflow inputs support a fixed list of
  allowed values that it enforces before a run starts (confirmed for spec 015), and workflow shell
  steps do not choose an interpreter themselves.
- The override convention (`SPECKIT_PYTHON_EXECUTABLE`, older alias `SPECKIT_PYTHON`, then
  `python3`, `python`, `py -3`, each verified by running it) is Spec Kit's own script convention,
  confirmed at the `v1.4.8` tag (`scripts/powershell/common.ps1`, `scripts/bash/common.sh`) and
  introduced by github/spec-kit#4445. Spec Kit's `v1.4.8` documentation does not describe it, so
  Factory's help does.
- Factory does not create virtual environments or install Python; Spec Kit does not either at
  1.4.8 (an automatic `uv` fallback is only proposed, in the unmerged github/spec-kit#4674).
- The `.venv` candidates are relative to the project root, which is the working directory of both
  the command preflight and the workflow shell steps.
- "Python 3" means major version 3, matching Spec Kit's own check; Factory enforces no stricter
  minimum. The helpers use only the standard library and need Python 3.7 or later (measured with
  vermin); the documentation states 3.7 as the oldest supported version, and an older Python 3 may
  fail during the run rather than in preflight.
- Timestamp and Status are not changed in behavior: Spec Kit chooses their interpreter when Factory
  is installed or upgraded, and that remains Spec Kit's responsibility.
- The Graduate harness and the Prepare tests stop rewriting the workflows' command text, except
  that the Graduate harness still replaces the `phase` step's command with its Copilot test double
  (started with the `python` input); they pass
  the first working candidate, or the override pointing at the test interpreter, through the new
  input instead. A candidate may be a different Python installation than the one running the tests;
  the helpers need only the standard library.
- Adding the optional `python` input is backward compatible: direct runs without it keep their
  current behavior, so no migration guidance is needed beyond the documentation update.

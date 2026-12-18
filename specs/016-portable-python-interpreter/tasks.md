# Tasks: Portable Python interpreter for Prepare and Graduate

**Input**: Design documents from `specs/016-portable-python-interpreter/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Requested by the spec (FR-015, SC-003, SC-005, SC-006). In each story, test tasks come
before the implementation they cover.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (US1–US4)

## Path Conventions

Extension source in `src/factory/`, tests in `tests/`, help in `docs/`. Run tests with
`python -m unittest discover -s tests -p "<module>.py"`. On Windows the test machine's `python3` is
the Microsoft Store shortcut; use `python`.

---

## Phase 1: Setup

**Purpose**: A test helper that picks an interpreter the way the commands do.

- [X] T001 Create tests/python_candidates.py (test-only, standard library). It provides:
  - `select()`: tries the candidates of data-model.md `Interpreter candidate` in table order, applying `Interpreter candidate.Tried when` (override `SPECKIT_PYTHON_EXECUTABLE`, else `SPECKIT_PYTHON`, only when non-empty; the `.venv` value for the platform relative to a given project root; `python3`; `python`; `py -3` on Windows only) and running `Interpreter candidate.Command used for the version check`. It returns the first whose `--version` exits 0 and whose stdout or stderr starts with `Python 3.` (data-model.md `Version check result.outcome`, research.md R9), or `None`.
  - `input_value(candidate)`: the allowed text (data-model.md `Interpreter candidate.python input value`, one of `Interpreter value.enum`).
  - `cli_argument(candidate)`: the text passed after `--input` (data-model.md `Interpreter candidate.Text passed after --input`), with doubled `%` for Windows override references (research.md R4).
  - `works(command)`: the version check for one command, used for the shipped-default skips.

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: Both workflows declare the `python` input and start every shell step with it, and the
test harnesses run the shipped run lines through that input. Every story depends on this phase.

- [X] T002 Update tests/test_extension.py for the new workflow shape, per contracts/workflow-python-input.md:
  - both prepare.yml and graduate.yml declare `python` with exactly data-model.md `Interpreter value.type`, `Interpreter value.default` and `Interpreter value.enum` (same values, same order);
  - every shell step's `run` (including nested `drive`/`run` steps) starts with `{{ inputs.python }} ` and contains no other `{{`;
  - `strict` is not set;
  - every other input still reaches the helpers only through `env` (`PREPARE_FORCE`, `PREPARE_REPORT`, `GRADUATE_*`);
  - versions are `0.3.0` (prepare) and `0.4.0` (graduate).

  Replace the existing `PrepareManifestTests` assertion "no `{{` in any `run` line" with the single-placeholder rule.
- [X] T003 [P] Update src/factory/workflows/prepare.yml: add the `python` input (data-model.md `Interpreter value.type`, `.default`, `.enum`) with a short description; start both `run` lines with `{{ inputs.python }} ` instead of `python3 `; keep the `force` input and all `env` bindings; set `version: 0.3.0`; extend the header comment to say the `python` input is the only placeholder in a run line and is limited to fixed values
- [X] T004 [P] Update src/factory/workflows/graduate.yml the same way: add the `python` input (data-model.md `Interpreter value.type`, `.default`, `.enum`); start all five `run` lines (`begin`, `decide`, `phase`, `record`, `end`) with `{{ inputs.python }} `; keep `feature`, `regenerate`, `holder` and every `env` binding unchanged; set `version: 0.4.0`
- [X] T005 Update tests/test_prepare.py `WorkflowRunTests.run_workflow`: copy the shipped prepare.yml unchanged into the test skill folder; pass `--input <cli_argument>` from tests/python_candidates.py `select()` unless the test passes its own `python` input or asks for none; skip with a reason when no candidate works; remove `PREPARE_TEST_PYTHON` and the `python3` rewrite; update the class docstring
- [X] T006 Update tests/graduate_harness.py:
  - `derive_workflow` replaces only the `phase` step's command, as `{{ inputs.python }} graduate_dispatch.py` (the Copilot test double), and leaves every other run line as shipped;
  - `start` adds `--input <cli_argument>` from tests/python_candidates.py `select()` unless the caller passes `python` explicitly or asks for none;
  - remove `interpreter()`, the `shell` parameter and `GRADUATE_TEST_PYTHON`.

**Checkpoint**: The existing Prepare and Graduate workflow-run tests pass on Windows (where `python3`
is the Store shortcut) and on Linux, with no run line rewritten except the Graduate test double.

---

## Phase 3: User Story 1 - Prepare and Graduate run with whatever working Python is installed (Priority: P1) 🎯 MVP

**Goal**: Both commands select the first working candidate in preflight, pass it to the workflow,
use it for Graduate's controller, and report it.

**Independent Test**: In a disposable consumer project on Windows, where `python3` is the Store
shortcut and `python` works, Prepare and Graduate complete and report `python` as the interpreter.

### Tests for User Story 1

- [X] T007 [P] [US1] Add workflow-run tests in tests/test_prepare.py, using the real Spec Kit CLI and skipping with a reason when it is missing:
  - **Override run**: `SPECKIT_PYTHON_EXECUTABLE` names a venv interpreter created with `python -m venv` under a folder whose name contains a space. Pass the override value via `cli_argument`. The run completes and installs the workflows.
  - **`.venv` run**: a project `.venv` created the same way, with the platform's `.venv` value. The run completes.

  See data-model.md `Interpreter candidate` and `Interpreter value.enum`.
- [X] T008 [P] [US1] Add the same override and `.venv` runs for Graduate in tests/test_graduate_workflow.py (using tests/graduate_harness.py). Each run queues the existing `FIRST_PASS` fixtures, and the graduation ends in state `done` with result `ready`, as in the existing full-pass test.
- [X] T009 [US1] Update the Prepare and Graduate instruction tests in tests/test_extension.py (`PrepareInstructionTests` and the Graduate command-text tests). Remove the `` `python3 --version` `` phrase (tests/test_extension.py:352). Require phrases for:
  - the candidate order including `SPECKIT_PYTHON_EXECUTABLE`, `SPECKIT_PYTHON`, `.venv\Scripts\python.exe`, `.venv/bin/python`, `python3`, `python`, `py -3`;
  - the real version check (`--version`, `Python 3.`);
  - `--input python=` and the doubled `%%` for Windows override references;
  - reporting the interpreter and its source (data-model.md `Selection.source`);
  - for Graduate, that `<controller>` uses the selected interpreter (data-model.md `Selection.controller command`).

  Keep "do not retry automatically" and the existing force phrases.

### Implementation for User Story 1

- [X] T010 [US1] Update src/factory/commands/prepare.md per contracts/interpreter-preflight.md (Preflight 1–2, Launch, Reporting):
  - replace the `python3 --version` part of preflight check 2 with the interpreter selection, in the order and under the conditions of data-model.md `Interpreter candidate.Tried when`, checking each with `Interpreter candidate.Command used for the version check` (data-model.md `Version check result.outcome`);
  - add `--input <python argument>` to both launch commands (data-model.md `Interpreter candidate.Text passed after --input`), passed as one argument quoted so the shell does not expand it;
  - allow only `python` and `force=true` as inputs;
  - in the report, state the interpreter and its source before the force-mode line (data-model.md `Selection.interpreter`, `Selection.source`).
- [X] T011 [US1] Update src/factory/commands/graduate.md per contracts/interpreter-preflight.md:
  - replace the `python3 --version` part of check 3 with the interpreter selection, in the order and under the conditions of data-model.md `Interpreter candidate.Tried when`, checking each with `Interpreter candidate.Command used for the version check` (data-model.md `Version check result.outcome`);
  - redefine `<controller>` as the selected interpreter's command (data-model.md `Interpreter candidate.Command used for the version check`, as `Selection.controller command`) followed by the quoted `graduate.py` path;
  - add `--input <python argument>` to the step 4 run command (data-model.md `Interpreter candidate.Text passed after --input`), keeping `feature`, `holder` and `regenerate`;
  - report the interpreter and its source with the run result (data-model.md `Selection.source`).

  Because the "Revoke consent" path runs the controller, it also needs the interpreter check: change "complete only checks 1 and 2" to also include the interpreter selection.

**Checkpoint**: On Windows with the Store shortcut, both commands select a working interpreter;
SC-001 and SC-004 hold.

---

## Phase 4: User Story 2 - Clear stop when no working Python exists (Priority: P1)

**Goal**: With no working candidate, both commands stop before anything runs, list every
candidate's outcome and the remedies.

**Independent Test**: Read both command texts against contracts/interpreter-preflight.md
(Preflight 3); in a consumer project with no Python on `PATH`, no `.venv` and no override, the
command stops and no run directory exists.

### Tests for User Story 2

- [X] T012 [US2] Add instruction checks in tests/test_extension.py for both command texts:
  - the stop happens before any workflow run, controller call or file change;
  - every candidate tried is listed with its outcome from data-model.md `Version check result.outcome` (`not set`, `not found`, `failed`, `not Python 3`), as data-model.md `Selection.attempts`;
  - the remedies are named: `SPECKIT_PYTHON_EXECUTABLE`, App execution aliases, `uv python install`, `uv venv .venv`;
  - there is a link to the help's Python section;
  - there is an instruction never to create a virtual environment or install Python;
  - an override that is set but fails is skipped, not fatal.

### Implementation for User Story 2

- [X] T013 [US2] Add the stop rules to src/factory/commands/prepare.md and src/factory/commands/graduate.md per contracts/interpreter-preflight.md (Preflight 3): list every attempt as data-model.md `Selection.attempts`, each with its outcome from data-model.md `Version check result.outcome`; then the remedies and the help link https://github.com/markusheiliger/speckit-factory/blob/main/docs/README.md#python. Use an absolute URL, because command files are distributed without `docs/`. Run this after T010 and T011, which edit the same files.

**Checkpoint**: SC-002 holds.

---

## Phase 5: User Story 3 - Direct workflow runs stay safe and compatible (Priority: P2)

**Goal**: Without the input, the workflows behave as today; only the allowed values run.

**Independent Test**: Run each shipped workflow directly without the input, with allowed values, and
with `cmd /c echo` and `python; echo`.

### Tests for User Story 3

- [X] T014 [P] [US3] Add tests to tests/test_prepare.py `WorkflowRunTests`:
  - **Shipped default**: one run of the shipped prepare.yml without a `python` input completes. Skip it with the reason "python3 does not run Python 3 here" when tests/python_candidates.py `works("python3")` is false.
  - **Refused values**: `python=cmd /c echo` and `python=python; echo` each exit non-zero, name the allowed values, create no entry under `.specify/workflows/runs/`, and leave `.github/workflows/` and the manifest unchanged (data-model.md `Interpreter value.enum`).
- [X] T015 [P] [US3] Add the same shipped-default (skipped likewise) and refused-value tests for graduate.yml in tests/test_graduate_workflow.py, via tests/graduate_harness.py `start`. With a refused value, no run directory is created and the graduation state is unchanged.
- [X] T016 [US3] Add a check in tests/test_extension.py (FR-011, SC-005) that no hard-coded `python3` is invoked:
  - **Forbidden in .yml files under src/factory/workflows/**: a `run` line starting with `python3`.
  - **Forbidden in .md files under src/factory/commands/**: `python3` followed by whitespace and an argument (regex `\bpython3\s+(-|")`, which matches `python3 -c`, `python3 --version` and `python3 "<path>"`).
  - **Allowed**: `python3` as a listed candidate (for example `` `python3` ``, `python3,`), as the name of the `python3.exe` App execution alias, and as the `python` input's `enum` and `default`.
  - **Out of scope**: shebang lines in `.py` files.

  Also assert that the check flags a sample `python3 -c …` line, so the regex is proven to work.

### Implementation for User Story 3

- [X] T017 [US3] Fix any remaining hard-coded `python3` invocation that T016 reports in src/factory/commands/ or src/factory/workflows/. The input declarations from T003 and T004 already provide the refusal.

**Checkpoint**: SC-003 and SC-005 hold.

---

## Phase 6: User Story 4 - Accurate requirements and troubleshooting (Priority: P3)

**Goal**: The manifest and the help state the real requirement and explain the Store shortcut.

**Independent Test**: `specify extension info factory` shows `Python 3: >=3.7 (required)`. The help's
Python section explains the selection, the override, Timestamp and Status, and the Store shortcut,
and the Prepare, Graduate and Timestamp pages link to it.

### Tests for User Story 4

- [X] T018 [US4] Add checks in tests/test_extension.py:
  - `extension.yml` `requires.tools` has an entry `name: "Python 3"`, `version: ">=3.7"`, `required: true`, and no entry named `python3`;
  - docs/README.md has a `### Python` section that names `SPECKIT_PYTHON_EXECUTABLE`, `py -3` and App execution aliases;
  - docs/commands/prepare.md, docs/commands/graduate.md and docs/commands/timestamp.md link to `../README.md#python`;
  - no file under docs/ says "Python 3 as `python3`".

### Implementation for User Story 4

- [X] T019 [P] [US4] Update src/factory/extension.yml `requires.tools` per contracts/workflow-python-input.md (Extension manifest) and research.md R7: replace the `python3` entry with `name: "Python 3"`, `version: ">=3.7"`, `required: true`. Add a comment that any working Python 3 interpreter is accepted (the override, the project `.venv`, `python3`, `python`, or `py -3` on Windows) and that `specify extension info` only displays this list.
- [X] T020 [P] [US4] Add a `### Python` subsection under Prerequisites in docs/README.md, replacing the bullet "Python 3 as `python3`" with a link to it. This subsection is the single authoritative text (plan.md documentation impact assessment). It covers:
  - the requirement: Python 3, 3.7 or later, standard library only;
  - how Prepare and Graduate choose an interpreter on every run (data-model.md `Interpreter candidate` order) and report it;
  - how Timestamp and Status get theirs from Spec Kit when Factory is installed or upgraded (`.venv`, `python3`, `python`, otherwise Spec Kit's own Python; the override does not apply to them), so a later Python change needs a Factory reinstall or upgrade for those two;
  - troubleshooting "python3 resolves to the Microsoft Store shortcut", with the symptom and the remedies from contracts/interpreter-preflight.md (Preflight 3).
- [X] T021 [P] [US4] Update docs/commands/prepare.md:
  - the Prerequisites line names "a working Python 3" with a link to `../README.md#python`;
  - the "How it runs" flowchart's preflight node reads "Preflight: skill resources, specify, Python 3 selection, repository root";
  - the report section mentions the interpreter line;
  - keep the `%%{init: {"flowchart": {"curve": "linear"}}}%%` line.
- [X] T022 [P] [US4] Update docs/commands/graduate.md: the Prerequisites line names "a working Python 3" with a link to `../README.md#python`, and the "How the command runs" preflight node names the Python 3 selection
- [X] T023 [P] [US4] Replace the interpreter sentences in docs/commands/timestamp.md (Prerequisites) with "A working Python 3; see [Python](../README.md#python)."

**Checkpoint**: SC-006's documentation part and US4 hold.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T024 Update src/factory/commands/status.md (FR-012): when it runs `.specify/scripts/python/check_prerequisites.py` itself, start it with the interpreter at the beginning of its `Run` command (the text before the Factory helper path), without adding another `{SCRIPT}` placeholder. Add a phrase check in tests/test_extension.py. Confirm that Timestamp and Status still declare `scripts: py:` and use `{SCRIPT}`, and that the Status upgrade tests (tests/test_status_consumer.py and the upgrade tests) still pass with the changed text.
- [X] T025 Render every changed Mermaid flowchart in docs/commands/prepare.md and docs/commands/graduate.md with the Mermaid CLI, confirm each starts with `%%{init: {"flowchart": {"curve": "linear"}}}%%`, and check every relative link and anchor in the changed documentation, including `../README.md#python`
- [X] T026 Run the static check from quickstart.md section 2 (`git grep -n "python3" -- src/factory`) and confirm that only the expected occurrences remain
- [X] T027 Run the full suite on Windows (`python -m unittest discover -s tests`) and record the result in specs/016-portable-python-interpreter/quickstart.md (Recorded results)
- [X] T028 Run the full suite on Linux or WSL2 and record the result in specs/016-portable-python-interpreter/quickstart.md (Recorded results)
- [ ] T029 Run consumer checks C1–C9 from specs/016-portable-python-interpreter/quickstart.md in a disposable consumer project on Windows and on Linux, and record the results there

---

## Dependencies & Execution Order

### Phase dependencies

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    setup["Phase 1: Setup"] --> foundation["Phase 2: Foundational"]
    foundation --> us1["Phase 3: US1 selection (MVP)"]
    us1 --> us2["Phase 4: US2 stop"]
    foundation --> us3["Phase 5: US3 direct runs"]
    foundation --> us4["Phase 6: US4 requirements and docs"]
    us2 --> polish["Phase 7: Polish"]
    us3 --> polish
    us4 --> polish
```

- T003 and T004 need T002 written first (tests first), and T005 and T006 need T001, T003 and T004.
- US2 edits the same command files as US1 (T010, T011 → T013), so it follows US1.
- US3 and US4 depend only on Phase 2.
- T009, T012, T016 and T018 all edit tests/test_extension.py: run them one after the other.
- T007 and T014 share tests/test_prepare.py: split them by test method, or run them one after the other.

### Within each story

Tests first, then implementation in task order.

## Parallel Opportunities

- Phase 2: T003 and T004 (different workflow files).
- After Phase 2: US1 (T007, T008), US3 (T014, T015) and US4 (T019–T023) can proceed in parallel
  where their files differ.
- US4: T019–T023 each change a different file.

### Parallel example: after Phase 2

```text
T008 Graduate override and .venv runs in tests/test_graduate_workflow.py
T019 extension.yml requires.tools
T020 docs/README.md Python section
T021 docs/commands/prepare.md
T022 docs/commands/graduate.md
T023 docs/commands/timestamp.md
```

## Implementation Strategy

### MVP (User Story 1)

1. Phases 1 and 2. Run lines and harnesses now pass through the input, and the suite is green on
   Windows without `python3`.
2. Phase 3; stop and validate: on Windows with the Store shortcut, Prepare and Graduate select
   `python` and complete.

Don't release after the MVP alone. The clear stop (US2) is the only new failure mode and must ship
with it.

### Incremental delivery

1. Setup and Foundational → US1 → US2: releasable command behavior.
2. US3 (direct-run safety proof) and US4 (manifest and docs).
3. Polish, including the Windows and Linux records required by the constitution.

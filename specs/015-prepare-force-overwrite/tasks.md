# Tasks: Prepare force overwrite

**Input**: Design documents from `specs/015-prepare-force-overwrite/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Requested by the spec (FR-014, SC-002, SC-004, SC-005, SC-006). In each story, test
tasks come before the implementation they cover.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (US1–US4)

## Path Conventions

Extension source in `src/factory/`, tests in `tests/`, help in `docs/`. Run tests with
`python -m unittest discover -s tests -p "<module>.py"`.

---

## Phase 1: Setup

**Purpose**: Declare the workflow input and pass it to the helper.

- [X] T001 Add the optional input `force` to src/factory/workflows/prepare.yml with `type: string`, `enum: ["true", "false"]` and `default: "false"` (data-model.md `Force mode.value`), pass it to both steps as `PREPARE_FORCE: '{{ inputs.force }}'` through `env` (never in `run`), keep `PREPARE_REPORT` on `validate`, and bump the workflow `version` to `0.2.0`, per contracts/prepare-workflow.md
- [X] T002 Update `PrepareManifestTests.test_workflow_is_shell_only_and_validates_the_report_through_env` in tests/test_extension.py for the new shape: the `force` input with exactly that type, enum and default; `PREPARE_FORCE` on both steps; `PREPARE_REPORT` still on `validate`; no `{{` in any `run` line; version `0.2.0`

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: Force-mode parsing, the report's `force` flag and its validation, the race fault hook
and the test harness. Every story depends on this phase.

- [X] T003 Extend the test harness in tests/test_prepare.py: `Project.run`/`Project.apply` accept a `force` argument that sets `PREPARE_FORCE` (unset when not given), `Project.validate` accepts the force value, and `WorkflowRunTests.run_workflow` accepts `--input` pairs, copies `prepare.yml` into the test skill folder with only `python3` replaced by the quoted test interpreter (research.md R7), and returns the CLI exit code, the parsed JSON or raw error text, and the run state when a run exists
- [X] T004 Add foundational tests in tests/test_prepare.py: `apply` and `validate` refuse a `PREPARE_FORCE` other than `true` or `false` (for example `True`, `yes`, empty) with exit 1 before creating `.github/`, the lock or the manifest; reports carry `"force": false` without the variable and `"force": true` with `true`; `validate` rejects a report without `force`, with a non-boolean `force`, with `force` different from `PREPARE_FORCE`, and with an `overwritten` entry when force is off (data-model.md `Report.force`, `Report.files[].action`); update the existing report validation and first-run report assertions for the new top-level key
- [X] T005 Implement in src/factory/workflows/prepare.py: read and validate `PREPARE_FORCE` for `apply` and `validate` before any lock or state access (data-model.md `Force mode.value`); add `overwritten` to `ACTIONS`; emit `{"force": <bool>, "files": [...]}` from `apply`; extend `validate_report` to require exactly the keys `force` and `files`, `Report.force` as a boolean equal to the run's force mode, and `overwritten` only when force is on (data-model.md `Report.force`, `Report.files[].action`); update the module docstring and usage text
- [X] T006 Add the test-only fault point `race:<name>` in src/factory/workflows/prepare.py at the existing `before-publish` location: append one byte to the destination, or create it when missing, then continue (research.md R6, contracts/prepare-workflow.md)

**Checkpoint**: All existing Prepare tests pass with the new report shape; force mode has no effect
on classification yet.

---

## Phase 3: User Story 1 - Reset changed workflows to the bundled versions (Priority: P1) 🎯 MVP

**Goal**: `/speckit-factory-prepare force` replaces changed Prepare-managed files, updates their
records and reports them as `overwritten`.

**Independent Test**: Run Prepare, edit an installed workflow, run Prepare with force. The file
matches the bundle, the record matches the new content, and the report lists the file as
`overwritten` and states that force was used. A following run without force reports `unchanged`.

### Tests for User Story 1

- [X] T007 [US1] Add `ForceResetTests` in tests/test_prepare.py covering decision table rows 5 and 6 in data-model.md: a changed managed file is `skipped-modified` without force and `overwritten` with force (bytes equal the bundle, manifest updated); several changed files are each overwritten and listed; a changed file equal to the bundle is `unchanged` with the `realigned` reason and only its record changes (its bytes and modification time stay the same on every platform; on POSIX also its inode); a following run without force reports every file `unchanged`; the forced report's `force` is `true`

### Implementation for User Story 1

- [X] T008 [US1] Implement rows 5 and 6 of the data-model.md decision table in `Prepare.apply` in src/factory/workflows/prepare.py: with force, a recorded regular file whose hash differs from its record is either re-recorded with an atomic manifest save (content equals the bundle; reason `realigned`) or published with `expected` set to its current hash (action and reason `overwritten`), and in both cases its record is updated to the bundled hash (data-model.md `Ownership record.files[path]`; never add an entry for a file Prepare did not write); add the non-empty `overwritten` and `realigned` texts to `REASONS` (research.md R3; data-model.md `Report.files[].reason`); without force, keep `skipped-modified`/`modified`
- [X] T009 [US1] Update src/factory/commands/prepare.md per contracts/prepare-command.md: replace "Prepare takes no input" with the argument rules (empty, or exactly `force` after trimming); launch with `--input force=true` when the argument is `force`; report whether force mode was used from `step_results.apply.output.data.force`; explain `overwritten` (local changes replaced, no copy kept, use `git diff` or the commit or stash made beforehand) and the realigned `unchanged`
- [X] T010 [US1] Replace the sentence "Do not pass inputs and do not retry automatically." at src/factory/commands/prepare.md:48 with one that passes no input other than `--input force=true` and still says "do not retry automatically"; then update `PrepareInstructionTests` in tests/test_extension.py to keep the existing "do not retry automatically" phrase and add the force launch and reporting phrases from T009

**Checkpoint**: The MVP is usable: force resets changed managed files.

---

## Phase 4: User Story 2 - Force never touches files Prepare does not own (Priority: P1)

**Goal**: Untracked files, non-regular paths, files that change during the run and retired files
stay protected with force on.

**Independent Test**: Place an untracked file (different and identical content), a symbolic link
and a folder at bundled paths, run with force, and check nothing changed or was recorded.

### Tests for User Story 2

- [X] T011 [P] [US2] Add `ForceProtectionTests` in tests/test_prepare.py, each run with force off and on and asserting identical files, manifest and per-file results in both modes (SC-002, SC-004), for these rows of the data-model.md decision table and race outcomes:
  - row 3: an untracked file with different and with identical bytes stays byte-for-byte unchanged and out of the manifest;
  - row 4: a recorded path that is a folder, and a symbolic link when the platform allows creating one (otherwise skip with the reason);
  - row 1: a retired file is neither deleted nor recreated;
  - row 2: a missing destination is `installed` (reason `installed`, and `reinstalled` for a recorded file that went missing);
  - row 7: a recorded file matching its record and the bundle is `unchanged` and not rewritten;
  - row 8: a recorded unmodified file with outdated content is `upgraded` and its record updated;
  - `race:<name>` before an install gives `appeared-during-run`;
  - `race:<name>` before a forced overwrite and before an upgrade gives `changed-during-run`, and the raced content is kept.

### Implementation for User Story 2

- [X] T012 [US2] Confirm that the check order in `Prepare.apply` in src/factory/workflows/prepare.py (missing, untracked, non-regular, then the hash checks) means none of the protected cases reaches the force branch. Fix any case T011 shows failing without widening force beyond rows 5 and 6.

**Checkpoint**: US1 and US2 together satisfy SC-001–SC-004.

---

## Phase 5: User Story 3 - Use force from the command or a direct workflow run (Priority: P2)

**Goal**: The workflow input and the command argument agree, and invalid values are refused before
anything is written.

**Independent Test**: Run the shipped workflow with `force=true`, `force=false`, without the input,
and with invalid values; run the command with `force`, without an argument and with an unknown one.

### Tests for User Story 3

- [X] T013 [P] [US3] Add workflow-run tests in tests/test_prepare.py using the real Spec Kit CLI (skip with a reason when it is missing):
  - `force=true` overwrites a changed managed file and records `"force": true`;
  - `force=false` and an omitted input keep it `skipped-modified` with `"force": false`;
  - `True`, `yes` and an empty value exit non-zero, name the allowed values `true` and `false`, create no run under `.specify/workflows/runs/`, and leave the workflows and the manifest unchanged.

  Also fix the two existing `WorkflowRunTests` for the new harness return values.
- [X] T014 [P] [US3] Add command instruction checks in tests/test_extension.py for the argument rules: an unknown argument (examples `Force`, `--force`, extra words) stops before running anything and shows the usage `/speckit-factory-prepare [force]`

### Implementation for User Story 3

- [X] T015 [US3] Add the unknown-argument refusal to src/factory/commands/prepare.md per contracts/prepare-command.md (Invocation, Sequence, Never): the check comes before preflight, Prepare reports the usage and runs nothing, and it never passes any input other than `force=true`

**Checkpoint**: Both entry points behave the same; SC-005 holds.

---

## Phase 6: User Story 4 - Recover from an interrupted forced overwrite (Priority: P3)

**Goal**: An interrupted forced run recovers like any other run.

**Independent Test**: Interrupt a forced overwrite before and after publication, then run again with
and without force.

### Tests for User Story 4

- [X] T016 [US4] Add `ForceRecoveryTests` in tests/test_prepare.py:
  - `after-publish:<name>` during a forced overwrite: the next run without force records the published file and reports `unchanged` (US4 scenario 1).
  - `before-publish:<name>` during a forced overwrite: the next run discards the scratch files. Without force it reports `skipped-modified`; with force it reports `overwritten` (US4 scenario 2).
  - `link-error:<name>` during a forced overwrite: explicit failure, the user's file is unchanged, and a later run succeeds.
  - No scratch files or `pending.json` remain after any successful rerun.
  - With force on, a malformed manifest stops Prepare with an explicit error before any write, and a held `prepare.lock` refuses the run; in both cases every workflow file and the manifest stay unchanged (FR-010).

### Implementation for User Story 4

- [X] T017 [US4] Confirm that `Prepare.recover` and `publish` in src/factory/workflows/prepare.py handle a forced publication whose `pending.json` field `expected` holds the user's hash (data-model.md Pending publication) without schema changes. Fix any case T016 shows failing.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T018 [P] Update docs/commands/prepare.md:
  - Invocation `/speckit-factory-prepare [force]`, the `force` workflow input, and that unknown arguments stop Prepare.
  - "How it runs" flowchart with the argument check.
  - Per-file decision flowchart with the force branch for changed managed files, including the realigned `unchanged`.
  - Results table with the `overwritten` row.
  - The report's force statement.
  - Advice to commit or stash before using force and to review with `git diff`, since Prepare keeps no backup.
- [X] T019 [P] Add a "Reset changed workflows" section to docs/scenarios/github-actions-workflows.md that gives the steps (commit or stash, run `/speckit-factory-prepare force`, review with `git diff`) and links to the command page instead of repeating its tables
- [X] T020 Render every changed Mermaid flowchart in docs/commands/prepare.md with the Mermaid CLI, confirm each starts with `%%{init: {"flowchart": {"curve": "linear"}}}%%`, and check every relative link and anchor in the changed documentation
- [X] T021 Run the full suite on Windows (`python -m unittest discover -s tests`) and record the result in specs/015-prepare-force-overwrite/quickstart.md (Recorded results)
- [X] T022 Run the full suite on Linux or WSL2 and record the result in specs/015-prepare-force-overwrite/quickstart.md (Recorded results)
- [ ] T023 Run the manual checks in specs/015-prepare-force-overwrite/quickstart.md in a disposable consumer project on Windows and on Linux, and record the results there

---

## Dependencies & Execution Order

### Phase dependencies

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    setup["Phase 1: Setup"] --> foundation["Phase 2: Foundational"]
    foundation --> us1["Phase 3: US1 reset (MVP)"]
    us1 --> us2["Phase 4: US2 protection"]
    us1 --> us3["Phase 5: US3 entry points"]
    us1 --> us4["Phase 6: US4 recovery"]
    us2 --> polish["Phase 7: Polish"]
    us3 --> polish
    us4 --> polish
```

- **US2**, **US3** and **US4** need the force branch from US1 (T008).
- T009, T010 (US1) and T014, T015 (US3) edit the same two files, so run them one after the other.
- Every task that changes src/factory/workflows/prepare.py is sequential, because they share the file.

### Within each story

Tests first, then implementation in task order.

## Parallel Opportunities

- After US1: T011 (US2), T013 and T014 (US3) and T016 (US4) can be written in parallel. T011, T013
  and T016 share tests/test_prepare.py, so split them by test class.
- Polish: T018 and T019 in parallel.

### Parallel example: after User Story 1

```text
T011 ForceProtectionTests in tests/test_prepare.py
T013 workflow-run force tests in tests/test_prepare.py (WorkflowRunTests)
T014 command argument checks in tests/test_extension.py
```

## Implementation Strategy

### MVP (User Story 1)

1. Phases 1 and 2.
2. Phase 3; stop and validate: a changed managed file is reset with force and stays `unchanged`
   afterwards.

Don't release after the MVP alone. The command must refuse unknown arguments (US3) and the
protections must be proven (US2) before force ships.

### Incremental delivery

1. Setup and Foundational → US1 → US2 → US3: a releasable force mode.
2. US4 (recovery proof).
3. Polish, including the Windows and Linux records required by the constitution.

---

description: "Task list for Prepare Repository Workflows"
---

# Tasks: Prepare Repository Workflows

**Input**: Design documents from `specs/008-prepare-workflows/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/prepare.md](contracts/prepare.md), [quickstart.md](quickstart.md)

**Tests**: Requested by FR-010. Tests run with standard-library `unittest` and must not require Copilot. Write each story's tests first and confirm they fail before implementing.

**Organization**: Tasks are grouped by user story so each story can be implemented and verified independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on incomplete tasks)
- **[Story]**: User story the task serves (US1, US2, US3)

## Path Conventions

Extension source lives in `src/factory/`, repository tests in `tests/`. Run tests with `python -m unittest discover -s tests` (single module: `-p test_prepare.py`).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the packaged files and registration the helper and command depend on.

- [X] T001 [P] Create the inactive placeholder workflow in `src/factory/github/workflows/speckit-sync.yml`: `on: workflow_dispatch` only, top-level `permissions: {}`, one job with a single `run` step that echoes a placeholder message; no checkout, secrets, `uses:` actions, sync, or deployment (FR-011, [research](research.md#release-and-placeholder))
- [X] T002 [P] Create the shell-only Spec Kit workflow in `src/factory/workflows/prepare.yml` with id `speckit-factory-prepare`, no inputs, and two `type: shell` steps: `apply` runs `prepare.py apply` through the same `python3 -c "...runpy.run_path(os.path.join(os.environ['SPECKIT_WORKFLOW_DIR'], 'prepare.py'), ...)"` launcher pattern as `src/factory/workflows/graduate.yml`, with `output_format: json`; `validate` runs `prepare.py validate` with `{{ steps.apply.output.stdout }}` bound only through `env:` (never interpolated into the command) ([contract](contracts/prepare.md#command-and-workflow))
- [X] T003 Register `speckit.factory.prepare` in `src/factory/extension.yml` with `file: "commands/prepare.md"` and `resources: ["workflows/prepare.yml", "workflows/prepare.py", "github/workflows/speckit-sync.yml"]`; update the extension description and the `requires.tools` comment so the Copilot requirement is described as Graduate's, not Prepare's (FR-001, [research](research.md#local-workflow-and-command-resources))
- [X] T004 Create the helper skeleton in `src/factory/workflows/prepare.py`: `apply` and `validate` subcommands, UTF-8 stdout, exactly one JSON object on success, nonzero exit with actionable stderr on failure, and project root taken from the current working directory

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared helper building blocks that every story's decisions use.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T005 Add a disposable-project test harness in `tests/test_prepare.py`: temp Git repo with `.specify/`, a fixture bundle directory that mirrors the installed skill (`workflows/prepare.py` copied from source plus a `github/workflows/` set per test), and a helper that runs `prepare.py apply|validate` as a subprocess with closed stdin and returns parsed JSON, exit code, and stderr
- [X] T006 Implement bundle inventory loading in `src/factory/workflows/prepare.py` per data-model.md `Bundled workflow.Source`, `Bundled workflow.Identity`, and `Bundled workflow.Payload`: sources resolved from `<helper dir>/../github/workflows/`, ignoring other `github/` subdirectories; the whole inventory is validated before any mutation
- [X] T007 Implement ownership manifest load and atomic save in `src/factory/workflows/prepare.py` per data-model.md `Ownership manifest.version` and `Ownership manifest.files` at `.specify/factory/prepare/manifest.json`: missing file means empty ownership; any invalid content fails before workflow writes; save via same-directory temp file, flush, and `os.replace`
- [X] T008 Implement safe path guards and the per-project OS-held lock in `src/factory/workflows/prepare.py`: reject symlinked or junctioned ancestors of `.github/workflows/` and `.specify/factory/prepare/`, detect non-regular destination entries without following them, and serialize Prepare writers ([data model](data-model.md#pending-publication))
- [X] T009 Implement the outcome schema validator used by `validate` in `src/factory/workflows/prepare.py` per the [contract](contracts/prepare.md#helper-outcome) and data-model.md `Outcomes and transitions.Action`: single object, sorted unique `/`-separated paths, one of the six actions, non-blank reasons; validation mode never touches workflow files
- [X] T010 [P] Add foundational tests in `tests/test_prepare.py`: malformed or wrong-version manifest fails with no workflow writes; unsafe bundle names and case-insensitive collisions fail; `validate` rejects a list, missing or blank reason, unknown action, duplicate path, and unsorted entries, and accepts a valid report

**Checkpoint**: Inventory, manifest, guards, and report validation are ready.

---

## Phase 3: User Story 1 - Install Factory workflows (Priority: P1) 🎯 MVP

**Goal**: A first run installs every bundled workflow and records its hash; a rerun changes nothing.

**Independent Test**: In a disposable initialized repo with no destinations, run Prepare twice; the first run reports `installed` for `.github/workflows/speckit-sync.yml` with exact bytes and a matching manifest hash, and the second reports `unchanged` with identical bytes and modification times for the workflow and manifest.

### Tests for User Story 1

- [X] T011 [P] [US1] Add install tests in `tests/test_prepare.py`: first run installs all fixture workflows byte-for-byte, records lowercase SHA-256 hashes, and reports `installed`; immediate rerun reports `unchanged` and leaves workflow and manifest bytes and mtimes untouched; two runs from equivalent inputs produce identical JSON (SC-001, SC-004)
- [X] T012 [P] [US1] Add a previously-managed-but-missing test in `tests/test_prepare.py`: a recorded, still-bundled destination that was deleted is reinstalled and reported `installed` (US2 scenario 3 rule, shared install path)
- [X] T013 [P] [US1] Add manifest and command structure tests in `tests/test_extension.py`: Prepare is registered with exactly the three resources from T003, every resource exists under `src/factory/`, `prepare.yml` has only `type: shell` steps with ids `apply` and `validate`, `apply` declares `output_format: json`, and `validate` reads the report only through `env:`
- [X] T014 [P] [US1] Add a placeholder structure test in `tests/test_extension.py`: `src/factory/github/workflows/speckit-sync.yml` triggers only on `workflow_dispatch`, has `permissions: {}`, and has no `uses:` steps (FR-011)

### Implementation for User Story 1

- [X] T015 [US1] Implement the install decision in `src/factory/workflows/prepare.py` per data-model.md `Outcomes and transitions.Action` (`installed` for a missing bundled destination): publish with a no-clobber hard link from a staged file and record the hash only after publication succeeds (FR-003)
- [X] T016 [US1] Implement the `unchanged` decision in `src/factory/workflows/prepare.py`: a regular destination matching both its record and the bundle is not rewritten, and the manifest is saved only when an entry changed (FR-004)
- [X] T017 [US1] Write the launcher in `src/factory/commands/prepare.md` per the [contract](contracts/prepare.md#command-and-workflow): check `specify` and `python3` on PATH, `.specify/` present, working directory equals `git rev-parse --show-toplevel`, and no conflicting `SPECIFY_INIT_DIR`; resolve `workflows/prepare.yml` from this skill's own folder (never `.specify/`) and confirm its sibling resources exist; run `specify workflow run "<absolute path>" --json` once with empty stdin; validate `run_id` as one safe path component; read `.specify/workflows/runs/<run_id>/state.json`; report success only when the CLI and saved status are `completed` and both steps completed, listing `step_results.apply.output.data.files`; never inspect, write, or decide about workflow files, and never retry (FR-002)
- [X] T018 [US1] Add a real-runner test in `tests/test_prepare.py`, skipped when Spec Kit >=1.4.8 is unavailable (reuse `require_speckit` from `tests/graduate_harness.py`): copy the three resources into a temp skill folder, run `specify workflow run <absolute prepare.yml> --json` with closed stdin in an initialized temp repo, and assert a `completed` run whose saved `step_results.apply.output.data.files` reports `installed`

**Checkpoint**: User Story 1 is fully functional and testable on its own.

---

## Phase 4: User Story 2 - Upgrade without overwriting local work (Priority: P2)

**Goal**: An upgrade replaces only untouched managed files and preserves edited and unmanaged files in the same run.

**Independent Test**: Seed a repo with an untouched managed file, an edited managed file, and an existing unmanaged file at a bundled path; run against a replacement fixture bundle that changes all three. Expect `upgraded`, `skipped-modified`, and `skipped-untracked`, with only the untouched file and its hash changed.

### Tests for User Story 2

- [X] T019 [P] [US2] Add a mixed-upgrade test in `tests/test_prepare.py` covering all three outcomes in one run, byte preservation of skipped files, unchanged records for skipped paths, and continued processing after each skip (SC-002)
- [X] T020 [P] [US2] Add untracked edge tests in `tests/test_prepare.py`: an unrecorded destination with bytes identical to the bundle is still `skipped-untracked` and not recorded; a directory or symlink at a destination is preserved and reported as a conflict

### Implementation for User Story 2

- [X] T021 [US2] Implement `upgraded` in `src/factory/workflows/prepare.py` per data-model.md `Outcomes and transitions.Action` and `Pending publication`: stage, hard-link a temporary replacement, recheck the destination hash against the record immediately before `os.replace`, and advance the record only after the replacement succeeds (FR-004)
- [X] T022 [US2] Implement `skipped-modified` and `skipped-untracked` in `src/factory/workflows/prepare.py` per data-model.md `Outcomes and transitions.Action`: preserve the destination and its existing record (or absence of one), give a stable reason, and continue with remaining paths (FR-005)

**Checkpoint**: User Stories 1 and 2 work independently.

---

## Phase 5: User Story 3 - See retired workflows and retry failures (Priority: P3)

**Goal**: Retired workflows are reported and left alone; failed or interrupted runs can be retried safely.

**Independent Test**: Remove a managed workflow from a fixture bundle and inject a failure after another file's publication but before its manifest commit; rerun after removing the fault. Expect `retired` with no deletion, and the interrupted file recognized without rewrite or false adoption.

### Tests for User Story 3

- [X] T023 [P] [US3] Add retirement tests in `tests/test_prepare.py`: a recorded path missing from the bundle is reported `retired`, its record is kept, an existing destination is not deleted, and an absent destination is not recreated (SC-003)
- [X] T024 [P] [US3] Add recovery tests in `tests/test_prepare.py` using an environment-controlled fault hook in the helper: (a) failure before publication leaves no record and a clean retry installs; (b) interruption after publication but before manifest commit is reconciled on retry as owned without rewriting; (c) after interruption, a destination the user replaced with identical bytes is not adopted; (d) a malformed `pending.json` fails closed; (e) a failed run exits nonzero with no success report (SC-004)
- [X] T025 [P] [US3] Add a workflow failure test in `tests/test_prepare.py`, skipped without Spec Kit: a fixture helper that emits a JSON list makes the real `prepare.yml` run end `failed`, not `completed`

### Implementation for User Story 3

- [X] T026 [US3] Implement `retired` in `src/factory/workflows/prepare.py` per data-model.md `Outcomes and transitions.Action` over the sorted union of bundled and recorded paths (FR-006)
- [X] T027 [US3] Implement the pending-publication protocol in `src/factory/workflows/prepare.py` per data-model.md `Pending publication`: persist `.specify/factory/prepare/pending.json` before staging, keep the staging anchor until the manifest commit, reconcile on the next run only when the destination and stage are the same file (`os.path.samefile`) with the intended hash, discard unproven intents, clean scratch files after commit, and add the test-only fault hook used by T024 (FR-007)

**Checkpoint**: All user stories are independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Packaging, documentation, and end-to-end validation.

- [X] T028 [P] Extend `tests/test_release_scripts.py` so the packaged ZIP contains `commands/prepare.md`, `workflows/prepare.yml`, `workflows/prepare.py`, and `github/workflows/speckit-sync.yml`, and contains no `.specify/factory/` state
- [X] T029 [P] Extend the installation test in `tests/test_graduate_workflow.py` (`InstallationTests`) or add an equivalent in `tests/test_prepare.py` so a dev install generates `.github/skills/speckit-factory-prepare/` with `workflows/prepare.yml`, `workflows/prepare.py`, and `github/workflows/speckit-sync.yml`, and does not create `.github/workflows/speckit-sync.yml`
- [X] T030 [P] Document Prepare in `src/factory/README.md`: command usage, source folder `github/` mirroring `.github/` (only `workflows/` processed), outcome actions, manifest and pending files, recovery, concurrency limits, supported skill layouts, and the local-only guarantee
- [X] T031 [P] Update `README.md`: list `/speckit-factory-prepare` in the intro and add `.github/skills/speckit-factory-prepare` to the install and verify checks
- [X] T032 Run `python -m unittest discover -s tests` and fix any failures
- [X] T033 Run the [quickstart](quickstart.md) in a separate consumer project, including the no-Copilot runtime check and a path containing spaces, and record results

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies. T003 depends on T001 and T002 existing.
- **Foundational (Phase 2)**: Depends on Setup. T006–T009 edit the same helper and run sequentially; T010 can be written alongside them.
- **User Stories (Phase 3+)**: Depend on Foundational. US2 and US3 extend the same helper as US1 and are best done in priority order.
- **Polish (Phase 6)**: Depends on the stories being complete.

### User Story Dependencies

- **US1 (P1)**: Starts after Phase 2. No dependency on other stories.
- **US2 (P2)**: Starts after Phase 2. Reuses US1's publish primitives but is testable with its own fixtures.
- **US3 (P3)**: Starts after Phase 2. Wraps the US1/US2 publish paths with the pending protocol.

### Within Each User Story

- Tests first and failing, then helper decisions, then launcher and integration.
- Helper tasks in `src/factory/workflows/prepare.py` are sequential because they share one file.

### Parallel Opportunities

- T001 and T002 (different files).
- T010 alongside T006–T009.
- Story test tasks marked [P] before their implementation.
- T028–T031 in Polish.

---

## Parallel Example: User Story 1

```text
Task: "Add install tests in tests/test_prepare.py"                    (T011)
Task: "Add manifest and command structure tests in tests/test_extension.py" (T013)
Task: "Add a placeholder structure test in tests/test_extension.py"   (T014)
```

T013 and T014 touch the same file; run them in one session or sequentially.

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phases 1 and 2.
2. Complete Phase 3 (US1).
3. **Stop and validate**: first run installs, rerun is a no-op, real-runner test passes.

### Incremental Delivery

1. Setup + Foundational → helper building blocks.
2. US1 → install and no-op rerun (MVP).
3. US2 → safe upgrades with skips.
4. US3 → retirement and interruption recovery.
5. Polish → packaging, docs, consumer validation.

---

## Notes

- Never commit, push, or change GitHub settings from Prepare or its tests.
- Do not add `speckit-sync.yml` to this repository's root `.github/workflows/`.
- Upgrade fixtures must use test-local bundles; do not edit `src/factory/github/workflows/` to simulate releases.

---

## Phase 7: Convergence

- [X] T034 Run quickstart.md step 4 (mixed upgrade with skipped-modified, skipped-untracked and retired paths from a regenerated skill) in a separate consumer project and record the outcomes of every quickstart scenario in specs/008-prepare-workflows/quickstart.md per Constitution VI (partial)

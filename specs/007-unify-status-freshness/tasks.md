---
description: "Implementation tasks for unified Factory status updates and artifact freshness"
---

# Tasks: Unified Status Updates and Artifact Freshness

**Input**: Design documents from `specs/007-unify-status-freshness/`

**Prerequisites**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [status contract](contracts/status.md), [quickstart.md](quickstart.md)

**Tests**: Extend existing checks for the specification's independent scenarios and the
constitution's regression, registration, and consumer-project requirements.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Independent of the other tasks in the same batch and editing different files.
- **[Story]**: Required only in a user story phase. Paths are relative to the repository root.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish a comparison point for the lifecycle and upgrade checks without changing the existing install.

- [X] T001 Confirm the seven existing mandatory hook events, Graduate's finalization caller, and the development test entry point in `src/factory/extension.yml`, `src/factory/commands/graduate.md`, `tests/test_status_hooks.py`, and `docs/README.md`; prepare a disposable prior-install fixture using `specs/007-unify-status-freshness/quickstart.md`.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Establish the shared status field and evidence model before exposing report or lifecycle behavior.

- [X] T002 Extract the shared canonical header-field locator and byte-level spec fingerprint projection in `src/factory/scripts/status.py` per [Designated lifecycle status.value](data-model.md#designated-lifecycle-status); preserve the writer's validation, exact-byte replacement, and matching-value no-op, with focused coverage in `tests/test_status.py`.
- [X] T003 Define the shared helper's typed report, generation-evidence, and lifecycle-call inputs and the per-artifact record reader and atomic writer in `src/factory/scripts/status.py`, using [Artifact baseline.feature-key](data-model.md#artifact-baseline), [Artifact baseline.version](data-model.md#artifact-baseline), [Artifact baseline.artifact](data-model.md#artifact-baseline), [Artifact baseline.inputs](data-model.md#artifact-baseline), and [Artifact baseline.output_sha256](data-model.md#artifact-baseline); keep storage under `.specify/factory/freshness/` and reject invalid records without altering them.

**Checkpoint**: Status writes and freshness comparisons share one byte-level field definition, and record handling can be exercised without native command execution.

## Phase 3: User Story 1 - Keep downstream work valid when only status changes (Priority: P1)

**Goal**: Report independent freshness states from verified generation evidence, without touching downstream files on a Status edit.

**Independent Test**: Generate both artifacts with verified receipts; regenerate only the plan after a substantive spec edit to get fresh plan and stale tasks. In separate trials for each starting state, edit only Status by hand or run standalone Analyze to change Draft to Ready. Check both reported states, SHA-256 hashes, and modification times before and after. An unverifiable artifact reports `unknown` with a reason without changing the other result.

- [X] T004 [US1] Implement private Plan/Tasks input-buffer measurement, pre-save output measurement, and same-attempt verification before publishing a baseline in `src/factory/scripts/status.py`, using [Generation receipt.attempt_id](data-model.md#generation-receipt), [Generation receipt.feature_key](data-model.md#generation-receipt), [Generation receipt.operation](data-model.md#generation-receipt), [Generation receipt.consumed_inputs](data-model.md#generation-receipt), [Generation receipt.expected_output_sha256](data-model.md#generation-receipt), and [Generation receipt.save_confirmation](data-model.md#generation-receipt). In `tests/test_status.py`, prove a matching final save records only its own artifact and that the [negative evidence cases](quickstart.md#challenge-the-generation-evidence) leave any prior baseline intact, including a consumed input restored to its starting bytes, replaced output, and missing or mismatched save confirmation.
- [X] T005 [P] [US1] Implement the read-only per-file evaluator in `src/factory/scripts/status.py` per [Freshness result.State](data-model.md#freshness-result) and [Freshness result.reason](data-model.md#freshness-result), using [Artifact baseline.output_sha256](data-model.md#artifact-baseline) to bind evidence to the output; cover fresh/fresh, fresh/stale, known/unknown or missing, and unchanged downstream bytes and times after manual and hook-driven Status edits in `tests/test_status.py`. Verify that a refused receipt without other evidence leaves the artifact `unknown` with a reason.
- [X] T006 [P] [US1] Add the single `src/factory/commands/status.md` skill with read-only reporting, evidence-attempt setup in `before_plan` and `before_tasks`, and Draft/evidence handling in `after_plan` and `after_tasks`. Follow the [private authoring contract](contracts/status.md#private-plantasks-authoring-evidence) from binding after native setup through the measured reads, ordinary save, and receipt handoff. Bind the successful write result to [Generation receipt.save_confirmation.attempt_id](data-model.md#generation-receipt), [Generation receipt.save_confirmation.output_path](data-model.md#generation-receipt), and [Generation receipt.save_confirmation.output_sha256](data-model.md#generation-receipt); skip unverifiable evidence without blocking native completion or a valid status transition.
- [X] T007 [US1] Register `speckit.factory.status` exactly once in `src/factory/extension.yml`, with both observational pre-hooks and both existing mandatory Plan/Tasks after-hooks targeting it, and verify those bindings and unaffected hooks in `tests/test_status_hooks.py`.

**Checkpoint**: The MVP demonstrates Status-only freshness preservation, using the existing Analyze hook to exercise the transition until US3 migrates it. The remaining old entry points are removed before release.

## Phase 4: User Story 2 - Preserve stale warnings when requirements change (Priority: P1)

**Goal**: A substantive input change is still visible as staleness when it is saved together with a Status change.

**Independent Test**: Start from equivalent verified artifact pairs. Apply the same requirements change with and without a Status change in the same save and compare the reported stale artifact sets. An edited body reference to Status is not exempt.

- [X] T008 [US2] Surface the changed input IDs from the existing per-artifact comparison through `src/factory/scripts/status.py` and `src/factory/commands/status.md`, applying [Artifact baseline.inputs](data-model.md#artifact-baseline) and [Freshness result.State](data-model.md#freshness-result) from capture through reporting; do not rebaseline during reporting or mask edits outside the designated value.
- [X] T009 [US2] Verify parity for a substantive-only edit and the same edit combined with Status, including a changed body reference and a task-only tracked input, in `tests/test_status.py` using the fixtures described in `specs/007-unify-status-freshness/quickstart.md`.

**Checkpoint**: Verified stale outputs remain identifiable after mixed edits, with each affected artifact assessed separately.

## Phase 5: User Story 3 - Get the same lifecycle outcomes from one status command (Priority: P2)

**Goal**: Every status-updating event and Graduate's finalization use the same command without changing any transition or guard.

**Independent Test**: Inspect all seven registered after-hooks and exercise the successful, no-change, and unverified cases in the lifecycle table. Include standalone high-only analysis versus Graduate, complete versus incomplete implementation, convergence with and without appended tasks, and Graduate finalization. Compare spec bytes outside the designated value.

- [X] T010 [US3] Complete the deterministic lifecycle dispatch in `src/factory/scripts/status.py` from FR-002 and FR-006 in `specs/007-unify-status-freshness/spec.md` and [Designated lifecycle status.value](data-model.md#designated-lifecycle-status); reuse the same authoring rule for all four authoring events and cover verified and rejected transitions in `tests/test_status.py`.
- [X] T011 [US3] Complete the event routing in `src/factory/commands/status.md` and retarget `src/factory/commands/graduate.md` to the same skill for finalization; preserve explicit intermediate/final context, receipt isolation on continuations, and single-JSON captured command output in `tests/test_graduate_workflow.py`.
- [X] T012 [US3] Retarget the remaining five existing after-hooks in `src/factory/extension.yml` and remove `src/factory/commands/status-draft.md`, `src/factory/commands/status-analyze.md`, `src/factory/commands/status-implement.md`, and `src/factory/commands/status-converge.md`; verify all seven mandatory hooks point to one command and unrelated hooks and package registration are unchanged in `tests/test_status_hooks.py` and `tests/test_extension.py`.
- [X] T013 [P] [US3] Document the bare status report, evidence limits, the unchanged trigger rules, and the migration from all four retired commands in `src/factory/README.md`.
- [X] T014 [P] [US3] Update `README.md` and `docs/README.md` to verify the single installed status skill, migrated hooks, and safe Factory refresh; retain the existing ownership and backup checks for upgrades.

**Checkpoint**: There are no per-hook status commands or compatibility aliases in the released interface.

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validate the complete change and safe install migration without modifying native Spec Kit or user-owned generated files.

- [X] T015 [P] Add only the local Factory freshness-record path to `.gitignore`; leave consumer ignore rules and extension-owned source tracking untouched.
- [X] T016 [P] Run the targeted and full discovery commands in `specs/007-unify-status-freshness/quickstart.md`, including the manifest, packaging, and Graduate checks in `tests/test_extension.py` and `tests/test_graduate_workflow.py`; report missing prerequisites or skipped checks explicitly.
- [X] T017 Execute the development install and separate consumer fresh-install and upgrade scenarios in `specs/007-unify-status-freshness/quickstart.md` on actual native commands. Confirm both baseline publications used measured inputs and a matching final save. In a separate fresh-plan/stale-tasks fixture, confirm `after_analyze` uses `status` to change Draft to Ready, then compare both reports, SHA-256 hashes, and modification times before and after. Record hook outcomes and unverifiable-evidence behavior; a fixture dispatcher or omitted hook does not pass.

## Dependencies & Execution Order

| Phase | Dependencies |
|---|---|
| Setup | T001 can start immediately. |
| Foundation | T001 → T002 → T003. |
| US1 | T003 → T004 → (T005 and T006) → T007. |
| US2 | T005 and T007 → T008 → T009. |
| US3 | After T007, T010 → T011 → T012 → (T013 and T014). T010 and T011 edit files also used by US2, so the default order finishes T009 before starting T010. US3 does not require US2's changed-input messages for its lifecycle tests. |
| Polish | After US2 and US3, T015 and T016 can run together; both precede T017. |

### Parallel Opportunities

- **US1**: After T004, build the read-only evaluator and regressions (T005) while wiring the single skill template (T006) against the shared helper contract. Integrate the manifest only after both are complete.
- **US2**: T008 and T009 are sequential. Once comparison is wired, the substantive-only and combined-edit cases in T009 can run in separate disposable fixtures in parallel.
- **US3**: Once the command and registration migration lands (T012), update extension usage (T013) and repository install/upgrade documentation (T014) in parallel.
- **Polish**: The local ignore-rule edit (T015) and automated validation (T016) do not depend on one another.

## Implementation Strategy

1. **MVP**: Complete setup, foundation, and US1 to demonstrate verified read-only freshness and
   the unchanged-file guarantee. Do not release this intermediate slice with the remaining legacy hooks.
2. **Increment**: Complete US2 to prove the same stale set for content-only and combined edits.
3. **Complete**: Finish US3 so every lifecycle path uses `speckit.factory.status`; validate all
   transitions and migration before considering the feature releasable.

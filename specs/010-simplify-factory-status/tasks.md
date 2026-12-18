---
description: "Implementation tasks for Simplify Factory Status"
---

# Tasks: Simplify Factory Status

**Input**: Design documents in `specs/010-simplify-factory-status/`

**Prerequisites**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/status.md](contracts/status.md), and
[quickstart.md](quickstart.md). Feature 009 supplies the existing readiness and evidence logic.

**Organization**: Tasks are grouped by user story. Validation uses existing suites
and the consumer scenarios in the quickstart.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Independent of other incomplete tasks in its phase once its listed prerequisites pass.
- **[Story]**: Identifies the user story; shared setup, foundation and final checks have no story label.

## Path Conventions

Paths are relative to the repository root. Runtime changes stay in `src/factory/`, and
validation code stays in `tests/`. Do not modify Spec Kit core files or historical 009 artifacts.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Confirm the Spec Kit v1.4.8 and Factory baseline for the Windows/Linux consumer runs in `specs/010-simplify-factory-status/quickstart.md`; identify the existing Status suite entry points in `tests/test_status.py`, `tests/test_status_hooks.py`, `tests/test_status_consumer.py` and `tests/test_status_upgrade.py`. Do not add a package or toolchain.

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T002 Refactor `src/factory/scripts/status.py` so targeted validation can reuse 009 discovery, freshness, task inventory, reason classification, and dependency evaluation without invoking the whole-project writer. Keep observations private and reusable within a run; model [Spec observation](data-model.md) fields `Spec observation.indexed identity`, `Spec observation.current Status`, `Spec observation.expected spec bytes`, `Spec observation.dependency declarations`, and `Spec observation.freshness/task observations`. Preserve the existing hook evaluator and evidence format.
- [X] T003 Retain the guarded Status replacement in `src/factory/scripts/status.py` and scope its verification to the target snapshot and decision-relevant observations from T002. Protect concurrent edits; only a verified replacement counts as `corrected`. Implement `Target result.outcome` and `Target result.human-readable reasons or remedy` per [data-model.md](data-model.md#decision-states), without introducing a public result schema.

**Checkpoint**: The same readiness primitives support scoped decisions and guarded writes;
the public command can be wired without duplicating readiness policy.

## Phase 3: User Story 1 - Check the selected feature (Priority: P1)

**Goal**: A bare invocation validates the selected feature and corrects a confirmed invalid Ready status.

**Independent Test**: With a selected Ready spec and stale tasks, bare Status corrects only
its Status field. With a fresh or settled spec, it writes nothing; without a resolvable
selection it gives a diagnostic and changes nothing.

- [X] T004 [US1] Wire bare invocation in `src/factory/commands/status.md` to the native paths-only prerequisite resolver and the private helper payload. Implement `Target request.native feature selection` and the no-selection rule for `Target result.target ID` in [data-model.md](data-model.md); do not change the selection, pass unresolved paths as valid targets, or guess from a branch.
- [X] T005 [US1] Route the selected target in `src/factory/scripts/status.py` through the scoped index and guarded writer. Return the three outcomes per [contracts/status.md](contracts/status.md) for verified, corrected, and unresolved states; report out-of-scope targets without expanding discovery. Implement `Target result.target ID` and its result/no-result boundary from [data-model.md](data-model.md).
- [X] T006 [US1] Adapt the selected-feature expectations in `tests/test_status_hooks.py` and `tests/test_status_consumer.py` to the targeted operation, then verify the bare scenarios in `specs/010-simplify-factory-status/quickstart.md`, including the no-selection diagnostic and no writes on a settled repeat.

## Phase 4: User Story 2 - Check specific specs together (Priority: P1)

**Goal**: One invocation checks exactly the named targets, continuing when one target cannot be evaluated.

**Independent Test**: Name a fresh spec, a stale spec, a spec with unknown freshness, an
unknown ID, and a duplicate ID. Expect four ordered results and only the stale spec corrected.
Check both named and unnamed prerequisites without widening the write scope.

- [X] T007 [US2] Handle explicit invocation in `src/factory/commands/status.md` using the private payload without native feature selection or shell interpolation. In `src/factory/scripts/status.py`, apply the configured scope and implement `Target request.explicit ordered IDs` and `Target result.target ID` (including unresolved IDs) per [data-model.md](data-model.md). Deduplicate exact requests and emit results in request order; isolate malformed, missing, ambiguous or unreadable targets.
- [X] T008 [US2] Implement `Dependency observation.relationship`, `Dependency observation.state`, and `Dependency observation.evidence and transitive paths` from [data-model.md](data-model.md) in `src/factory/scripts/status.py`. Reuse 009's dependency traversal, distinguish named corrections from confirmed unnamed blockers, and propagate confirmed named corrections independently of argument order. Guard the inputs that confirm an unnamed failure; never report or write unnamed targets separately and never treat a named failed write as a confirmed correction.
- [X] T009 [US2] Adapt the 009 readiness and consumer cases in `tests/test_status.py` and `tests/test_status_consumer.py` to the private targeted validation adapter. Verify ordered partial results and duplicates, configured roots, unchanged Draft/Completed targets, transitive blockers, failed prerequisite writes, concurrent changes and correction scope against `specs/010-simplify-factory-status/quickstart.md`.

## Phase 5: User Story 3 - Keep hook operations separate (Priority: P2)

**Goal**: The supported user operation is only targeted validation; registered hooks and internal callbacks still work.

**Independent Test**: Old or internal operation names never dispatch from user arguments;
normal installed hooks still record evidence and apply lifecycle transitions.

- [X] T010 [US3] Retire `report` and project-wide `revalidate` CLI routes and their public schema/exit contract in `src/factory/scripts/status.py`; retain the evaluator, private targeted adapter, evidence operations, lifecycle callbacks and upgrade migration.
- [X] T011 [US3] Finish actual-context dispatch guidance in `src/factory/commands/status.md`. Reject removed and internal names as user modes and preserve attempt, receipt, and Graduate lifecycle handling. Preserve the helper rendering anchor used by `src/factory/scripts/upgrade.py` or update the verifier and `tests/test_status_upgrade.py` together if the anchor changes, without weakening installed command verification.
- [X] T012 [P] [US3] Update the Status description in `src/factory/extension.yml` without changing command registration or hook mappings; verify those invariants in `tests/test_extension.py` against the [tagged integration evidence](research.md#extension-command-and-hook-integration).
- [X] T013 [P] [US3] Update the live references in `README.md`, `docs/README.md` and `src/factory/README.md` with the invocation, outcomes, and migration from the retired modes, runner and result schema. Follow [contracts/status.md](contracts/status.md#compatibility); remove no supported upgrade or hook guidance.
- [X] T014 [US3] Adapt the dispatch and installed-upgrade expectations in `tests/test_status_hooks.py`, `tests/test_status_consumer.py` and `tests/test_status_upgrade.py`. Verify rejection of old helper routes and public mode names, retained hook evidence and lifecycle behavior, and preservation of upgrade verification.

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T015 Run the focused Status/extension suites and the full repository suite described in `specs/010-simplify-factory-status/quickstart.md`. Resolve regressions attributable to the change before recording the results there.
- [X] T016 Run the installed-consumer validation in `specs/010-simplify-factory-status/quickstart.md` on Windows and Linux; record versions, results and explicit capability-specific skips. Report any required behavior that remains unverified as a validation gap.

## Dependencies & Execution Order

### Phase Dependencies

`Setup (T001) → Foundation (T002 → T003) → US1 (T004–T006) → US2 (T007–T009) → US3 (T010–T014) → Final validation (T015–T016).`

### User Story Dependencies

- **US1** depends on the shared decision/writer foundation. T004 and T005 agree on the private input before T006 validates their integration.
- **US2** builds on US1's adapter; T007 establishes the explicit target set before T008 applies dependency policy. T009 validates both. Its acceptance test passes explicit IDs without relying on selection.
- **US3** retires the old modes after the targeted ones work. T010 and T011 precede T014; T012 and T013 can proceed once the command contract is established, without editing the helper or command. T014 verifies the integrated installation.

### Parallel Opportunities

| Story | Parallel example |
|---|---|
| US1 | Once the private payload is agreed, T004 command guidance and T005 helper behavior touch disjoint files; integrate before T006. |
| US2 | After T007, prepare the independent batch fixtures and expected outcomes for T009 while implementing dependency decisions in T008; run the adapted suites after both are complete. |
| US3 | Run the manifest/registration update T012 and the live documentation update T013 together; neither changes dispatch code. |

## Implementation Strategy

**MVP**: Complete setup, foundation and US1, then demonstrate safe bare invocation on a
selected feature. Add US2 for targeted batches, then complete US3 and final validation
before releasing the breaking interface change.

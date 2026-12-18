---
description: "Implementation tasks for unified Spec Kit Factory status evaluation"
---

# Tasks: Unified Spec Status Evaluation

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [Status contract](contracts/status.md), and
[quickstart.md](quickstart.md).

**Tests**: The spec requires a rule matrix and independently verifiable command behavior.
Use the existing test suites and disposable consumer projects; never run Factory in this checkout.

**Format**: `[ID] [P?] [Story?] Description`. Paths are repository-relative. `[P]` tasks may
run alongside the named partner once both tasks' prerequisites are complete.

## Phase 1: Setup

- [X] T001 Extend the existing fixtures in `tests/test_status.py` to build disposable specs with controllable task inventories, generation receipts, Analyze records, and prerequisite declarations; cover 009 baselines and 010-style targeting without adding tooling.

## Phase 2: Foundational

- [X] T002 Share the existing fenced-code, HTML-comment, and quotation exclusions between task inventory and R9 in `src/factory/scripts/status.py`; implement the [data-model.md](data-model.md) fields `Task inventory.verifiable`, `Task inventory.checked`, and `Task inventory.unchecked`.
- [X] T003 Update `src/factory/scripts/status.py` to retain portable and legacy baseline reads, classify missing, stale, mismatched and unreadable evidence, and use the shared Status-excluding `spec.md` fingerprint for both recording and checking R2/R4. Implement the [data-model.md](data-model.md) fields `Generation baseline.version`, `Generation baseline.feature identity`, `Generation baseline.operation`, `Generation baseline.saved output fingerprint`, and `Generation baseline.consumed input fingerprints`.

## Phase 3: User Story 1 - One status verdict for every caller (P1)

**Goal**: Native command completion and public Status use the same repository-state verdict.

**Independent test**: Compare hook and public outcomes and reasons on the same repository state.
A reported standalone failure on a stale Ready spec still leads to Draft without changing evidence
or hiding the original failure. Converge evaluates its saved tasks without recording evidence.

- [X] T004 [P] [US1] Add parity and completion regressions in `tests/test_status_hooks.py` for fixed repository state, stale Tasks despite clean Analyze, reported standalone failure on a stale Ready fixture that still evaluates to Draft while preserving prior evidence and the original failure, and Converge evaluation without evidence.
- [X] T005 [P] [US1] Add rule matrix cases in `tests/test_status.py` for P1, P2, FR-004a, R1-R5, and R9. For Ready fixtures missing evidence, assert all checked becomes Completed, mixed stays Ready, and all unchecked becomes Draft under R1-R9. Include excluded Markdown and definite readiness failures outranking inconclusive readiness rules.
- [X] T006 [US1] Implement the common evaluation path in `src/factory/scripts/status.py` using P1, P2, FR-004a, then R1-R9; apply FR-015 only in the readiness pass and distinguish P1 from FR-007. Implement R1-R5 and R9 here, preserving rule boundaries for Analyze and dependencies, and use [data-model.md](data-model.md) fields `Spec.Portable feature identity` and `Spec.Status`.
- [X] T007 [US1] Route public Status and native completion through the same evaluator in `src/factory/commands/status.md` and `src/factory/scripts/status.py`. Keep 010 targeting and expose a shared failure completion path for T016. A reported standalone failure must evaluate existing state without publishing or replacing evidence, and preserve the original failure. Validate reported-failure delivery on Spec Kit v1.4.8 without assuming an unmanaged exit reaches an after-hook; retain any legacy entry point until its callers have migrated.
- [X] T008 [P] [US1] Route Graduate finalization through the common evaluator in `src/factory/commands/graduate.md` and align its caller in `src/factory/workflows/graduate.yml` without changing the phase result.
- [X] T009 [P] [US1] Update existing status hook descriptions in `src/factory/extension.yml` to describe evaluation, not event-specific transitions; keep Converge evaluation-only.

## Phase 4: User Story 2 - Correct Status in either direction (P1)

**Goal**: Correct Draft, Ready and Completed when the rules warrant it; otherwise leave Status alone.

**Independent test**: Evaluate a fully qualifying Draft, a stale Ready, a spec with all tasks
checked, a Completed spec with appended unchecked tasks, and an inconclusive spec. An immediate
rerun of a Draft-to-Ready promotion performs zero writes. A later inconclusive write in the
same run does not undo or hide an earlier confirmed correction.

- [X] T010 [US2] Add transition, deduplication, and guarded-write regressions in `tests/test_status.py`. Assert that a Draft-to-Ready promotion followed immediately by a rerun leaves Ready and performs zero writes. For two independent targets, confirm the first correction, then make the second encounter a concurrent input change or an unconfirmed write; assert the earlier correction remains and is reported, the later target is inconclusive, and input change prevents the later write. Cover SC-004 for Ready and Completed.
- [X] T011 [US2] Connect the evaluator to per-spec guarded writes and per-target reporting in `src/factory/scripts/status.py` and `src/factory/commands/status.md`; retain prior confirmed corrections after a later inconclusive result, and keep guarded-write failures separate from FR-007. Keep exact 010 targeting and implement the [data-model.md](data-model.md) fields `Evaluation result.identity`, `Evaluation result.previous Status`, `Evaluation result.resulting Status`, `Evaluation result.role`, `Evaluation result.outcome`, and `Evaluation result.reasons`.

## Phase 5: User Story 3 - Analyze results count as readiness evidence (P1)

**Goal**: Standalone and Graduate Analyze publish the same verifiable evidence without altering
Graduate capture.

**Independent test**: Evaluate after clean, non-clean, stale, missing and unreadable Analyze
evidence. Compare Graduate's captured Analyze object and evidence on success, and confirm a
failed child that never reaches the hook still triggers evaluation without publication.

- [X] T012 [P] [US3] Add Analyze attempt, verified-count, freshness and R6 regression cases in `tests/test_status.py`, including failed or incomplete runs preserving the prior record.
- [X] T013 [P] [US3] Add regressions in `tests/test_graduate_phase.py` and `tests/test_graduate_workflow.py` for successful evidence publication with a single unchanged captured Analyze object and for a child failing before its after-hook. Verify the launcher triggers evaluation, leaves existing evidence untouched, and preserves the original failure without a success-shaped response.
- [X] T014 [US3] Extend the existing attempt/read receipt protocol in `src/factory/scripts/status.py` to publish Analyze evidence and evaluate R6 with the shared Status-excluding `spec.md` fingerprint. Implement the [data-model.md](data-model.md) fields `Analyze record.version`, `Analyze record.feature identity`, `Analyze record.operation`, `Analyze record.consumed fingerprints`, `Analyze record.critical`, and `Analyze record.high`; reject failed or incomplete receipts without replacing existing evidence.
- [X] T015 [P] [US3] Register the Analyze attempt and completion steps in `src/factory/extension.yml` and `src/factory/commands/status.md`; feed verified finding counts to publication and use the same evidence path in standalone and Graduate Analyze.
- [X] T016 [P] [US3] Update `src/factory/workflows/phase.py` to call T007's failure completion path when the launcher observes a child failure before its after-hook. Preserve the native failure and existing evidence. On success leave the captured Analyze object unchanged and keep hook diagnostics out of captured stdout.

## Phase 6: User Story 4 - Declare dependencies as readable links (P2)

**Goal**: Resolve scoped prerequisite links and correct transitive dependents in the same run.

**Independent test**: Check Ready, Draft, missing, malformed, cyclic and unverifiable prerequisites.
Use the same malformed declaration in one fixture reaching R7 and another settled by P2 or
FR-004a. Only the R7 fixture gets a malformed-dependency diagnostic. Change a prerequisite and
confirm the cascade behaves the same with target order reversed.

- [X] T017 [US4] Add parser and cascade regressions in `tests/test_status.py`. Compare malformed declarations, including the former JSON array, in fixtures reaching R7 versus bypassing it under P2 and FR-004a. Cover unreadable dependencies, cycles, read-only unnamed prerequisites, transitive corrections in both directions, and reversed target order.
- [X] T018 [US4] Parse the bounded header link list and enforce R7/R8 in `src/factory/scripts/status.py`, using the [data-model.md](data-model.md) fields `Dependency edge.dependent identity` and `Dependency edge.prerequisite identity`. Surface malformed-declaration diagnostics only when the spec reaches R7, even if discovery parsed the header earlier.
- [X] T019 [P] [US4] After T018 makes link parsing available, convert the legacy declaration in `specs/010-simplify-factory-status/spec.md` to the link-list form (FR-014) without changing the author-set Status.
- [X] T020 [P] [US4] After T018, add reverse dependency indexing and guarded cascade writes in `src/factory/scripts/status.py` and dependent reporting in `src/factory/commands/status.md`; apply [data-model.md](data-model.md) `Evaluation result.role`. Re-evaluate only after confirmed changes, invalidate affected verdicts, and never write unnamed prerequisites solely because they were read. Retire superseded evaluator entry points once all callers are migrated.

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T021 [P] Update upgrade reconciliation and manifest coverage for the new hook surface in `src/factory/scripts/upgrade.py`, `tests/test_status_upgrade.py`, and `tests/test_extension.py` without weakening installed-skill identity or body checks.
- [X] T022 [P] Document bidirectional corrections, missing evidence only for specs reaching the readiness pass, observable failure scope, and dependency migration in `README.md` and `src/factory/README.md`.
- [X] T023 [P] Extend `tests/test_status_consumer.py` with installed-extension regressions for caller parity, reported standalone and managed child failures, Converge, Analyze capture, promotion followed by a zero-write rerun, and dependency diagnosis and correction; use disposable projects.
- [X] T024 Run `python -m unittest discover -s tests` and the isolated consumer scenarios on Windows and Linux; record platform results and any capability skips in `specs/011-unified-status-evaluation/quickstart.md`.

## Dependencies & Execution Order

| Work | Prerequisites |
|---|---|
| Foundation | T001, then T002 and T003 sequentially (shared helper file) |
| US1 | Foundation; T004 and T005 together, then T006 followed by T007; T008 and T009 together after T007 |
| US2 | US1; T010 before T011 |
| US3 | US2; T012 and T013 together, then T014; T015 and T016 together once evidence handling and the shared completion entry point (T007) are in place |
| US4 | After US3, run T017 then T018. After T018, run T019 and T020 together. |
| Polish | All stories; T021, T022 and T023 together, then T024 |

US2 extends the evaluator and public entry point built for US1. US3 plugs verified Analyze
evidence into that evaluator; US4 adds the remaining dependency rules and cascade. Keep
unmigrated callers compatible while working through the story checkpoints. Do not release
the replacement evaluator with R6-R8 disconnected.

## Parallel Examples

| Story | Concurrent work |
|---|---|
| US1 | Write hook parity cases (T004) and the evaluator matrix (T005) in distinct suites. |
| US2 | No parallel implementation pair: T010 establishes the regression cases before T011 wires the guard and reporting. |
| US3 | Cover stored Analyze records (T012) and the Graduate transport (T013) independently. |
| US4 | After the link parser is ready (T018), migrate the declaration (T019) and implement cascade reporting (T020) in separate files. |

## Implementation Strategy

**MVP**: Complete Setup, Foundation and US1 to demonstrate a shared verdict with repository
fixtures. This is a validation checkpoint, not a release. Add US2 corrections, US3 Analyze
evidence, and US4 dependency handling in order, then complete upgrade, migration, and
consumer validation before release.

## Phase 8: Convergence

- [X] T025 CRITICAL: Update the installation verification in `src/factory/README.md` to match all ten registered Status hooks, including `before_analyze`, per Constitution VIII and T021–T022 (contradicts).
- [X] T026 CRITICAL: Enforce P1 before applying P2 or FR-004a in `src/factory/scripts/status.py`. Recognize only actual header Status metadata, not markers in HTML comments, and reject unreadable spec text. Add `tests/test_status.py` cases proving a commented-only or undecodable spec is inconclusive and byte-for-byte unchanged even with every task checked, per FR-003 and SC-002 (contradicts).
- [X] T027 Close the acceptance portion of T007 in a disposable Spec Kit v1.4.8 Copilot consumer. Exercise a live standalone failure that the native invocation reports to Factory, demonstrate that the stale spec is evaluated and that prior evidence and the original failure are preserved, and record the actual handoff and result in `quickstart.md`. If the handoff does not occur, fix the supported handoff without treating the after-hook as a process-exit handler, per FR-002 and US1/AC4 (partial).
- [X] T028 Make the shared Markdown exclusions in `src/factory/scripts/status.py` recognize block quotations nested in lists. Add `tests/test_status.py` cases proving a marker inside such a quotation does not demote a Ready spec and a real marker immediately outside it still does; cover the same exclusion in task inventory per FR-005 R5/R9 and SC-002 (contradicts).
- [X] T029 Resolve percent-encoded relative Markdown dependency destinations in `src/factory/scripts/status.py`, retaining the existing project and discovery-scope checks on the decoded path. Add `tests/test_status.py` cases for a valid link to a spec folder containing spaces and for an encoded target outside scope, per FR-008–FR-009 and US4/AC1 (partial).
- [X] T030 Extend the disposable consumer and hook parity tests in `tests/test_status_consumer.py` and `tests/test_status_hooks.py` to cover every supported completion context, including Graduate finalization, against equivalent repository snapshots. Compare outcomes and reasons against public Status after any required evidence publication, per SC-001 and US1/AC1 (partial).
- [X] T031 Reuse the discovery index across corrections in `src/factory/scripts/status.py` while retaining per-spec checks for relevant identity collisions, scope changes, input drift, and confirmed writes. Add a multi-target scan-count regression and preserve the existing race and zero-write rerun cases in `tests/test_status.py`, per the plan's performance goals, FR-012, and SC-005 (partial).

## Phase 9: Convergence

- [X] T032 Preserve and surface a per-spec inconclusive diagnostic when an unnamed dependent's attempted cascade correction is blocked by input drift or cannot be confirmed, without claiming a correction, listing read-only prerequisites, or hiding the earlier confirmed write. Add a disposable regression in `tests/test_status.py` that names only the prerequisite and exercises both failure paths; update `src/factory/scripts/status.py` and `src/factory/commands/status.md` per FR-009, FR-012, FR-013, and Constitution IV (partial).
- [X] T033 Evaluate dependency declarations against visible header Markdown in `src/factory/scripts/status.py`, ignoring HTML-commented fields, items, and headings. In `tests/test_status.py`, verify that a comment-only example has no effect, a commented heading cannot hide a real missing prerequisite, and a visible malformed declaration is still diagnosed only when R7 runs, per FR-008, FR-009, and SC-006 (contradicts).
- [X] T034 Include lazy paragraph continuation lines in the shared quotation exclusions in `src/factory/scripts/status.py`. Add a `tests/test_status.py` regression where an unprefixed clarification marker still belongs to a nested list quotation and a marker after that quotation ends still counts; preserve real task inventory outside quotations, per FR-005 R5/R9, SC-002, and T028 (partial).

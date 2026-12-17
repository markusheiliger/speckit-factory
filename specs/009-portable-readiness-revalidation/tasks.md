---
description: "Implementation tasks for portable freshness and readiness revalidation"
---

# Tasks: Portable Freshness and Readiness Revalidation

**Input**: Design documents from `specs/009-portable-readiness-revalidation/`

**Prerequisites**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), and [quickstart.md](quickstart.md).

**Tests**: The specification requires regression, upgrade, and independent-consumer validation
on Windows and Linux. Add the listed focused tests before implementing each increment.

**Organization**: Shared preparation and foundations precede implementation by user story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run with the other marked tasks in the same group; those tasks touch different files and do not depend on each other.
- **[Story]**: `US1` portable freshness, `US2` project-wide readiness, or `US3` results and recovery.

## Path Conventions

- Paths in task descriptions are relative to the Factory repository root.
- Runtime files live under `src/factory/`; paths under `.specify/factory/` describe consumer project state.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish a reproducible baseline for the existing behavior and the consumer matrix.

- [X] T001 Run the existing Status and extension tests covering v1 freshness, confirmed authoring, lifecycle transitions, and packaging under `tests/`; record the exact v1 source revision and confirm the disposable Windows/Linux consumer prerequisites in `specs/009-portable-readiness-revalidation/quickstart.md`.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Share a portable identity and a deterministic discovery boundary across migration and lifecycle evaluation.

- [X] T002 Add discovery and identity regressions in `tests/test_status.py` for absent default roots, custom and overlapping roots, unreadable/malformed/invalid configuration, all configured locations failing inspection, nested initialized projects, link escapes, Unicode normalization, and case collisions. Verify that a bounded discovery gap can hide either a target or a conflicting identity, without invalidating unrelated results. Cover selection independence and preserve existing Status parsing.
- [X] T003 Add the shared project scope and spec index in `src/factory/scripts/status.py`: reject invalid project/configuration before writes, distinguish absent default scope from uninspected configured roots or subtrees, and retain gaps for dependency resolution. Implement [data-model.md](data-model.md#spec-index) fields `Project scope.root`, `Project scope.additional_roots`, `Discovery issue.location`, `Spec identity.project-relative feature directory`, `Spec snapshot.identity`, `Spec snapshot.file path`, `Spec snapshot.exact bytes`, and `Spec snapshot.canonical Status outcome`.

**Checkpoint**: The index identifies the same in-scope features without selecting one or mutating any files.

## Phase 3: User Story 1 - Trust freshness in any checkout (Priority: P1) MVP

**Goal**: Preserve independent artifact freshness across checkouts and automatically migrate only verifiable v1 evidence during Factory upgrade (FR-001–FR-004).

**Independent Test**: Publish evidence through the generation helpers, compare fresh, stale, missing, and unknown in relocated LF and CRLF checkouts, and upgrade a separate v1 project without creating evidence for unverifiable artifacts.

### Tests for User Story 1

- [X] T004 [P] [US1] Add freshness regressions in `tests/test_status.py` for v2 identity binding, tracked files and contract membership, LF/CRLF and status-only edits, substantive edits, independent artifact outcomes, exact final-save proof, and a bare report that never writes or migrates.
- [X] T005 [P] [US1] Add installed-package and [upgrade contract](contracts/upgrade.md) tests in `tests/test_status_consumer.py`. Exercise fresh Git checkouts and automatic upgrade from real v1 records with exact or equivalent line endings, absent/malformed/mismatched or foreign-checkout records, invalid v2 destinations, conversion write failure, and repeat/recovery. Verify Copilot skills and generic command/skills layouts with a custom command directory. Assert no conversion or blind reinstall on native failure, cancellation, misleading zero exit, ambiguous/unsupported integration, missing/stale Status output, missing/misdirected hook, or missing core handoff.

### Implementation for User Story 1

- [X] T006 [US1] Implement portable fingerprints and validated v2 baseline storage in `src/factory/scripts/status.py`; implement [data-model.md](data-model.md#freshness-baseline) fields `Freshness baseline.version`, `Freshness baseline.feature`, `Freshness baseline.artifact`, `Freshness baseline.inputs`, and `Freshness baseline.output_sha256`, including the record path and prior input and output semantics.
- [X] T007 [US1] Use v2 fingerprints throughout input measurement, verified publication and the existing per-artifact evaluator in `src/factory/scripts/status.py`; preserve original authoring buffers, the exact raw receipt/save check, bare report shape, status-only invariance, and distinct missing, unknown, stale, and fresh outcomes.
- [X] T008 [US1] Implement the upgrade-only converter in `src/factory/scripts/status.py` using the shared index and exact v1 per-checkout binding; implement `Legacy migration.old normalized absolute path key` and the proof, membership, and guarded publication rules from [data-model.md](data-model.md#legacy-migration), validating `Artifact baseline.version`, `Artifact baseline.artifact`, `Artifact baseline.inputs`, and `Artifact baseline.output_sha256` from [v1 data-model.md](../007-unify-status-freshness/data-model.md#artifact-baseline).
- [X] T009 [US1] Add `src/factory/scripts/upgrade.py` per the [upgrade contract](contracts/upgrade.md): delegate release/dev installation to the native CLI with explicit version and priority. Before conversion or resumption, verify the target and helper, read the selected integration, compare the effective Copilot or generic Status invocation with the trusted target rendering, and verify all nine project Status routes and corresponding active core-command handoffs. Stop without converting if readback is unsupported or unverified. Run conversion automatically after verification, distinguish operational failure from unverifiable evidence, and resume exact-target conversion without reinstalling.
- [X] T010 [US1] Add coverage in `tests/test_extension.py` for packaging the upgrade entry point and installed Status helper, and verify any distribution declaration in `src/factory/extension.yml` preserves existing command and hook registrations.
- [X] T011 [US1] Document the target-package bootstrap, preflight, supported registration readback and its limits, v2 evidence paths and what to commit, legacy limits, and recovery without blind force-add in `README.md` and `src/factory/README.md`. Run the US1 portable freshness and automatic upgrade scenarios in `specs/009-portable-readiness-revalidation/quickstart.md`.

**Checkpoint**: The supported upgrade migrates verified v1 data without an extra command, and new evidence travels with the repository. No readiness changes are needed to demonstrate US1.

## Phase 4: User Story 2 - Revalidate all Ready specs in one run (Priority: P1)

**Goal**: Add explicit Status revalidation and apply one dependency gate to it and every Ready-setting lifecycle path (FR-005–FR-007, FR-010).

**Independent Test**: Run revalidation without an active feature on a mixed-status project. Confirm a reversed-order chain of at least three Ready specs demotes in one run, custom scopes are honored, valid/Completed/Draft controls are preserved, and all three Ready-setting callers reject the same dependency blockers.

### Tests for User Story 2

- [X] T012 [P] [US2] Add dependency and revalidation cases in `tests/test_status.py` for every Ready-setting event and for the explicit command: absent, ambiguous, cyclic/self-referencing, Draft, Completed, and malformed dependencies, transitive edges, stale/missing required artifacts, configured locations, and propagation across a three-spec chain. With fresh evidence and all real tasks checked, verify that unchecked fenced, commented, and quoted examples do not keep a spec Ready or block a valid Completed transition. Cover nested/custom task rows and an unterminated literal region that leaves Status unchanged without a separate blocker.
- [X] T013 [P] [US2] Add Status command contract checks in `tests/test_status_hooks.py` that preserve the bare report and current hook contextual inputs and route only explicit `revalidate` to the direct runner, without analysis, migration, prompting, or Git operations.

### Implementation for User Story 2

- [X] T014 [US2] Parse canonical `Depends on` header metadata and resolve the shared graph in `src/factory/scripts/status.py` according to [data-model.md](data-model.md#spec-index) fields `Spec snapshot.declared dependency identities or parse issue` and `Dependency.one directed edge to a full directory ID`. Apply discovery gaps to possible targets and collisions before declaring a dependency missing or uniquely resolved; implement [the declaration contract](contracts/status-revalidation.md#discovery-and-dependency-declaration) without interpreting prose or short names.
- [X] T015 [US2] Apply one transitive dependency gate in `src/factory/scripts/status.py` before every existing Ready mutation (standalone Analyze, Graduate finalization, and Converge); keep each operation's established eligibility, distinguish a definite blocker from an inconclusive check, and do not run project-wide revalidation from a hook.
- [X] T016 [US2] Update the existing task reader in `src/factory/scripts/status.py` to implement [data-model.md](data-model.md#task-inventory) fields `Task inventory.entries` and `Task inventory.verified`; use it wherever Status counts tasks and preserve Converge's verified append rule. Implement the project-wide evaluator using [data-model.md](data-model.md#readiness-decision) rules `Readiness decision.definite local blocker` and `Readiness decision.definite dependency blocker`; reuse existing freshness and Status logic, evaluate only initial Ready candidates, and propagate confirmed Draft writes irrespective of discovery order.
- [X] T017 [US2] Wire the direct runner and `/speckit-factory-status revalidate` in `src/factory/scripts/status.py` and `src/factory/commands/status.md`, using the [result envelope](contracts/status-revalidation.md#version-1-result) for normal and empty runs and preserving the bare command and existing hook contracts.

**Checkpoint**: The user can run an offline, project-wide check; definite blockers are demoted and existing Ready-setting operations apply the same dependency rule.

## Phase 5: User Story 3 - Act on results and recover safely (Priority: P2)

**Goal**: Make automation outcomes reproducible and distinguish deferred decisions, operational failures, and confirmed changes (FR-008–FR-010).

**Independent Test**: Inject inconclusive evidence, incomplete discovery, a concurrent edit and a write failure alongside independent blockers. Capture JSON and diagnostics, repeat, repair the failures, and show that only verified writes demote or propagate.

### Tests for User Story 3

- [X] T018 [P] [US3] Add failure/recovery tests in `tests/test_status.py` for read errors, unknown evidence, failed writes, and edits during guarded updates; verify otherwise-valid dependents of inconclusive/failed prerequisites remain Ready, independently confirmed violations still apply, and a recovered run applies only outstanding changes.
- [X] T019 [P] [US3] Add direct-runner [result contract](contracts/status-revalidation.md#version-1-result) tests in `tests/test_status_consumer.py` for deterministic UTF-8 stdout, all outcomes and exit paths, stderr remedies, identical results across equivalent initial checkouts, no-op repeats, and offline execution. Assert invalid configuration fails without writes, while valid scopes with bounded or total discovery failure, unreadable specs, or unverified Status are incomplete with stable portable issues even when no Ready candidate is identified; distinguish these cases from a verified empty run and verify independent demotion and retry after recovery.

### Implementation for User Story 3

- [X] T020 [US3] Complete safe update and uncertainty propagation in `src/factory/scripts/status.py` per [data-model.md](data-model.md#readiness-decision) rules `Readiness decision.inconclusive` and `Readiness decision.operational error`: recheck relevant guard inputs, protect newer spec content, distinguish unsuccessful writes from Draft on disk, and preserve independent results.
- [X] T021 [US3] Complete [the versioned result contract](contracts/status-revalidation.md#version-1-result) in `src/factory/scripts/status.py` with deterministic ordering, stable codes, portable fields, per-spec outcomes, and run-level issues. Map invalid scope to `failed`/2 and discovery gaps, unreadable specs, or unverified Status in a valid scope to `incomplete`/1 even when `specs` is empty; a `complete` empty result requires a fully inspected scope and verified non-Ready statuses. Emit actionable diagnostics separately and keep the installed skill's rendering in `src/factory/commands/status.md` consistent.
- [X] T022 [US3] Document configured discovery, dependency declarations, command/output examples, failure recovery, and workflow consumption in `src/factory/README.md`; explain which entries authorize downstream automation to act and leave remote actions to consumers.

**Checkpoint**: Consumers can act on confirmed `demoted` results without parsing prose; failures are actionable and repeat execution does not rewrite settled specs.

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validate contract, packaging, and consumer behavior before release.

- [X] T023 Update developer validation and compatibility guidance in `docs/README.md`, including the v1.4.8 upgrade boundary, packaging preflight, and offline consumer matrix.
- [X] T024 Run the targeted and full discovery suites in `tests/`, and execute `specs/009-portable-readiness-revalidation/quickstart.md` in two independent consumer projects on Windows and Linux, including native skill/receipt handoff, v1 upgrade, fresh LF/CRLF checkouts, all Ready gates, repeated runs, and failure recovery; record actual platform results and any blocked checks.

## Dependencies & Execution Order

### Phase Dependencies

- Setup (`T001`) precedes the foundation (`T002` → `T003`). Both must finish before the user-story changes.
- US1 follows the foundation. Its `src/factory/scripts/status.py` changes (`T006`–`T008`) are sequential. `T009` needs the converter; `T010`–`T011` rely on the packaged upgrade flow.
- US2 follows US1's completed evaluator plus the shared index. `T014` → `T015` → `T016` → `T017` modify the same runtime file. The contract test pair can be written independently of those runtime edits.
- US3 follows US2's working runtime and reuses US1's consumer harness. Implement `T020` → `T021` before documenting the final outcomes in `T022`.
- Polish follows all three story checkpoints; final consumer validation (`T024`) follows the documentation and implementation tasks.

### User Story Dependencies

- **US1 (P1)**: No dependency on other stories. Demonstrates portable reporting and safe upgrade.
- **US2 (P1)**: Depends on US1's portable evaluator. Demonstrates Ready decisions independently of US3's failure injection and consumer diagnostics.
- **US3 (P2)**: Depends on US2's renderer and revalidation operation. Demonstrates partial results, confidence in confirmed changes, and recovery.

### Within Each User Story

- Write the listed tests first and verify the feature-specific failures before implementation.
- Complete the story's implementation tasks before accepting its verification checkpoint.
- Do not parallelize changes to `src/factory/scripts/status.py` or repeated changes to the same test file across story phases.

### Parallel Opportunities

- The test pairs `T004`/`T005`, `T012`/`T013`, and `T018`/`T019` can each run within their own story phase.
- After implementation, run the final Windows and Linux validation on independent disposable projects.

## Parallel Example: User Story 1

```text
T004: Freshness regressions in tests/test_status.py
T005: Installed-package and upgrade scenarios in tests/test_status_consumer.py
```

## Parallel Example: User Story 2

```text
T012: Dependency and Ready lifecycle regressions in tests/test_status.py
T013: Skill/runner dispatch contract in tests/test_status_hooks.py
```

## Parallel Example: User Story 3

```text
T018: Guarded metadata writes and uncertainty propagation in tests/test_status.py
T019: Automation results and recovery in tests/test_status_consumer.py
```

## Implementation Strategy

### MVP First (User Story 1 Only)

Complete Setup, Foundation, and US1, then verify portable reporting in a fresh checkout and
automatic safe migration in a second project. This is the first demonstrable increment, not a
substitute for readiness revalidation.

### Incremental Delivery

Add US2's explicit command and lifecycle parity, then US3's recovery and structured diagnostics.
Finish with both the targeted repository tests and independent-consumer matrix.

### Parallel Team Strategy

Split test pairs by file within each phase; keep shared Status changes sequential. Run the
cross-platform consumer scenarios independently after the feature is integrated.

## Notes

- A portable v2 baseline is authoring evidence, not a readiness receipt.
- Compare equivalent initial state across checkouts; a second run after demotions intentionally reports fewer Ready candidates.
- A missing pre-hook or unverified save is not valid evidence and must not be reconstructed from current files.

## Phase 7: Convergence

- [X] T025 [CRITICAL] Validate the packaged upgrade helper in a separate initialized Spec Kit v1.4.8 consumer using the real extension CLI JSON reports and generated active integration files; verify invocation and hook readback, automatic v1 migration, and recovery before relying on synthetic fixtures per Constitution VI, SC-002, and T005 (partial).
- [X] T026 Align `src/factory/scripts/upgrade.py` with the standard-library-only runtime declared in the plan; do not rely on dev-only PyYAML and add a clean-runtime regression per plan: Primary Dependencies and Constitution V (contradicts).
- [X] T027 Distinguish an absent `spec-locations.json` from a dangling link or inspection failure; fail closed instead of silently scanning only the default root, and add regressions per FR-005 and T002 (contradicts).
- [X] T028 Preserve unreadable spec identities during portable case/Unicode collision checks so a dependency cannot resolve uniquely when an unreadable alias may exist; report it as unverified without speculative demotion and add lifecycle regressions per FR-006 and FR-008 (contradicts).
- [X] T029 Recheck the plan/tasks artifacts, freshness evidence, and task inventory used for a readiness decision before a guarded demotion; add concurrent-change and recovery regressions per FR-008 and plan implementation sequence 4 (partial).

## Phase 8: Convergence

- [X] T030 Add actionable remediation to Factory upgrade results in `src/factory/scripts/status.py` and `src/factory/scripts/upgrade.py`: explain for each `unverifiable` artifact and for unbound legacy record groups whether to run the upgrade in the original checkout or rerun verified Plan/Tasks authoring, without changing the result statuses; cover in `tests/test_status.py` per FR-003 (partial)
- [X] T031 Document the version 1 revalidation result for consumers in `src/factory/README.md`: `schema_version`, run `status` and exit codes, per-spec outcomes, stable reason and issue codes, a result example, the direct-runner invocation for workflow shell steps, which entries authorize downstream action, and recovery per FR-009 (partial)
- [X] T032 Reconcile the emitted `readiness_inputs_changed` and `readiness_inputs_unverified` reason codes with the stable code list in `specs/009-portable-readiness-revalidation/contracts/status-revalidation.md` and `src/factory/README.md` per FR-009 (contradicts)
- [X] T033 Update the evidence-binding wording in `src/factory/README.md` to describe the line-ending-tolerant final-save receipt per Constitution VIII (partial)

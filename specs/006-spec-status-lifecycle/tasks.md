---
description: "Task list for Spec Status Lifecycle"
---

# Tasks: Spec Status Lifecycle

**Input**: Design documents in `specs/006-spec-status-lifecycle/`

**Prerequisites**: [Plan](plan.md), [specification](spec.md), [research](research.md),
[data model](data-model.md), [hook contract](contracts/hook-contract.md), and
[quickstart](quickstart.md)

**Tests**: Required by the project constitution. Use focused standard-library unit and manifest
tests, followed by the real-agent self-host and consumer checks in quickstart.md.

**Organization**: Tasks are ordered by dependency and user-story priority. Shared runtime
infrastructure precedes the independently testable story integrations.

## Phase 1: Setup

**Purpose**: Keep local self-host installation output out of the extension source and tracked
development files.

- [X] T001 [P] Add `.github/skills/speckit-factory-*/` to `.gitignore` for generated local Factory skill copies; preserve existing ignore rules and do not ignore tracked user-owned files.

## Phase 2: Foundational

**Purpose**: Establish the single byte-preserving status writer used by every transition.

- [X] T002 [P] Create `tests/test_status.py` with standard-library tests for all three target states, idempotency, unchanged bytes outside the Status token, and rejection of missing, duplicate, and unrecognized status lines; cite the `data-model.md` definitions for `Feature specification.Status` and `Feature specification.Path`.
- [X] T003 Implement `src/factory/scripts/status.py` as the sole status writer, accepting an explicit spec path and target state and enforcing the validation, no-op, diagnostic, and byte-preservation rules in `contracts/hook-contract.md`; use `data-model.md` definitions for `Feature specification.Status` and `Feature specification.Path`.

**Checkpoint**: Helper tests pass; no hook or command may implement separate file mutation.

## Phase 3: User Story 1 - See when a spec is ready to implement (Priority: P1, MVP)

**Goal**: Apply Draft and Ready transitions in both the Factory development checkout and consumer projects, while distinguishing standalone analysis from Graduate.

**Independent Test**: Install the extension locally from `src/factory/` and in a disposable consumer. Run the Draft flow, standalone analysis with high-only findings, and Graduate through high-only remediation and final readiness. Verify identical states, correct finalization, and valid Graduate JSON output.

### Implementation for User Story 1

- [X] T004 [P] [US1] Create `src/factory/commands/status-draft.md` for successful `after_specify`, `after_clarify`, `after_plan`, and `after_tasks` hooks; resolve the active spec path, request Draft from the shared helper, and report its result.
- [X] T005 [P] [US1] Create `src/factory/commands/status-analyze.md` to apply the standalone critical threshold, keep Graduate Draft for high or critical findings, never promote an intermediate Graduate analysis, and fail closed when invocation mode or outcome is unclear; use `data-model.md` definitions for `Lifecycle result.Invocation mode`, `Lifecycle result.Command outcome`, and `Task list.Open task count`.
- [X] T006 [US1] Extend `src/factory/commands/graduate.md` to pass the completed workflow readiness outcome and resolved feature path to the shared status-analysis command only after a successful run; set Ready for final ready with open tasks, Draft for successful not-ready, and leave status unchanged for failed or unknown results; cite `data-model.md` definitions for `Graduate result.Readiness outcome` and `Feature specification.Path`.
- [X] T007 [US1] Create `tests/test_status_hooks.py` to verify each US1 event is registered exactly once as mandatory and each target command exists in `provides.commands` and on disk in `src/factory/`; run these tests before adding the US1 hook registrations.
- [X] T008 [US1] Register `speckit.factory.status-draft` and `speckit.factory.status-analyze` in `src/factory/extension.yml` and add mandatory `after_specify`, `after_clarify`, `after_plan`, `after_tasks`, and `after_analyze` hooks targeting the registered commands; preserve the timestamp hook and support the declared Spec Kit minimum. Add the two new commands to the existing exact command-list assertion in `tests/test_extension.py`.
- [X] T009 [US1] Execute the US1 draft, standalone-analysis, and Graduate scenarios in `specs/006-spec-status-lifecycle/quickstart.md` using the local development install and a separate consumer; record actual hook execution and verify only permitted Status changes and valid Graduate output.

**Checkpoint**: Draft and Ready transitions work from the same extension in both environments; a Graduate run does not become Ready before its completed readiness result.

## Phase 4: User Story 2 - See when a spec is fully implemented (Priority: P2)

**Goal**: Mark a feature Completed only after successful implementation of every task and return it to Ready when convergence appends work.

**Independent Test**: In both installed environments, complete all tasks and verify Completed; leave a task open and verify no false completion; append a task during convergence and verify Ready, then verify no-op convergence preserves the status.

### Implementation for User Story 2

- [X] T010 [P] [US2] Create `src/factory/commands/status-implement.md` to request Completed only after a verifiably successful implementation with no open tasks; otherwise leave Status unchanged, using `data-model.md` definitions for `Lifecycle result.Command outcome` and `Task list.Open task count`.
- [X] T011 [P] [US2] Create `src/factory/commands/status-converge.md` to request Ready only when a successful convergence report confirms tasks were appended; otherwise leave Status unchanged, using the `data-model.md` definition for `Lifecycle result.Command outcome`.
- [X] T012 [US2] Extend `tests/test_status_hooks.py` to verify the implementation and convergence events are each registered once as mandatory hooks and their targets exist in `provides.commands` and on disk; run these tests before adding the US2 hook registrations.
- [X] T013 [US2] Register `speckit.factory.status-implement` and `speckit.factory.status-converge` in `src/factory/extension.yml` and add mandatory `after_implement` and `after_converge` hooks; preserve the existing US1 hooks and ensure all seven hook targets are registered commands. Add the two new commands to the existing exact command-list assertion in `tests/test_extension.py`.
- [X] T014 [US2] Execute the US2 incomplete/completed implementation and convergence scenarios in `specs/006-spec-status-lifecycle/quickstart.md` in both the self-host checkout and consumer; confirm the expected state after each hook.

**Checkpoint**: Completed and convergence transitions use the same status writer and preserve prior status whenever completion or appended work is not verified.

## Phase 5: User Story 3 - Keep status changes safe and predictable (Priority: P3)

**Goal**: Make malformed input, missing evidence, failures, cancellations, and omitted hooks safe and explicit.

**Independent Test**: In both environments, exercise missing, duplicate, and unrecognized Status values; failed or cancelled commands; ambiguous outcome/path/mode; idempotency; line endings; and a deliberately omitted hook. Verify unchanged bytes and actionable results, and mark omitted-hook runs incomplete.

### Implementation for User Story 3

- [X] T015 [US3] Extend `tests/test_status_hooks.py` to verify lifecycle instructions require a successful, unambiguous command result and resolved spec path before mutation, report skipped updates, and preserve Graduate's single-JSON workflow response contract.
- [X] T016 [US3] Execute the malformed-input, failure, cancellation, ambiguity, byte-preservation, idempotency, line-ending, and omitted-hook scenarios in `specs/006-spec-status-lifecycle/quickstart.md` against both installations; record unchanged-file comparisons and user-visible outcomes.

**Checkpoint**: Every uncertain or unsupported update leaves the spec unchanged and explains why; an omitted hook is reported as incomplete validation.

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Document installation and lifecycle behavior and run the complete validation.

- [X] T017 [P] Document states, transitions, agent-mediated hook behavior, preset distinction, and development self-host instructions in `docs/README.md`. Explain how to read the hook result (updated, already matching, or skipped with a reason) and why Status can remain stale if the agent omits the hook.
- [X] T018 [P] Document consumer installation, lifecycle transitions, Graduate finalization, and agent-hook limitations in `src/factory/README.md`. Explain how to read the hook result (updated, already matching, or skipped with a reason) and why Status can remain stale if the agent omits the hook.
- [X] T019 Run `python -m unittest discover -s tests` and the complete two-environment validation in `specs/006-spec-status-lifecycle/quickstart.md`; report any skipped mandatory hook or unverified Graduate JSON behavior as incomplete, not passing.

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001 can run independently.
- **Foundational (Phase 2)**: T002 precedes T003; T003 blocks all hook integrations.
- **US1 (Phase 3)**: T004 and T005 follow T003 and can be authored in parallel. T006 depends on T005. T007 tests the commands from T004-T006 before T008 registers them. T009 depends on the US1 integration and tests.
- **US2 (Phase 4)**: Depends on the shared helper and US1 manifest integration. T010 and T011 can be authored in parallel; T012 tests them before T013 registers them. T014 follows the integration.
- **US3 (Phase 5)**: Depends on both lifecycle hook integrations. T015 precedes T016.
- **Polish (Phase 6)**: T017 and T018 can run in parallel after the behavior is established. T019 follows all implementation, documentation, and scenario work.

### User Story Dependencies

- **US1 (P1)**: Depends on the shared helper; delivers Draft/Ready and Graduate behavior as the MVP.
- **US2 (P2)**: Follows US1 because it extends the same manifest and uses its helper and status commands.
- **US3 (P3)**: Follows both hook integrations because its safety validation spans every lifecycle command.

### Parallel Opportunities

- T001 and T002 touch separate files and can proceed independently.
- After T003, T004 and T005 touch separate command files.
- After US1, T010 and T011 touch separate command files.
- T017 and T018 update separate documentation files.

## Parallel Example: User Story 1

```text
After T003:
Task: T004 src/factory/commands/status-draft.md
Task: T005 src/factory/commands/status-analyze.md

T006 extends Graduate using T005's status-analysis command.
```

## Parallel Example: User Story 2

```text
After US1:
Task: T010 src/factory/commands/status-implement.md
Task: T011 src/factory/commands/status-converge.md

T013 registers both commands after the T012 manifest tests are in place.
```

## Implementation Strategy

### MVP First (User Story 1)

1. Add the self-host output ignore rule and the status helper tests.
2. Implement the shared byte-preserving helper.
3. Add Draft and analysis commands, Graduate finalization, and the five US1 hook registrations.
4. Verify self-host and consumer behavior, including the high-only distinction and Graduate JSON contract.
5. Stop at the checkpoint if any mandatory hook is omitted or Graduate output is corrupted.

### Incremental Delivery

1. Deliver US1 so Draft and Ready work in both environments.
2. Add US2 completion and convergence transitions.
3. Validate US3 safety and explicit skip reporting across all hooks.
4. Update development and consumer documentation; run the full suite and quickstart.

## Notes

- All tasks use the required checkbox, sequential ID, optional parallel marker, story label only in story phases, and an exact repository-relative path.
- `data-model.md` is canonical for constrained fields. Implementing tasks cite each relevant `Entity.field` directly.
- The local development installation copies the extension; refresh it safely after source changes and never overwrite user-owned skills.
- Passing helper tests or fixture workflow tests alone does not demonstrate real-agent hook execution.

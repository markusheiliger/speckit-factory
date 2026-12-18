---

description: "Task list for the development Status skill"
---

# Tasks: Development Status Skill

**Input**: Design documents from `specs/012-dev-status-skill/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/dev-spec-status.md, quickstart.md

**Tests**: Included. The plan (research R7) requires the structural boundary test module
`tests/test_dev_status_skill.py`. All structural tests share that one file, so they run in
sequence.

**Organization**: Tasks are grouped by user story. US3 comes before US2, both P2, because US2
acceptance scenario 3 requires the Factory-free configuration.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: The user story the task belongs to (US1, US2, US3)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the shared structural test module that every story extends.

- [X] T001 Create `tests/test_dev_status_skill.py` as a `unittest` module.
  - Use a repository-root helper resolved from `Path(__file__).resolve().parents[1]`, following
    `tests/test_status.py`.
  - Add a small UTF-8 reader for `.github/skills/dev-spec-status/SKILL.md`,
    `.specify/extensions.yml`, and `AGENTS.md`.
  - Add no tests yet. Running
    `python -m unittest discover -s tests -p test_dev_status_skill.py` reports "Ran 0 tests"
    (exit code 5, NO TESTS RAN, is expected until T002).

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: None. The evaluator, `src/factory/scripts/status.py` from spec 011, is already
complete and is used unchanged (plan Structure Decision). User stories can begin after Phase 1.

---

## Phase 3: User Story 1 - Update spec Status on demand (Priority: P1) 🎯 MVP

**Goal**: A repository-local skill evaluates the named specs through `status.py evaluate` and
presents one result per spec.

**Independent Test**: Invoke the skill with spec 011 and an already Completed spec such as 010.
Spec 011 is corrected to `Completed`. Spec 010 is reported `unchanged`, and its file is not
written.

### Tests for User Story 1

> Write these tests first and confirm they fail before T003.

- [X] T002 [US1] Add `SkillContractTests` to `tests/test_dev_status_skill.py`. Assert that
  `.github/skills/dev-spec-status/SKILL.md`:
  - **Frontmatter and location**: exists and has YAML frontmatter with `name: dev-spec-status`
    and a nonempty `description`. The name does not start with `speckit-`, and no `dev-spec-status`
    path exists under `src/factory/` (FR-001).
  - **Invocation**: invokes `src/factory/scripts/status.py evaluate` with a `spec_ids` payload and
    never with `feature_dir` (FR-002, FR-003).
  - **Invocation boundary**: contains exactly one command matching `status.py evaluate`, no match
    for `status.py\s+(begin|read|measure|complete)`, no `feature_dir`, and no
    `/speckit-factory-status` invocation (FR-002, FR-005).
  - **Stated prohibitions**: has a prohibitions section that names: no other modes, no evidence,
    no `.specify/factory/` writes, no hooks, no `.specify/feature.json` read or change, and no Git
    operations (FR-005, FR-006).
  - **Empty input**: states the usage-and-stop behavior for empty input, cited as `data-model.md`
    `Invocation.spec IDs`.
  - **Failure handling**: states no-correction, no-retry failure handling, cited as
    `data-model.md` `Helper failure.message` (FR-007).

### Implementation for User Story 1

- [X] T003 [US1] Create `.github/skills/dev-spec-status/SKILL.md` according to
  `contracts/dev-spec-status.md`.
  - **Frontmatter**: `name: dev-spec-status` and a `description` saying it is development-only
    and evaluate-only, for use after Implement or Converge, or on demand (research R6).
  - **Spec ID resolution** (`data-model.md` `Spec ID.value`): resolve against `specs/` only. Never
    read `.specify/feature.json`, the branch, or the open file.
  - **Spec ID list** (`data-model.md` `Invocation.spec IDs`): deduplicate the list, keeping first
    occurrences.
  - **Interpreter** (research R2): use `python` on Windows and `python3` elsewhere, and verify it
    is Python 3 first.
  - **Command**: run `<python3> src/factory/scripts/status.py evaluate` from the repository root
    with `{"spec_ids":[...]}` on standard input.
  - **One line per result, in evaluator order**: present each field verbatim:
    `data-model.md` `Evaluation result.feature`, `Evaluation result.outcome`,
    `Evaluation result.previous`, `Evaluation result.status`, `Evaluation result.reasons`, and
    `Evaluation result.diagnostics`.
  - **Dependents**: label dependents per `data-model.md` `Evaluation result.role`, as either a
    dependent correction or an inconclusive dependent write.
  - **Summary**: end with a count of results by outcome.
  - **Helper failure**: on an exit code other than 0, or a top-level `status` other than `ok`,
    report `data-model.md` `Helper failure.message` and stop. Claim no correction and do not
    retry.
  - **Prohibitions**: list them explicitly: no other modes, no evidence, no `.specify/factory/`
    writes, no hooks, no `feature.json` change, and no Git operations (FR-005, FR-006).
  - **Before implementation**: note that evaluating a spec before implementation demotes an
    author-set `Ready` to `Draft`.
  - **Verify**: the T002 tests pass.
- [X] T004 [US1] Validate US1 on this repository by following `quickstart.md` steps 2–4. Record
  the observed results under a new "Acceptance record" heading in
  `specs/012-dev-status-skill/quickstart.md`.
  - **Step 2**: snapshot `git status --porcelain` and SHA-256 hashes of all `specs/*/spec.md`,
    `.specify/feature.json`, and `.specify/extensions.yml` immediately before the run. Evaluate specs 001–011.
    Comparing the snapshot before and after must show only spec 011's Status line changed, from `Draft` to
    `Completed`. `.specify/feature.json` is byte-identical, and no `.specify/factory/` directory
    exists.
  - **Step 3**: an immediate rerun gives all `unchanged` with zero writes.
  - **Step 4**: check the no-ID usage stop, the per-ID `inconclusive` result for
    `specs/999-missing`, and the ambiguous shorthand `0` together with `011`.

**Checkpoint**: The MVP is complete. Spec Status can be evaluated on demand.

---

## Phase 4: User Story 3 - Remove stale Factory configuration (Priority: P2)

**Goal**: `.specify/extensions.yml` no longer lists Factory or registers any Factory hook, and
the non-Factory settings are preserved.

**Independent Test**: The configuration has zero `factory` references, still parses as YAML,
and a native Spec Kit command reports no Factory hooks.

### Tests for User Story 3

- [X] T005 [US3] Add `ExtensionsConfigTests` to `tests/test_dev_status_skill.py`.
  - Parse `.specify/extensions.yml`; use `yaml.safe_load` if PyYAML is importable, otherwise a
    minimal line check, and skip only the parse assertion when PyYAML is missing.
  - Assert `data-model.md` `Spec Kit configuration.installed` is `[]` and
    `Spec Kit configuration.hooks` is `{}`.
  - Assert `Spec Kit configuration.settings` still contains `auto_execute_hooks: true`.
  - Assert the file contains no case-insensitive `factory` text (FR-008, SC-004).

### Implementation for User Story 3

- [X] T006 [US3] Edit `.specify/extensions.yml` to Spec Kit v1.4.8's normalized empty state
  (research R4). Do not run `specify extension remove`.
  - Set `data-model.md` `Spec Kit configuration.installed` to `[]`.
  - Keep `data-model.md` `Spec Kit configuration.settings` byte-for-byte.
  - Replace every hook event with `data-model.md` `Spec Kit configuration.hooks` `{}`.
  - **Verify**: the T005 tests pass.

**Checkpoint**: Native commands no longer surface Factory hooks.

---

## Phase 5: User Story 2 - Keep Status current after implementation work (Priority: P2)

**Goal**: Repository guidance tells agents to evaluate the affected spec after Implement or
Converge, without hooks.

**Independent Test**: `AGENTS.md` alone explains how and when to run the skill and what Status
it cannot confirm (SC-005). Following it after a Converge run that appends tasks to a Completed
spec yields `Ready`.

### Tests for User Story 2

- [X] T007 [US2] Add `AgentGuidanceTests` to `tests/test_dev_status_skill.py`. Assert `AGENTS.md`
  contains a section that names `dev-spec-status` and covers each FR-009 item:
  - invocation with spec IDs;
  - running it with exactly the affected spec's ID after Implement or Converge;
  - author-set `Ready` before implementation, which evaluation demotes to `Draft`;
  - the constitution's bounded exception, which is not Factory validation;
  - that no Factory hooks are registered.

### Implementation for User Story 2

- [X] T008 [US2] Add a "Spec Status evaluation" section to `AGENTS.md`, per the contract section
  "Lifecycle integration" and research R5.
  - Cover purpose, invocation with explicit spec IDs, and automatic use after
    `/speckit-implement` and `/speckit-converge` with that spec's ID only.
  - Cover Status outcomes without evidence (`data-model.md` "Status outcomes without evidence"),
    including that a Completed spec with appended unchecked tasks becomes `Ready`.
  - Explain the pre-implementation `Ready` demotion.
  - Reference constitution v2.3.0's Status evaluation exception.
  - Keep the existing upstream-citation guidance unchanged.
  - **Verify**: the T007 tests pass.
- [X] T009 [US2] Validate US2 acceptance scenario 2 without creating evidence: run
  `python -m unittest discover -s tests -p test_status.py` and confirm that
  `test_completion_and_implementation_precede_missing_evidence` passes. That test covers a
  `Completed` spec with an unchecked task becoming `Ready` under FR-004a, without recorded
  evidence. Record the test name and the result in the acceptance record in
  `specs/012-dev-status-skill/quickstart.md`.

**Checkpoint**: All user stories work independently.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T010 Run `quickstart.md` steps 1 and 5 in full and record the results in
  `specs/012-dev-status-skill/quickstart.md`.
  - **Step 1**: `python -m unittest discover -s tests -p test_dev_status_skill.py` passes.
  - **Step 5**: a native read-only Spec Kit command reports no Factory hooks.
- [X] T011 Run the full suite with `python -m unittest discover -s tests` and confirm there are no
  regressions. On Windows, record any failures caused only by the known broken `python3` alias
  separately from real regressions.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Empty.
- **US1 (Phase 3)**: Depends on T001.
- **US3 (Phase 4)**: Depends on T001. Its test (T005) is in the shared test file, so it runs
  after T002. T006 has no dependency on US1.
- **US2 (Phase 5)**: Depends on T001. Its scenario 3 relies on US3 (T006). T008 documents the
  skill from T003.
- **Polish (Phase 6)**: Depends on all stories.

### Task Order

T001 → T002 → T003 → T004 → T005 → T006 → T007 → T008 → T009 → T010 → T011

### Parallel Opportunities

- After T005 is written, T006 (`.specify/extensions.yml`) can run in parallel with T003
  (`SKILL.md`). It is not marked [P] because the shared test file serializes the preceding test
  tasks.
- T008 (`AGENTS.md`) touches a different file from T003 and T006, so it can be drafted alongside
  them once T007 exists.
- No task is marked [P]: every test task edits `tests/test_dev_status_skill.py`, and each
  implementation task depends on its story's test task.

## Parallel Example

```text
# After T002, T005, and T007 exist in the test module:
Task: "T003 Create .github/skills/dev-spec-status/SKILL.md"
Task: "T006 Edit .specify/extensions.yml"
Task: "T008 Add the Spec Status evaluation section to AGENTS.md"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Complete T001–T003, then validate with T004. Spec 011 becomes `Completed`.
2. Stop and review the evaluation results.

### Incremental Delivery

1. Add US3 (T005–T006). Factory hooks are no longer surfaced.
2. Add US2 (T007–T009). Agents keep Status current after Implement and Converge.
3. Finish with the polish tasks (T010–T011).

## Notes

- Do not install Factory, copy the evaluator, record evidence, register hooks, or change
  `.specify/feature.json` in any task (constitution v2.3.0).
- After implementation, evaluate spec 012 itself with the new skill, following the `AGENTS.md`
  guidance.

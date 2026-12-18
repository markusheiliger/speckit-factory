---

description: "Task list for development Status hooks"
---

# Tasks: Development Status Hooks

**Input**: Design documents from `specs/013-dev-status-hooks/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/status-hooks.md, quickstart.md

**Tests**: Included. FR-007 requires structural tests that accept exactly the approved
registrations and fail on each listed violation. Every test task edits
`tests/test_dev_status_skill.py`, so test tasks run in sequence.

**Organization**: Tasks are grouped by user story. US1 and US2 are both P1. US2's skip rules
extend the "Hook invocation" section that US1 creates.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: The user story the task belongs to (US1, US2, US3)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Shared test helpers used by every story's checks.

- [X] T001 In `tests/test_dev_status_skill.py`, add two module-level helpers and no new tests:
  - `lifecycle_events()`: derive the expected event set by scanning
    `.github/skills/speckit-*/SKILL.md` for `hooks.(before|after)_<name>` (research R1). Today it
    must yield 18 events.
  - `hook_config_violations(config, events)`: return a list of violation strings for a parsed
    configuration mapping. An empty list means the configuration is valid.

  Run `python -m unittest discover -s tests -p test_dev_status_skill.py`. The existing tests must
  still pass, except `ExtensionsConfigTests`, which still asserts `hooks: {}` and is replaced in
  T002.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: None. Spec 012's `dev-spec-status` skill and `src/factory/scripts/status.py` are
used unchanged, except for the documented `SKILL.md` additions in the user story phases.

---

## Phase 3: User Story 1 - Status updates at every lifecycle step (Priority: P1) 🎯 MVP

**Goal**: Every native command's pre-hooks and after-hooks run `dev-spec-status` for exactly the
spec that the command resolved.

**Independent Test**: Spec Kit's `HookExecutor` returns one `dev`/`dev-spec-status` hook for each
of the 18 events, and `specify extension list` still reports no extensions. At the end of this
feature's `/speckit-implement`, the `after_implement` hook corrects spec 013 to `Completed`.

### Tests for User Story 1

> Write these first. Confirm they fail before T004 and T005.

- [X] T002 [US1] Replace `ExtensionsConfigTests` in `tests/test_dev_status_skill.py`.
  - Parse `.specify/extensions.yml` with PyYAML, and assert that
    `hook_config_violations(config, lifecycle_events())` is empty.
  - Implement the validator's positive rules so that `hooks` keys equal the derived events. Each
    event has exactly one entry with `extension == "dev"`, `command == "dev-spec-status"`,
    `enabled is True`, `optional is False`, and an absent or null `condition`.
  - Also check `installed == []`, that `settings == {"auto_execute_hooks": True}`, and that the
    raw file contains no case-insensitive `factory`.
- [X] T003 [US1] Extend `SkillContractTests` in `tests/test_dev_status_skill.py`. Assert that
  `.github/skills/dev-spec-status/SKILL.md` has a `## Hook invocation` section that:
  - recognizes `EXECUTE_COMMAND: dev-spec-status`;
  - tells the agent to pass the triggering command's resolved spec ID as the argument;
  - forbids `.specify/feature.json`, the branch, and the open file as target sources;
  - prefixes results with the event name;
  - always returns control to the triggering command.

  The existing test that requires exactly one `status.py evaluate` invocation must still pass.

### Implementation for User Story 1

- [X] T004 [US1] Rewrite `.specify/extensions.yml` to the registration from contract §1.
  - **Installed** (`data-model.md` `Spec Kit configuration.installed`): set to `[]`.
  - **Settings** (`data-model.md` `Spec Kit configuration.settings`): keep unchanged.
  - **Hooks** (`data-model.md` `Spec Kit configuration.hooks`): add one entry for each
    `data-model.md` `Lifecycle event.name`. Each entry sets:
    - `data-model.md` `Hook registration.extension`,
    - `data-model.md` `Hook registration.command`,
    - `data-model.md` `Hook registration.enabled`,
    - `data-model.md` `Hook registration.optional`,
    - `data-model.md` `Hook registration.priority`,
    - `data-model.md` `Hook registration.prompt`,
    - `data-model.md` `Hook registration.description`,
    - and omits `data-model.md` `Hook registration.condition`.
  - **Order**: list events in `before_`/`after_` pairs, in lifecycle order: constitution,
    specify, clarify, plan, tasks, checklist, analyze, implement, converge.
  - Keep CRLF line endings.
  - **Verify**: the T002 tests pass.
- [X] T005 [US1] Add a `## Hook invocation` section to
  `.github/skills/dev-spec-status/SKILL.md` per contract §2.
  - Explain that hook context is a native command emitting `EXECUTE_COMMAND: dev-spec-status`.
  - With no explicit IDs, evaluate `data-model.md` `Target spec.id`: the spec the triggering
    command resolved (its `FEATURE_DIR` or explicit target), passed as the skill's argument.
  - Present results with the event prefix.
  - Report `data-model.md` `Hook outcome.kind` (`evaluated`).
  - On failure, report once, do not retry, and return control. A pre-hook failure never stops the
    command, and an after-hook failure never changes its outcome.
  - Keep the single `status.py evaluate` command line and the spec 012 on-demand rules.
  - **Verify**: the T003 tests pass.
- [X] T006 [US1] Validate quickstart step 2.
  - Using Spec Kit's own Python
    (`%APPDATA%\uv\tools\specify-cli\Scripts\python.exe`), call
    `HookExecutor(Path.cwd()).get_hooks_for_event(e)` for all 18 events. Each must return exactly
    one `dev`/`dev-spec-status` hook.
  - Run `specify extension list`. It must report "No extensions installed."
  - Record both results under an "Acceptance record" heading in
    `specs/013-dev-status-hooks/quickstart.md`.

**Checkpoint**: The MVP is complete. Hooks fire on every event and target the resolved spec.

---

## Phase 4: User Story 2 - Skip events with no spec in scope (Priority: P1)

**Goal**: Events without a single target spec report `skipped`, evaluate nothing, and never fall
back to a guessed target.

**Independent Test**: Run the skill in hook context for `before_constitution`,
`after_constitution`, and `before_specify`. Each prints one `skipped` line, and all `spec.md`
hashes are unchanged.

### Tests for User Story 2

- [X] T007 [US2] Extend `SkillContractTests` in `tests/test_dev_status_skill.py`. Assert that the
  `## Hook invocation` section:
  - names `before_specify`, `before_constitution`, and `after_constitution` as skip events;
  - covers "no resolved spec" as a skip;
  - gives the line format `dev-spec-status: skipped (no spec in scope for <event>)`;
  - states that `after_specify` evaluates the newly created spec.

### Implementation for User Story 2

- [X] T008 [US2] Extend the `## Hook invocation` section in
  `.github/skills/dev-spec-status/SKILL.md` with the event-to-target mapping from
  `data-model.md`.
  - When `data-model.md` `Target spec.id` is none, report `data-model.md` `Hook outcome.kind`
    `skipped` with the contract line format and run no evaluator.
  - Never derive the target from `.specify/feature.json`, the branch, or the open file (FR-004).
  - **Verify**: the T007 tests pass.
- [X] T009 [US2] Validate quickstart step 4.
  - Snapshot the SHA-256 hashes of all `specs/*/spec.md`.
  - Following the skill's hook invocation rules, handle `before_constitution`,
    `after_constitution`, and `before_specify`, with no spec in scope.
  - Confirm three `skipped` lines, no evaluator run, and unchanged hashes.
  - Record the results in `specs/013-dev-status-hooks/quickstart.md`.

**Checkpoint**: Events without a spec stay quiet and never guess a target.

---

## Phase 5: User Story 3 - Configuration and guidance stay compliant (Priority: P2)

**Goal**: The structural tests reject every violation listed in FR-007, and `AGENTS.md` and the
skill describe the hook-driven `Draft` → `Completed` progression.

**Independent Test**: The test module passes on the real configuration. Each of the six mutated
configurations yields a violation. `AGENTS.md` alone explains the trigger, skip, progression, and
on-demand use.

### Tests for User Story 3

- [X] T010 [US3] Add `HookConfigViolationTests` to `tests/test_dev_status_skill.py`. Using a deep
  copy of the parsed real configuration, assert that `hook_config_violations` reports each of
  these mutations separately (FR-007):
  - a `factory` hook entry;
  - a second entry with a different command;
  - a removed event;
  - an extra event (`after_taskstoissues`);
  - a non-empty `condition`;
  - `installed: ["dev"]`.
- [X] T011 [US3] Update the guidance tests in `tests/test_dev_status_skill.py`.
  - In `AgentGuidanceTests`, replace the patterns for "after Implement or Converge, run it" and
    "`Ready` before implementation starts stays author-set" with patterns for:
    - hooks on every lifecycle event;
    - `skipped` when no spec is in scope;
    - `Draft` → `Completed`;
    - `Ready` only through FR-004a;
    - demotion of an author-set pre-implementation `Ready`;
    - on-demand use;
    - constitution v2.4.0;
    - no Factory hooks.
  - In `SkillContractTests`, assert that the "Status without evidence" section states the v2.4.0
    demotion wording and no longer says "only when that demotion is intended" (FR-009).

### Implementation for User Story 3

- [X] T012 [P] [US3] Rewrite the "Spec Status evaluation" section of `AGENTS.md` per contract §3.
  - **Hooks**: hooks on all lifecycle events evaluate the spec each command targets, and events
    with no spec skip.
  - **Progression**: specs move `Draft` → `Completed`, with `Ready` only through FR-004a. An
    author-set pre-implementation `Ready` is demoted.
  - **On demand**: invocation with explicit IDs still works.
  - **Scope**: constitution v2.4.0's repository-local hooks and the Status evaluation exception,
    not a validation of Factory, and no Factory hooks.
  - Keep the upstream-citation guidance unchanged.
  - **Verify**: the T011 `AgentGuidanceTests` pass.
- [X] T013 [P] [US3] In `.github/skills/dev-spec-status/SKILL.md`, replace the "Status without
  evidence" paragraph about pre-implementation `Ready` with the v2.4.0 wording: "Status hooks run
  on pre-implementation events, so an author-set Ready is demoted to Draft; specs move Draft →
  Completed and Ready arises only through FR-004a" (FR-009).
  - **Verify**: the T011 `SkillContractTests` pass and the full module passes.

**Checkpoint**: Configuration drift and stale guidance are caught by tests.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T014 Validate quickstart steps 5–7 and record the results in
  `specs/013-dev-status-hooks/quickstart.md`.
  - **Step 5**: a zero-write repeat of the hook-context evaluation for
    `specs/012-dev-status-skill`. Both results are `unchanged`, and the hash is unchanged.
  - **Step 6**: an explicit target that differs from `.specify/feature.json`. The hook evaluates
    `specs/012-dev-status-skill`, not 013.
  - **Step 7**: a failure is reported once and control returns. Simulate it with a helper error
    payload, as in spec 012.
- [X] T015 Validate that the registrations survive Spec Kit configuration changes, in a
  disposable copy of the repository (never this checkout):
  - Run `specify extension add` with a throwaway local extension that registers one hook, then
    `specify extension remove` for it. Confirm that all 18 `dev`/`dev-spec-status` entries are
    unchanged, with no Factory entries.
  - Run `specify integration upgrade` and confirm the same.
  - Record both results in `specs/013-dev-status-hooks/quickstart.md`. If the upgrade drops the
    entries, record it and update the spec's edge case before closing this feature.
- [X] T016 Run the full suite with `python -m unittest discover -s tests` and confirm there are no
  regressions. Record any failures caused only by the known Windows `python3` alias separately.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **US1 (Phase 3)**: T002 and T003 depend on T001. T004 depends on T002, and T005 on T003.
  T006 depends on T004.
- **US2 (Phase 4)**: T007 depends on T003, because it extends the same test class and section.
  T008 depends on T005 and T007. T009 depends on T008.
- **US3 (Phase 5)**: T010 depends on T002, because it reuses the validator. T011 depends on T001.
  T012 depends on T011. T013 depends on T011 and T008, because it edits the same `SKILL.md`.
- **Polish (Phase 6)**: Depends on all stories. T015 needs only T004. T016 runs last.

### Task Order

T001 → T002 → T003 → T004 → T005 → T006 → T007 → T008 → T009 → T010 → T011 → T012 → T013 → T014 → T015 → T016

### Parallel Opportunities

- T012 (`AGENTS.md`) and T013 (`SKILL.md`) touch different files and both depend only on T011,
  plus T008 for T013. They are marked [P].
- T004 (`.specify/extensions.yml`) and T005 (`SKILL.md`) touch different files once T002 and
  T003 exist. They are not marked [P], because the preceding test tasks share one file.

## Parallel Example: User Story 3

```text
# After T011:
Task: "T012 Rewrite the Spec Status evaluation section of AGENTS.md"
Task: "T013 Replace the Status-without-evidence Ready wording in SKILL.md"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Complete T001–T006. Hooks are registered, and the skill evaluates the triggering command's
   spec.
2. Stop and validate with Spec Kit's `HookExecutor`.

### Incremental Delivery

1. Add US2 (T007–T009). Constitution events and `before_specify` skip cleanly.
2. Add US3 (T010–T013). Violations are caught and the guidance is current.
3. Finish with the polish tasks (T014–T016).

## Notes

- SC-002 is observed live by this feature's own `after_implement` hook. Once T004 is in place,
  `/speckit-implement` ends by running `dev-spec-status` for `specs/013-dev-status-hooks`, which
  should report `Draft → Completed`. Record that result in `quickstart.md` after the run. It
  cannot be a task, because every task must be checked before the hook evaluates.
- Pre-hooks of commands run after T004 (for example `/speckit-analyze`) also start evaluating
  their target spec. This is expected under constitution v2.4.0.
- Do not install any extension, add Factory entries, record evidence, or change
  `.specify/feature.json` (constitution v2.4.0).

---
description: "Task list for UTC Spec Directory Prefixes"
---

# Tasks: UTC Spec Directory Prefixes

**Input**: Design documents from `specs/002-utc-spec-prefix/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. The constitution (Principle VI) requires tests for behavior, failures and manifest integrity, and plan.md names the test files.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the extension files that every story builds on

- [X] T001 Create the `src/speckit-factory/scripts/` directory with an empty, executable-header Python module `src/speckit-factory/scripts/timestamp.py` (standard library only, `main()` entry point, writes one JSON object to stdout) per plan.md Project Structure
- [X] T002 [P] Create `tests/test_timestamp.py` with a `unittest` scaffold that imports `timestamp.py` by file path from `src/speckit-factory/scripts/` and provides helpers for a temporary project root, an injectable clock/time zone, and a stubbed `specify artifact info` runner

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The helper's fact gathering and the hook registration that both stories rely on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Implement reading of `.specify/init-options.json` in `src/speckit-factory/scripts/timestamp.py`, reporting raw values for data-model.md Numbering settings.feature_numbering and Numbering settings.branch_numbering as data-model.md Helper result.feature_numbering and Helper result.branch_numbering; a missing or unreadable file yields nulls, not an error (contracts/timestamp-helper.md Guarantees)
- [X] T004 Implement specify skill resolution in `src/speckit-factory/scripts/timestamp.py` per contracts/timestamp-helper.md resolution order and research.md R2: active-stack `sourcePath` from `specify artifact info speckit.specify --kind command --json`, else the default integration's manifest entry for `speckit.specify` (`speckit-specify/SKILL.md` folder or `speckit.specify.*` file); populate data-model.md Helper result.specify_skill_path and Helper result.specify_skill_source; injectable command runner for tests
- [X] T005 Implement result assembly and exit codes in `src/speckit-factory/scripts/timestamp.py`: data-model.md Helper result.status (`ok`/`error`), Helper result.error with an actionable message naming what was missing (CLI unavailable, unparsable output, no default integration, no matching entry, nonexistent path), Helper result.explicit_feature_directory from the `SPECIFY_FEATURE_DIRECTORY` environment variable unchanged; exit `0` for ok, `1` for error; no file writes
- [X] T006 Create the hook command `src/speckit-factory/commands/timestamp.md` with `description` and `scripts: py: scripts/timestamp.py` frontmatter, implementing contracts/timestamp-command.md Behavior steps 1–5 and its Output block; it must reference the file at `specify_skill_path` as the only authority for numbering precedence, explicit-directory handling, short-name generation and directory construction, without restating those rules (FR-003, FR-005); report data-model.md Hook outcome values `set`/`skip`/`error`
- [X] T007 Register the command and hook in `src/speckit-factory/extension.yml`: add `speckit.speckit-factory.timestamp` (`commands/timestamp.md`) under `provides.commands`, add top-level `hooks.before_specify` with `command: speckit.speckit-factory.timestamp`, `optional: false` and a description (research.md R1, FR-001); bump `extension.version` to `0.3.0`
- [X] T008 [P] Add manifest tests to `tests/test_extension.py`: the new command is registered and its file exists, `hooks.before_specify` targets it with `optional: false`, the command frontmatter references `scripts/timestamp.py` as the `py` variant and that file exists, and the version is `0.3.0`
- [X] T009 [P] Add skill-resolution tests to `tests/test_timestamp.py`: artifact `sourcePath` wins; core layer (null `sourcePath`) falls back to the integration manifest for both skills and commands layouts; each failure listed in T005 yields `status: error`, exit `1` and no `specify_skill_path`

**Checkpoint**: Helper and hook are registered and tested; stories can now be verified

---

## Phase 3: User Story 1 - Get the same prefix across time zones (Priority: P1) 🎯 MVP

**Goal**: In timestamp-numbered projects with no explicit directory, the hook supplies a directory whose prefix is the UTC date and time in the native format.

**Independent Test**: At one fixed instant in a positive and a negative UTC offset, the reported timestamp is identical and equals the UTC value, including when the local date differs (spec US1, SC-001).

### Tests for User Story 1

- [X] T010 [P] [US1] Add timestamp tests to `tests/test_timestamp.py`: fixed instant 2026-12-16T00:01:02Z evaluated under UTC+14 and UTC−10 both yield `20261216-000102`; output matches `^\d{8}-\d{6}$` (data-model.md Helper result.utc_timestamp); timestamp is captured once per run

### Implementation for User Story 1

- [X] T011 [US1] Implement data-model.md Helper result.utc_timestamp in `src/speckit-factory/scripts/timestamp.py` using `datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")` with an injectable clock (research.md R6, FR-002, clarification 2)
- [X] T012 [US1] Ensure `src/speckit-factory/commands/timestamp.md` instructs that, in timestamp mode with no explicit directory, the directory is built as the referenced skill describes with `utc_timestamp` as the prefix and reported as `SPECIFY_FEATURE_DIRECTORY=<path>` for the native command to use as explicitly provided (research.md R4, spec US1 scenario 2)

**Checkpoint**: US1 is fully functional and testable on its own

---

## Phase 4: User Story 2 - Keep existing directory choices (Priority: P2)

**Goal**: Explicit directories, sequential numbering and missing numbering preferences are left to native Spec Kit.

**Independent Test**: With an explicit directory, with `sequential`, and with no numbering setting, the hook reports `skip` and supplies no directory (spec US2, SC-002).

### Tests for User Story 2

- [X] T013 [P] [US2] Add tests to `tests/test_timestamp.py`: `SPECIFY_FEATURE_DIRECTORY` in the environment is reported verbatim in data-model.md Helper result.explicit_feature_directory; `sequential`, absent and legacy-only `branch_numbering` settings are reported raw without the helper choosing precedence
- [X] T014 [P] [US2] Add command-instruction tests to `tests/test_extension.py` asserting `src/speckit-factory/commands/timestamp.md` covers the `skip` outcome for explicit directories and non-timestamp modes, the `error` outcome only when an override is needed, and forbids creating files, writing `.specify/feature.json` or changing branches

### Implementation for User Story 2

- [X] T015 [US2] Ensure `src/speckit-factory/commands/timestamp.md` reports `TIMESTAMP_OUTCOME=skip` with no `SPECIFY_FEATURE_DIRECTORY` when a directory was provided explicitly (argument or environment) or the referenced skill's effective mode is not timestamp, and that a helper `error` is ignored in those cases (contracts/timestamp-command.md step 1, FR-004)

**Checkpoint**: US1 and US2 both work independently

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T016 [P] Document the timestamp hook (purpose, when it acts, outcomes, failure behavior, how the skill file is located) in `src/speckit-factory/README.md`
- [X] T017 [P] Update repository-level documentation that lists extension commands, if any, in `README.md` and `docs/README.md`
- [X] T018 Run `python -m unittest discover -s tests` and fix any failures
- [X] T019 Run the quickstart scenarios in a separate consumer project per `specs/002-utc-spec-prefix/quickstart.md`, confirming the hand-off risk in research.md R4

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup; blocks both stories
- **US1 (Phase 3)** and **US2 (Phase 4)**: Depend on Foundational; independent of each other
- **Polish (Phase 5)**: Depends on both stories

### Task Dependencies

- T003 → T004 → T005 (same file, sequential)
- T006 → T007 → T008
- T009 depends on T004 and T005
- T011 depends on T005; T012 depends on T006
- T015 depends on T006; T012 and T015 edit the same file, so run them sequentially
- T018 depends on all implementation and test tasks; T019 depends on T018

### Parallel Opportunities

- T002 alongside T001
- T008 and T009 together
- T010 and T013 (test files) alongside the US1/US2 implementation of other files
- T016 and T017 together

---

## Parallel Example: User Story 1

```text
Task: "T010 Add timestamp tests to tests/test_timestamp.py"
Task: "T012 Update hook instructions in src/speckit-factory/commands/timestamp.md"
```

## Parallel Example: User Story 2

```text
Task: "T013 Add unaffected-case tests to tests/test_timestamp.py"
Task: "T014 Add command-instruction tests to tests/test_extension.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 and Phase 2
2. Complete Phase 3 (US1)
3. **Stop and validate**: run the tests and quickstart scenario 1

### Incremental Delivery

1. Setup + Foundational → helper and hook registered
2. US1 → UTC prefixes in timestamp mode
3. US2 → unaffected cases verified
4. Polish → docs, full test run, consumer-project validation

---

## Notes

- [P] tasks touch different files and have no unfinished dependencies
- Commit after each task or logical group
- Do not copy the native specify skill's directory rules into the command (FR-003)

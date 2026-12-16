---
description: "Implementation tasks for Spec Kit Factory skill naming"
---

# Tasks: Spec Kit Factory Skill Naming

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [consumer contract](contracts/consumer-skills.md), and
[quickstart.md](quickstart.md)

**Tests**: Follow the spec's independent consumer tests and the constitution's automated
registration and packaging checks. Extend the existing tests rather than introducing a new harness.

## Format: `[ID] [P?] [Story?] Description`

- `[P]` denotes independent work in different files after its listed prerequisites are done.
- `[US1]` and `[US2]` map to the stories in [spec.md](spec.md).
- Paths below are relative to the repository root.

## Phase 1: Setup

**Purpose**: Prepare validation without changing the existing dev deployment.

- [X] T001 Confirm the Spec Kit 1.4.8, Copilot and packaging prerequisites in `specs/004-factory-skill-naming/quickstart.md`. Set up disposable consumers and keep a separate copy of the old dev source before moving the package; leave the real dev deployment untouched.

## Phase 2: Foundational

**Purpose**: Move the shared package root and keep the existing build and test paths aligned.

- [X] T002 Move `src/speckit-factory/` to `src/factory/`, keeping the package self-contained and leaving command behavior unchanged.
- [X] T003 [P] Retarget the workflow and Timestamp test fixture paths in `tests/graduate_harness.py` and `tests/test_timestamp.py` to `src/factory/` without changing behavior fixtures or assertions.
- [X] T004 [P] Retarget `.github/scripts/package.sh` and its fixtures in `tests/test_release_scripts.py` to `src/factory/`. Preserve the flat archive, root license and stamping; keep `.github/scripts/version.sh` and the build/version logic in `.github/workflows/release.yml` unchanged, and update the release note's install command for the new ID (see `data-model.md`: `Extension.version`).
- [X] T005 Extend the existing ZIP check in `tests/test_release_scripts.py` to assert the packaged `factory` ID while retaining the stamped version, archive contents and unchanged source manifest assertions. With the new source path wired up, confirm the new ID assertion fails on the old manifest (see `data-model.md`: `Extension.id` and `Extension.version`).

## Phase 3: User Story 1 - Find and run Factory skills (Priority: P1)

**Goal**: Expose the two exact new names with no aliases while preserving Graduate and the automatic UTC hook.

**Independent Test**: In a clean Copilot skills project, install the candidate, then use only the
packaged consumer README to find and start both skills on the first attempt. Inspect Graduate's
skill-local YAML and verify native `/speckit-specify` still applies the UTC behavior only when
appropriate.

### Tests

- [X] T006 [P] [US1] Update the source path and registration assertions in `tests/test_extension.py` for the new extension identity, command IDs, Graduate resource and single Timestamp hook binding without legacy aliases; confirm the new identity check fails on the old manifest.
- [X] T007 [P] [US1] Retarget the disposable installation fixture in `tests/test_graduate_workflow.py` to `src/factory/` after T002. Assert the two exact generated skill names, no legacy directories, the bundled Graduate workflow and the registered Timestamp hook. Before T008, confirm native dev add succeeds and the test fails on the new skill-name expectation, not the source path.

### Implementation

- [X] T008 [P] [US1] Declare `factory` as the ID and retain the display name in `src/factory/extension.yml`; use the approved command namespace, preserve Graduate's resource and point the existing Timestamp hook at its renamed command without aliases (see `data-model.md`: `Extension.id`, `Extension.display_name`, `Command.id`, `Command.public_skill_name`, `Command.resources`, `HookRegistration.event` and `HookRegistration.command_id`).
- [X] T009 [P] [US1] Point the bundled YAML lookup in `src/factory/commands/graduate.md` at the newly generated Graduate skill directory without changing the workflow, consent or resume flow (see `data-model.md`: `InstalledSkill.path` and `Command.resources`).
- [X] T010 [US1] Update the command names, hook reference and source path in `src/factory/README.md` so consumers can find both skills by their public names.
- [X] T011 [US1] Run the focused checks in `tests/test_extension.py`, `tests/test_graduate_workflow.py` and `tests/test_timestamp.py`. Set up a clean consumer with `specs/004-factory-skill-naming/quickstart.md`, then give the tester only the updated `src/factory/README.md` to find and start both skills on the first attempt. Verify unrelated skills remain, Graduate runs its bundled workflow with the usual consent, and direct and automatic Timestamp use UTC without changing explicit, sequential or default numbering. Use a non-UTC local timezone and confirm the Timestamp hook still dispatches in the existing non-skills Copilot layout without extending Graduate support.

## Phase 4: User Story 2 - Reinstall the development copy under the new ID (Priority: P2)

**Goal**: Document the one-time checked dev reinstall and the supported native release procedures
without promising automatic native collision rejection.

**Independent Test**: Replace a legacy dev copy when both target names are free and the old
generated files are unmodified. Repeat with each name occupied separately and with a user-added
file in an old skill directory. On Spec Kit 1.4.8, rehearse a clean native install and same-ID
upgrade plus a conflict at each name for each operation. In every blocked case, verify no native
mutation occurs and the prior skills, files and hook state are unchanged.

### Implementation

- [X] T012 [P] [US2] Update `README.md` and `docs/README.md` for the new source root, invocation names and native release URL commands; link the separate dev reinstall guide. Require checking both destinations and stopping on conflicts or uncertain ownership. For same-ID force-add from a verified versioned ZIP, check that output and settings would not lose user-owned changes, back up prior state and pass the recorded priority. Document the partial-install and cancellation caveats, required output checks and recovery from backup (see `data-model.md`: `Extension.id`, `Extension.version` and `InstalledSkill.owner`).
- [X] T013 [P] [US2] Document the one-time `--dev` procedure in `src/factory/README.md`: check both names and old generated paths before removal, explain how to resolve a conflict without changing user-owned content, and stop if preservation is uncertain. Verify the old ID is gone before adding the new source; verify both replacement skills and the hook, and map both obsolete chat names to their replacements (see `data-model.md`: `Extension.id`, `Command.public_skill_name` and `InstalledSkill.owner`).

### Consumer Validation

- [X] T014 [US2] Rehearse the dev reinstall documented in `src/factory/README.md` with the fixtures in `specs/004-factory-skill-naming/quickstart.md`: success, each target name occupied separately, and a user-added file in an old generated skill directory with both new names free. On success verify only the new Factory ID and invocations remain and unrelated content is unchanged. For each blocked case, verify no native removal or add occurs and the old package, skills, files and working Timestamp hook are unchanged.
- [X] T015 [US2] Build two versioned candidate ZIPs with `.github/scripts/package.sh` and serve them at trusted test URLs without publishing a release. On Spec Kit 1.4.8, use `specs/004-factory-skill-naming/quickstart.md` to rehearse the `README.md` procedures for native release-URL install, same-ID upgrade and cancellation. For both install and upgrade, check each target-name conflict in a separate fixture; also check a user-owned change that upgrade would replace. Verify every conflict stops before native add or force-add and preserves the prior version, files and hook state. On success verify the intended ID and version, both skills, Graduate's resource, user-owned content and the working Timestamp hook.

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T016 Run `python -m unittest discover -s tests` and verify the release packaging path in `.github/workflows/release.yml` with the unchanged asset name, stamped manifest and version-tag checks; review `specs/004-factory-skill-naming/quickstart.md` against the observed consumer results before release.

## Dependencies & Execution Order

### Phase Dependencies

- Setup (`T001`) precedes the shared move (`T002`). `T003` and `T004` can run after `T002`; `T005` follows `T004`.
- US1 starts after the shared phase. `T006` and `T007` can run together and must precede the identity changes in `T008` and `T009`. `T010` follows those changes; `T011` uses the README updated by `T010`.
- US2 documentation can be drafted once the intended package contract is known. Apply `T013` after `T010` to avoid editing the same package README concurrently. Rehearsals `T014` and `T015` require the renamed package and the corresponding docs.
- `T016` follows both stories. Do not mark the feature ready to release on the strength of the US1 demo alone.

### User Story Dependencies

- **US1**: Independent of the dev reinstall; test in a clean project.
- **US2**: Requires the renamed package from US1; test with separate old-ID and same-ID installation fixtures.

### Parallel Opportunities

- After `T002`, update the workflow/Timestamp test paths (`T003`) and packaging path with its fixtures (`T004`) independently.
- In US1, extend static registration checks (`T006`) and native consumer installation checks (`T007`) in parallel; then edit the manifest (`T008`) and Graduate resource lookup (`T009`) independently.
- In US2, edit repository and developer docs (`T012`) and the packaged dev reinstall guide (`T013`) in parallel once the shared package README edit is complete.

## Parallel Example: User Story 1

```text
Task T006: Extend manifest and hook assertions in tests/test_extension.py.
Task T007: Extend the disposable install test in tests/test_graduate_workflow.py.
```

## Parallel Example: User Story 2

```text
Task T012: Document the release procedure in README.md and docs/README.md.
Task T013: Document the old-ID dev reinstall in src/factory/README.md.
```

## Implementation Strategy

### MVP First

Complete setup, the shared package move and US1. Demonstrate both exact skill names, Graduate's
bundled workflow and the automatic UTC hook in a clean disposable consumer.

### Incremental Delivery

Add the dev reinstall and native release documentation and rehearse US2, then run the combined
release and regression checks. Future native automatic collision rejection is not a dependency.

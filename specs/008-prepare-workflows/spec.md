# Feature Specification: Prepare Repository Workflows

**Feature Branch**: `main` (existing checkout)

**Created**: 2026-12-17

**Status**: Completed

**Input**: Add `speckit.factory.prepare` to the Factory extension so maintainers can install and safely refresh the release's bundled GitHub Actions workflows in their repository.

> **Design constraints supplied with the request (for planning):** Keep the command in
> `src/factory/commands/prepare.md` as a thin launcher. It checks for `specify` and `python3` on
> PATH, an initialized Spec Kit project, and the repository root. From that root it runs
> `specify workflow run "<absolute path>" --json` with empty, non-interactive standard input,
> resolving `workflows/prepare.yml` from its own skill folder, never from `.specify/`. It reads
> `.specify/workflows/runs/<run_id>/state.json` and reports the recorded outcome without inspecting
> or changing workflow files. `prepare.yml` uses shell steps only and invokes the sibling
> `prepare.py` via `$SPECKIT_WORKFLOW_DIR`, following Factory Graduate's helper invocation
> pattern. The helper owns every file decision and mutation and emits exactly one JSON outcome
> object; the workflow fails for a nonzero exit or invalid outcome. Register the YAML, helper, and
> bundled workflow templates as Prepare command resources in `extension.yml`, co-locate them in
> the installed skill, and include them in the existing release package. Keep the bundled workflow
> sources in `src/factory/github/workflows/`; `src/factory/github/` mirrors the consumer's `.github/`
> and is reserved for future GitHub artifacts, but Prepare processes only its `workflows/` folder. Store SHA-256 hashes keyed
> by repository-relative path in a project-level manifest outside the installed extension.
>
> **Compatibility reference:** Spec Kit v1.4.8 documents
> [command resources](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/developing.md#L300-L330),
> [local workflow execution](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/cli.md#L22-L69)
> and [persisted run state](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/api.md#L248-L274).
> The [shell step's directory variable](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/shell/__init__.py#L112-L121)
> and [content-hash tracking](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/integrations/manifest.py#L351-L375)
> are references from the tagged implementation. Factory owns the install, upgrade, and retirement policy.

## Clarifications

### Session 2026-12-17

- Q: Which GitHub Actions workflows should the first Prepare release install? → A: No consumer workflows exist yet; bundle `speckit-sync` as the initial placeholder.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Install Factory workflows (Priority: P1)

A maintainer runs Prepare to get the workflows shipped with Factory into an initialized repository without copying them manually or answering prompts.

**Why this priority**: It makes the release's workflow files usable from the same package that delivers the command.

**Independent Test**: Install the release in a separate initialized repository with no bundled workflows present, run Prepare twice, and compare the files and ownership record.

**Acceptance Scenarios**:

1. **Given** a supported project with no workflow destinations present, **When** Prepare runs from its root, **Then** every bundled workflow is installed under `.github/workflows/` with its exact bundled content, recorded as managed, and reported as `installed`. For the initial release, this includes `.github/workflows/speckit-sync.yml`.
2. **Given** the same bundle and the state from that successful install, **When** Prepare runs again, **Then** it reports each workflow as `unchanged` and rewrites neither workflow files nor the ownership record.
3. **Given** a missing command-line prerequisite, an uninitialized project, or execution outside the repository root, **When** Prepare is invoked, **Then** it reports the unmet prerequisite and makes no workflow or ownership changes.

---

### User Story 2 - Upgrade without overwriting local work (Priority: P2)

A maintainer runs Prepare after upgrading Factory and receives new versions of untouched managed files while keeping existing customizations.

**Why this priority**: Maintainers can take upstream workflow updates without losing local edits or transferring ownership of existing files.

**Independent Test**: Seed a project with an untouched managed file, an edited managed file, and a pre-existing unmanaged file. Run Prepare against a replacement bundle and compare each destination and tracking entry.

**Acceptance Scenarios**:

1. **Given** one managed destination matching its last installed content, one locally edited managed destination, and one existing unmanaged destination, **When** a new bundle includes all three paths and changes the untouched workflow, **Then** the same run reports `upgraded`, `skipped-modified`, and `skipped-untracked` respectively, replacing only the untouched managed file and updating only its recorded hash.
2. **Given** a destination exists without an ownership record, **When** its content happens to match the bundle, **Then** Prepare still reports `skipped-untracked` and does not claim ownership.
3. **Given** a previously managed workflow is missing locally but still bundled, **When** Prepare runs, **Then** it reinstalls the file with the current bundled content and reports `installed`.

---

### User Story 3 - See retired workflows and retry failures (Priority: P3)

A maintainer sees which previously managed workflows the release no longer ships and can safely retry a failed run.

**Why this priority**: Upgrades must not remove workflows in use or leave the maintainer guessing which files Prepare owns.

**Independent Test**: Remove a managed workflow from a test bundle, force a write or tracking failure for a different file, and rerun after restoring normal write access.

**Acceptance Scenarios**:

1. **Given** a managed workflow is no longer bundled, **When** Prepare runs, **Then** it reports `retired`, retains its ownership record, and neither deletes an existing destination nor recreates a missing one.
2. **Given** a write fails during a run, **When** the failure is reported and the maintainer retries after resolving it, **Then** the run can complete without losing earlier successful changes or overwriting local edits, and no committed ownership entry represents a write that didn't succeed.
3. **Given** the helper fails or emits a missing or invalid outcome, **When** Prepare reports the result, **Then** it reports failure and does not present the run as successful.

### Edge Cases

- An unreadable or malformed ownership record must fail explicitly before workflow writes rather than be treated as an empty record.
- A directory, link, or other non-regular entry at a workflow path is not a writable workflow. Preserve it as a conflict; paths redirected outside the intended repository locations must not be followed.
- An interruption after a workflow replacement but before its hash is recorded must not turn a Prepare-written file into a permanent conflict on retry or allow unrelated content to be claimed.
- Workflow files at paths neither bundled nor recorded are outside scope and remain untouched.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Factory MUST expose `speckit.factory.prepare` in the release package. Its workflow and helper MUST run without prompts or dependence on a Copilot integration or agent execution.
- **FR-002**: Prepare MUST validate prerequisite tools, project initialization, and repository root before launching its bundled automation. The launcher MUST report the persisted outcome without inspecting or writing target workflows.
- **FR-003**: Prepare MUST install every missing bundled workflow under `.github/workflows/`, preserving the exact bundled content and recording its repository-relative path and last successfully written content fingerprint in project-level ownership state that survives extension upgrades.
- **FR-004**: Prepare MUST update an existing managed workflow only if its current content matches its recorded fingerprint and the bundled content differs. It MUST NOT rewrite matching files when no content change is needed.
- **FR-005**: Prepare MUST leave locally modified managed workflows and pre-existing unmanaged destinations unchanged, preserve their existing ownership state, report each conflict, and continue processing other files.
- **FR-006**: Prepare MUST report previously managed workflows no longer supplied by the bundle as retired, retain their last recorded fingerprints, and leave the destinations alone.
- **FR-007**: Prepare MUST replace workflow files and persisted ownership state atomically at the file level, advance each committed fingerprint only after that file's write succeeds, and preserve enough information for a safe retry if either write fails or the run is interrupted. Failures MUST be explicit.
- **FR-008**: A successful run MUST produce one machine-readable outcome with exactly one entry per bundled or retired path, each with a repository-relative path, an action (`installed`, `upgraded`, `unchanged`, `skipped-modified`, `skipped-untracked`, or `retired`), and a reason. The same bundle, destinations, and ownership state MUST produce identical outcomes and resulting files. An unsuccessful helper invocation or invalid report MUST fail the workflow.
- **FR-009**: Prepare MUST operate locally only. It MUST NOT commit, push, modify GitHub settings, or write outside the target workflows and the required project-local tracking and execution state.
- **FR-010**: Automated tests independent of Copilot MUST cover installation, no-op reruns, upgrades, both skip decisions within an upgrade run, retirement, and safe retry after a failed write or recording step.
- **FR-011**: The initial release MUST bundle one valid placeholder workflow, `speckit-sync.yml`. It MUST be manually triggered only, request no repository permissions, and do no actual synchronization or deployment. Prepare MUST install it without triggering it.

### Key Entities *(include if feature involves data)*

- **Bundled workflow**: A release-owned template identifying a destination and the exact content offered for that destination.
- **Managed workflow record**: A repository-relative path and the fingerprint of the content most recently written successfully at that path. Its lifetime is independent of the installed extension package.
- **Prepare outcome**: An ordered list of per-path actions with reasons, used to explain which files were installed, changed, preserved, or retired.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: One unattended first run in an empty-destination repository installs and records 100% of the bundled workflows; an immediate rerun rewrites zero workflows and no ownership state.
- **SC-002**: In a mixed upgrade, 100% of changed, untouched managed files receive the new content, and 100% of locally edited and pre-existing unmanaged files retain their original bytes; each path is correctly reported in the same run.
- **SC-003**: Retirement deletes or recreates zero workflows and reports every formerly managed path omitted from the new bundle.
- **SC-004**: Runs starting from equivalent inputs produce identical reports and resulting files. A write or recording interruption is detectable and recoverable without losing local edits or recording an unsuccessful write.
- **SC-005**: Installation and refresh require zero user prompts, zero Copilot execution, and zero remote repository changes.

## Assumptions

- Prepare installs only the explicit consumer workflow inventory in the release. There are no existing consumer workflows to migrate, and Factory's development release workflow is not part of that inventory.
- The project owner chooses when to run Prepare; installing or upgrading the Factory extension does not by itself install or refresh repository workflows.
- Ownership means Prepare previously wrote the file, not that Git tracks it. A committed workflow without a Prepare record is still `skipped-untracked`.

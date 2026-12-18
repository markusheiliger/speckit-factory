# Feature Specification: Prepare force overwrite

**Feature Branch**: `015-prepare-force-overwrite`

**Created**: 2026-12-18

**Status**: Draft

## Clarifications

### Session 2026-12-18

- Q: In force mode, how should Prepare handle a file it wrote earlier that you changed so it now exactly matches the current bundled version? → A: Force mode: don't rewrite the file; update the record to the bundled hash and report `unchanged`. Without force: `skipped-modified` with reason `modified`, as today.
- Q: Should the change that `/speckit-factory-prepare` now stops on any argument other than `force` be treated as a breaking change that needs migration guidance? → A: Not breaking in practice; the justification and the migration ("remove the unused argument") are recorded in the spec, and the docs describe only the current rule.

**Input**: User description: "Add an explicit force option to /speckit-factory-prepare that overwrites workflow files written by an earlier Prepare run even when the user has changed them since. Today Prepare protects local changes: a file Prepare wrote earlier (recorded in .specify/factory/prepare/manifest.json) whose content no longer matches its recorded SHA-256 hash is kept and reported as skipped-modified with reason modified. Users need a way to deliberately reset those files to the bundled versions. (Full description: invocation through `/speckit-factory-prepare force` and a matching optional workflow input `force`; only the locally-modified managed case changes; untracked, not-regular and changed-during-run protections stay; a new `overwritten` action; validation accepts it only in force mode; no backup; tests for every classification with and without force on Windows and Linux; documentation updates.)"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reset changed workflows to the bundled versions (Priority: P1)

A project maintainer installed Factory's GitHub Actions workflows with Prepare and later edited one
of them. They now want that file back exactly as Factory ships it. They run
`/speckit-factory-prepare force`; the edited file is replaced with the bundled version, the
replacement is recorded as Prepare's, and the report names the file as overwritten so the maintainer
knows which local changes were discarded.

**Why this priority**: This is the whole purpose of the feature. Today the only way to reset such a
file is to delete it by hand and run Prepare again.

**Independent Test**: In a disposable project, run Prepare, edit an installed workflow, run Prepare
with force, and check that the file matches the bundle, the record matches the new content, and the
report lists the file as `overwritten` with a reason saying its local changes were replaced, and
states that force mode was used.

**Acceptance Scenarios**:

1. **Given** a workflow file that Prepare wrote and the user changed since, **When** the user runs
   Prepare with force, **Then** the file is replaced with the bundled content, its record is updated
   to the new content, and the report lists it as `overwritten` with a reason saying its local
   changes were replaced.
2. **Given** the same changed file, **When** the user runs Prepare without force, **Then** the file
   is kept unchanged and reported as `skipped-modified` with reason `modified`, exactly as today.
3. **Given** a forced overwrite has completed, **When** the user runs Prepare again without force,
   **Then** the file is reported `unchanged` and nothing is written.
4. **Given** several changed managed files, **When** the user runs Prepare with force, **Then**
   every one of them is overwritten and listed individually in the report.

---

### User Story 2 - Force never touches files Prepare does not own (Priority: P1)

A maintainer has their own workflow file at a path that Factory also bundles, or a path that is a
symbolic link or folder. They run Prepare with force to reset Factory's files. Their own files and
special paths stay exactly as they were.

**Why this priority**: Force discards work. It must be limited to files Prepare is known to have
written, or a single command could destroy user-owned workflows or write outside the workflows
folder through a link.

**Independent Test**: In a disposable project, place an untracked file (once with different, once
with identical content), a symbolic link and a folder at bundled paths, run Prepare with force, and
check that none of them changed and none was recorded as Prepare's.

**Acceptance Scenarios**:

1. **Given** a file at a bundled path that Prepare did not write, **When** the user runs Prepare with
   force, **Then** it is kept, reported `skipped-untracked` with reason `untracked`, and not
   recorded, even if its content is identical to the bundle.
2. **Given** a file that appears at a bundled path while Prepare is running, **When** Prepare runs
   with force, **Then** it is kept and reported `skipped-untracked` with reason
   `appeared-during-run`.
3. **Given** a bundled path that is a symbolic link, folder or other non-regular file, **When** the
   user runs Prepare with force, **Then** it is not changed or followed and is reported
   `skipped-modified` with reason `not-regular`.
4. **Given** a managed file that another tool changes between Prepare's decision and its write,
   **When** Prepare runs with force, **Then** that change is kept and the file is reported
   `skipped-modified` with reason `changed-during-run`.
5. **Given** a recorded file that the current release no longer bundles, **When** the user runs
   Prepare with force, **Then** it is neither deleted nor recreated and is reported `retired`.

---

### User Story 3 - Use force from the command or a direct workflow run (Priority: P2)

A maintainer automates Prepare with `specify workflow run` instead of the chat command. They pass the
workflow input `force=true` and get the same result as `/speckit-factory-prepare force`. A typo in
the argument or the input value never runs Prepare in an unexpected mode.

**Why this priority**: The bundled workflow is a supported entry point; both entry points must agree,
and invalid values must fail safely before anything is written.

**Independent Test**: Run the shipped workflow directly with `force=true`, with no `force` input, and
with an invalid value; run the command with `force`, with no argument and with an unknown argument.
Compare the reported outcomes and confirm that the invalid cases wrote nothing.

**Acceptance Scenarios**:

1. **Given** a changed managed file, **When** the shipped workflow is run directly with the input
   `force` set to `true`, **Then** the outcome is the same as running the command with `force`.
2. **Given** the workflow is run without the `force` input or with `force` set to `false`, **Then**
   Prepare behaves exactly as today.
3. **Given** the workflow is run with any other `force` value (for example `True`, `yes`, `1` or an
   empty value), **Then** the run fails before any file or record is touched, and the error names
   the accepted values `true` and `false`. Spec Kit's CLI removes whitespace around an input value
   before Prepare sees it, so ` true` counts as `true`.
4. **Given** the command is invoked with an argument other than `force`, **Then** Prepare stops
   before running anything and reports the valid usage.

---

### User Story 4 - Recover from an interrupted forced overwrite (Priority: P3)

A forced run is interrupted while replacing a file. The maintainer runs Prepare again and ends up
with a consistent result, without losing track of which files Prepare owns.

**Why this priority**: Forced overwrites must not weaken the existing interruption guarantees.

**Independent Test**: Inject an interruption during a forced overwrite, then run Prepare again with
and without force, and check that the files and records are consistent and the final run succeeds.

**Acceptance Scenarios**:

1. **Given** a forced run interrupted after a file was published but before its record was updated,
   **When** Prepare runs again, **Then** the published file is recognized and recorded as today and
   reported `unchanged`.
2. **Given** a forced run interrupted before a file was published, **When** Prepare runs again with
   force, **Then** the file is overwritten and recorded; without force it is reported
   `skipped-modified` as today.

---

### Edge Cases

- A forced run where no managed file was changed reports exactly what a normal run would, plus the
  statement that force mode was used.
- A managed file whose local change happens to equal the current bundle is, in force mode, not
  rewritten: its record is updated to the bundled content and it is reported `unchanged`, not
  `overwritten`. Without force it stays `skipped-modified` with reason `modified`, as today.
- A managed file that is missing is `installed` as today, with or without force.
- A malformed manifest still stops the run before any file is written, with or without force.
- A second Prepare run started while one is running is refused by the existing lock, with or
  without force.
- Report validation fails a run whose report contains `overwritten` when force mode was off.
- Overwritten content cannot be recovered from Prepare; the user must rely on version control.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Prepare MUST accept exactly one optional argument, `force`, that turns on force mode.
  The argument matches only the exact lowercase word `force`, ignoring whitespace around the whole
  input. Without an argument, Prepare MUST behave exactly as it does today.
- **FR-002**: Prepare MUST stop before running anything and report the valid usage when it is
  invoked with any other argument, including other casings (`Force`), flag spellings (`--force`) or
  additional words.
- **FR-003**: The bundled Prepare workflow MUST accept an optional input `force` whose only accepted
  values are exactly `true` (force on) and `false` (force off), compared case-sensitively. Spec
  Kit's CLI removes whitespace around input values before validation; no other trimming or
  normalization applies. An omitted input MUST mean off. Running the workflow directly with `force` set to `true`
  MUST produce the same outcome as the command with `force`; with `false` or omitted, the same
  outcome as the command without an argument.
- **FR-004**: Any other `force` input value, including other spellings or casings (`True`, `yes`,
  `1`) and an explicitly empty value, MUST fail the run before any workflow file or ownership
  record is touched, with an error that names the accepted values `true` and `false`.
- **FR-005**: The `force` argument MUST be treated as the user's explicit confirmation; Prepare MUST
  NOT ask any questions in either mode.
- **FR-006**: In force mode, a file that Prepare recorded as written and that has been changed
  locally since MUST be replaced with the bundled content, and its ownership record MUST be updated
  to the new content. If the changed file already equals the bundled content, it MUST NOT be
  rewritten; only its ownership record is updated, and it is reported `unchanged`.
- **FR-007**: Force mode MUST NOT change the outcome for any other case: files Prepare did not write
  (reasons `untracked` and `appeared-during-run`), non-regular paths (`not-regular`), files changed
  between decision and write (`changed-during-run`), files that already match the bundle
  (`unchanged`), missing files (`installed`), outdated unmodified files (`upgraded`) and files no
  longer bundled (`retired`).
- **FR-008**: Force mode MUST NOT add files that Prepare did not write to its ownership records,
  even when their content matches the bundle.
- **FR-009**: Force mode MUST NOT follow, replace or remove symbolic links, folders or other
  non-regular paths.
- **FR-010**: Atomic writes, the ownership record update after each write, interruption recovery,
  the single-run lock and the stop on a malformed ownership record MUST apply unchanged in force
  mode.
- **FR-011**: Each forced replacement MUST be reported with the action `overwritten` and a reason
  stating that the file had been changed locally and was replaced with the bundled content, and the
  report MUST state whether force mode was used.
- **FR-012**: Report validation MUST accept the action `overwritten` only in a run where force mode
  was on, and MUST fail a run whose report contains it otherwise.
- **FR-013**: Prepare MUST NOT keep a backup of overwritten content. The documentation MUST tell
  users to commit or stash local changes before using force and to review the result with
  `git diff`.
- **FR-014**: Automated tests that need no Copilot MUST cover, with force on and off: every
  classification (installed, including a recorded file that went missing, upgraded, unchanged,
  modified, modified to equal the bundle, untracked, appeared-during-run, not-regular,
  changed-during-run, retired); untracked files (including identical ones) and
  non-regular paths left untouched and unrecorded in force mode; a direct workflow run with
  `force=true`, with `force=false`, without the input, and with invalid values (another casing,
  another spelling and an empty value); an interruption during a forced overwrite, recovery and a
  successful rerun; the ownership records after forced overwrites and a following run without force
  reporting `unchanged`; and report validation rejecting `overwritten` when force was off. They MUST
  run the shipped workflow with the real Spec Kit CLI and pass on Windows and Linux.
- **FR-015**: The Prepare command page (invocation, the per-file decision flowchart with the force
  branch, the results table), the scenario page for adding Factory's GitHub Actions workflows, and
  the Prepare command instructions MUST describe force mode, the `overwritten` action and the
  version-control advice.

### Key Entities

- **Ownership record**: Prepare's existing record of each workflow file it wrote and the content
  hash it wrote. Force mode updates the hash of each overwritten file, and of each changed file that
  already equals the bundle, and adds no other entries.
- **Force mode**: An explicit, per-run choice made through the command argument or the workflow
  input. It is not remembered between runs.
- **File result**: The existing per-file report entry (path, action, reason), extended with the
  action `overwritten`. The report as a whole additionally states whether force mode was used.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A maintainer can reset every changed Prepare-managed workflow to the bundled version
  with one command, and a following normal run reports all of them `unchanged`.
- **SC-002**: In 100% of tested force runs, files Prepare did not write and non-regular paths are
  byte-for-byte unchanged and absent from the ownership records.
- **SC-003**: Every file whose local changes were discarded appears in the report as `overwritten`;
  no forced replacement is reported under any other action.
- **SC-004**: Without force, every tested scenario produces the same files, records and per-file
  results as before this feature; the only report difference is the statement that force mode was
  off.
- **SC-005**: Every invalid argument or input value is refused before any file or record changes.
- **SC-006**: All force-related automated tests pass on both Windows and Linux.

## Assumptions

- Force mode is per run and is not stored; each run without the argument behaves normally.
- Version control is the user's backup; Prepare's guidance points to commit or stash before force
  and `git diff` afterwards.
- The workflow input accepts only the two exact values `true` and `false` (case-sensitive) so that a
  typo can never silently select a mode; Spec Kit's CLI strips surrounding whitespace first. The command argument, after surrounding whitespace in the chat input is
  ignored, must be exactly `force` (lowercase); `Force`, `--force` or any other text is an unknown
  argument (FR-002).
- The behavior established by spec 008 (Prepare workflows) stays in force except for the changes
  described here, including that the command's arguments were previously ignored: an unknown
  argument now stops Prepare instead.
- Stopping on unknown arguments is not a breaking change in practice: the previous command
  explicitly ignored every argument, so no existing usage depended on one. Migration guidance: remove
  the unused argument. User documentation describes only the current rule; no version-history note
  is added to it.
- Manual verification in a disposable consumer project follows the existing Prepare quickstart
  practice; no Copilot is needed because Prepare has no agent steps.

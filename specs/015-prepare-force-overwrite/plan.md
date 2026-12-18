# Implementation Plan: Prepare force overwrite

**Branch**: `015-prepare-force-overwrite` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/015-prepare-force-overwrite/spec.md`

## Summary

Add force mode to `/speckit-factory-prepare`. With force on, Prepare replaces workflow files it wrote
earlier that the user has changed since. Every other protection stays as it is.

The design changes three existing pieces and adds no new component:

- **Workflow** (`workflows/prepare.yml`): declares an optional string input `force` with
  `enum: ["true", "false"]` and default `"false"`. Spec Kit v1.4.8 therefore rejects every other
  value before a run exists.
- **Helper** (`workflows/prepare.py`): receives the value through `PREPARE_FORCE`, validates it
  again, and adds one branch to its decision: a changed managed file is published over the
  user's version (new action `overwritten`) or, if it already equals the bundle, re-recorded
  without a write.
- **Report**: gains a top-level `force` flag. The `validate` step checks it against the input and
  accepts `overwritten` only when force was on.
- **Command**: maps the argument `force` to `--input force=true` and refuses any other argument.

## Technical Context

**Language/Version**: Python 3 standard library (helper and tests); Spec Kit workflow YAML schema
1.0; Markdown command and docs.

**Primary Dependencies**: Spec Kit CLI 1.4.8 or later (`specify workflow run`, workflow inputs with
`enum`). No new dependencies.

**Storage**: Unchanged files: `.specify/factory/prepare/manifest.json` (ownership records),
`pending.json` (in-flight publication) and `prepare.lock`. No schema change to either JSON file.

**Testing**: `unittest` in `tests/test_prepare.py` (helper runs and real Spec Kit workflow runs) and
`tests/test_extension.py` (workflow structure, command instructions). No Copilot.

**Target Platform**: Consumer projects on Windows and Linux (macOS best effort).

**Project Type**: Spec Kit extension (command + bundled workflow + helper script).

**Performance Goals**: N/A. Prepare handles a handful of small files; force adds no extra passes.

**Constraints**:
- Force must not weaken atomic publication, interruption recovery, the lock or the link and folder
  protections.
- Invalid inputs must be refused before any write.
- The helper must stay standard-library only.

**Scale/Scope**:
- One new input, one new action, one new report field and one new decision branch.
- Updates to the command file, two docs pages and the tests.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Assessment |
|---|---|
| I. Spec-Driven Development | Pass. Spec 015 is clarified. Planning changed two requirements, and the spec was updated to match. Spec Kit's CLI strips whitespace around input values (FR-003, FR-004, US3). Forced replacements get their own reason text instead of `modified`, because that text says the file was left unchanged (FR-011, US1). |
| II. Extension Over Modification | Pass. Uses the documented workflow `inputs` with `enum` and step `env`; no Spec Kit file is touched. Force only affects files recorded as Prepare's; user-owned files stay protected (FR-007–FR-009). |
| III. Reuse Before Reinvention | Pass. Value validation is delegated to Spec Kit's input `enum` ([research R1](research.md#r1-input-type-and-validation)); the helper keeps a second check for direct helper runs only. Reuses the existing publish, recovery and lock code. |
| IV. Deterministic and Recoverable Execution | Pass. Inputs, outputs and failures are defined in [contracts](contracts/). Forced publication uses the existing pending record, so recovery is unchanged (R4). Invalid values fail before any state exists. |
| V. Portability and Isolation | Pass. No new platform-specific code. Workflow-run tests stop relying on a working `python3` on Windows (R7). |
| VI. Quality by Design | Pass. Every classification is tested with force on and off, including two race cases that were untested before (R6). Results are recorded for Windows and Linux in [quickstart.md](quickstart.md). |
| VII. Compatibility and Versioning | Pass. The command used to ignore arguments and now refuses unknown ones. That is not breaking in practice: no existing usage depended on an argument, the migration is "remove the unused argument", and the justification is recorded in the spec (Clarifications, Assumptions). The workflow input is additive with an unchanged default, and the report gains a field. Workflow version 0.1.0 → 0.2.0. The release version still comes from tags. |
| VIII. Simplicity and Maintainability | Pass. No new modules or abstractions. Docs keep one authoritative description: the Prepare command page. |

**Documentation impact assessment** (Development Workflow and Quality Gates):

| File | Impact |
|---|---|
| `docs/commands/prepare.md` | Invocation with `force`, the force branch in the per-file decision flowchart, the `overwritten` row in the results table, the backup advice, the force flag in the report. |
| `docs/scenarios/github-actions-workflows.md` | A short "Reset changed workflows" section linking to the command page. |
| `src/factory/commands/prepare.md` | Argument handling, the `--input force=true` launch, reporting of `overwritten` and force mode. |
| `docs/README.md`, `docs/install.md`, `README.md`, `CONTRIBUTING.md` | No change: none describes Prepare's arguments or results. |

## Project Structure

### Documentation (this feature)

```text
specs/015-prepare-force-overwrite/
├── plan.md              # This file
├── research.md          # Phase 0 decisions R1–R7
├── data-model.md        # Force mode, decision table, report shape
├── quickstart.md        # Validation guide and recorded results
├── contracts/
│   ├── prepare-command.md    # /speckit-factory-prepare arguments and reporting
│   └── prepare-workflow.md   # prepare.yml input, helper env, report and validation
└── tasks.md             # Created by /speckit-tasks
```

### Source Code (repository root)

```text
src/factory/
├── commands/prepare.md          # argument parsing, force launch, reporting
└── workflows/
    ├── prepare.yml              # input force (enum), PREPARE_FORCE env, version 0.2.0
    └── prepare.py               # PREPARE_FORCE, overwritten branch, report force flag, validation

tests/
├── test_prepare.py              # force matrix, race faults, recovery, workflow runs with inputs
└── test_extension.py            # PrepareManifestTests input/env shape; PrepareInstructionTests phrases

docs/
├── commands/prepare.md
└── scenarios/github-actions-workflows.md
```

**Structure Decision**: Extend the existing Prepare files in place. No new files under `src/factory/`,
so `extension.yml` and its resource list stay unchanged.

## Complexity Tracking

No constitution violations to justify.

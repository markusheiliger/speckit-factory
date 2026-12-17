# Implementation Plan: Prepare Repository Workflows

**Branch**: `008-prepare-workflows` (Spec Kit feature context; checkout `main`) | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/008-prepare-workflows/spec.md`

## Summary

Ship one manual-only GitHub Actions placeholder, `speckit-sync.yml`, and a thin Prepare command that launches its skill-local Spec Kit workflow. The shell workflow delegates all local decisions and writes to a Python helper and fails unless that helper produces a valid report. Ownership stays in the consumer repository; atomic writes and a one-file recovery record preserve customized and unmanaged workflows even when a run is interrupted.

## Technical Context

**Language/Version**: Python 3 standard library and YAML; no increase to Factory's declared Spec Kit floor (`>=1.4.8`).

**Primary Dependencies**: Spec Kit CLI, `python3`, and an initialized Git repository. The shell workflow does not use or require Copilot. The command launcher is available where the active Spec Kit integration generates command skills with resources.

**Storage**: `<root>/.github/workflows/` and `<root>/.specify/factory/prepare/`; Spec Kit owns its existing `.specify/workflows/runs/` state. The local filesystem must support atomic rename and same-directory hard links. Fail explicitly where safe publication is not supported.

**Testing**: Standard-library `unittest` with disposable repos and failure injection; existing extension and packaging checks; actual Spec Kit v1.4.8 shell workflow run in an independent consumer.

**Target Platform**: Windows and POSIX, including paths containing spaces. The shell command passes its location through the environment and lets Python resolve sibling paths.

**Project Type**: Factory extension command and bundled workflow; no new service or runner.

**Performance Goals**: Inspect only bundled, recorded, or pending paths; at most one pending file publication. A normal no-op rerun writes no workflow or ownership record.

**Constraints**: Local only; no prompts, agent steps, Git writes, GitHub requests, or edits outside the intended project locations. Fail closed on malformed state or unsafe paths. Serialize Prepare writers; external tools must not edit the same paths while Prepare is running.

**Scale/Scope**: One template in the first release. One sorted result per bundled or retired path; no recursive destination discovery or adoption of existing files.

## Constitution Check

| Principle | Gate and design result |
|---|---|
| I. Spec-driven development | All proposed behavior traces to FR-001–FR-011; no sync implementation or changes to Graduate's behavior. |
| II. Extension over modification | Use the `factory` namespace, existing command-resource registration, and the stock local workflow runner. Do not patch Spec Kit. |
| III. Reuse before reinvention | Reuse Graduate's launch pattern and the upstream hash-tracking concept. The integration manifest owns different artifacts and has no recoverable in-place upgrade contract for consumer workflows; Prepare owns only its per-path decisions and recovery. |
| IV. Deterministic and recoverable | Ordered results, atomic file publication, a single pending operation, explicit failures, and retry cases defined in the data model. |
| V. Portability and isolation | Runtime ships inside `src/factory/`. Project state is separate from the installed extension. Platform differences are limited to file locking and validation of capabilities. |
| VI. Quality by design | Cover helper branches and recovery without Copilot, test command registration and release archives, and verify an independent consumer through the real workflow runner. |
| VII. Compatibility and versioning | Keep Spec Kit v1.4.8 baseline and existing release process; document the outcome schema, manifest version, and supported skill layout. |
| VIII. Simplicity and maintainability | One command, one workflow, one helper, and one template. A single recovery record avoids batch transactions or separate runtime components. |

**Pre-research gate**: Pass; no constitutional exceptions required.  
**Post-design gate**: Pass for the design. Consumer and release validation remain implementation gates, not results of planning.

## Project Structure

### Documentation (this feature)

```text
specs/008-prepare-workflows/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/prepare.md
└── tasks.md              # Future /speckit-tasks output
```

### Source Code (repository root)

```text
src/factory/
├── extension.yml                      # Prepare command and explicit resources
├── commands/prepare.md                # Preflight, single launch, report
├── workflows/                         # Spec Kit workflows and their helpers only
│   ├── prepare.yml                    # Shell-only apply and outcome validation
│   └── prepare.py                     # Local installer and report validator
├── github/                            # Mirrors the consumer's .github/
│   └── workflows/                     # Copied to consumer .github/workflows/
│       └── speckit-sync.yml           # Packaged inactive placeholder
└── README.md                          # Consumer command, storage, and recovery

README.md                              # Discoverability and install verification
tests/
├── test_prepare.py                    # Ownership, failure, and real-run scenarios
├── test_extension.py                  # Registration and workflow structure
└── test_release_scripts.py            # Release archive includes all resources
```

**Structure Decision**: Use Graduate's extension layout, with Prepare's resources scoped to its own resource list. Store GitHub Actions sources in `src/factory/github/workflows/`, one file per destination name under the consumer's `.github/workflows/`. `src/factory/github/` mirrors the consumer's `.github/` so later features can add other GitHub artifacts there; this feature processes only `github/workflows/`. Do not put sources in `workflows/`, which holds Spec Kit workflows, or at the extension root's `templates/`, which Spec Kit reserves for template resolution. Because resources preserve extension-relative paths, the installed skill contains `workflows/` and `github/workflows/` side by side. The helper locates sources at `$SPECKIT_WORKFLOW_DIR/../github/workflows/`. See [research](research.md#source-location-for-github-actions-workflows). Keep the existing recursive package builder and add assertions for its contents rather than modifying the release pipeline. No workflow definition is added to Factory's development `.github/workflows/`.

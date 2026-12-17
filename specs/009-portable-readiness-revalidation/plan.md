# Implementation Plan: Portable Freshness and Readiness Revalidation

**Branch**: `009-portable-readiness-revalidation` (Spec Kit feature context; Git checkout remains `main`) | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/009-portable-readiness-revalidation/spec.md`

## Summary

Extend Factory Status rather than replacing it. The existing Plan and Tasks hooks continue to
link evidence to a verified generation attempt. Publish that evidence in a versioned,
project-relative format with normalized text fingerprints. A supported Factory upgrade
automatically converts legacy records only when their original binding and fingerprint values
can be verified. Explicit revalidation uses the same freshness evaluator and Status editor,
plus a shared dependency gate that also protects standalone Analyze, Graduate, and Converge.
The bare command remains a read-only report for the selected feature.

## Technical Context

**Language/Version**: Python 3.11+ standard library; existing shell and PowerShell authoring support.

**Primary Dependencies**: Spec Kit v1.4.8 compatibility baseline; no new runtime packages.
Copilot exercises the generated skill and native hook handoff; the direct revalidation runner
needs no coding agent, GitHub service, or Git executable.

**Storage**: Version-controlled `.specify/factory/freshness-v2/` evidence and optional
`.specify/factory/spec-locations.json`. Existing `spec.md` Status values and declared dependencies
are the only lifecycle state. No readiness receipt, database, or saved revalidation run.

**Testing**: Extend existing status and manifest `unittest` cases; add an isolated installed
consumer harness and run it on Windows and Linux with LF and CRLF checkout fixtures.

**Target Platform**: Windows and POSIX supported by the existing extension; terminal and CI.

**Project Type**: Packaged Spec Kit extension with a local command and automation interface.

**Performance Goals**: Index the configured scope once per run and evaluate each candidate's
local freshness once in the normal case; traverse the indexed graph rather than rescan the
repository per dependency. No new timed service-level target.

**Constraints**: No network, commits, analysis, prompting, or artifact publication in report or
revalidate mode. Change only the recognized Status value for a confirmed revalidation demotion.
Never follow a write target outside the project or treat an I/O failure as known absence.
Validate the project and scope configuration before writes; report inspection failures within a
valid scope as incomplete. Count authored task rows through the shared task reader, excluding
examples and preserving uncertainty for unreadable task inventories.

**Scale/Scope**: One initialized Spec Kit project and its configured spec locations per run.
Validate portable evidence, lifecycle parity, multi-level propagation, conflicting edits, and
recovery; do not build GitHub Actions consumers.

## Constitution Check

| Principle | Pre-design gate |
|---|---|
| I. Spec-Driven Development | Pass: requirements, four resolved decisions, and independently verifiable scenarios are in the spec. |
| II. Extension Over Modification | Pass: preserve the native hooks and package namespace; no patches to Spec Kit core or generated native skills. |
| III. Reuse Before Reinvention | Pass: keep the current Status helper, evaluator, generation receipt, storage safety checks, and native installer. Factory owns only its evidence, dependency policy, and upgrade handoff. |
| IV. Deterministic and Recoverable Execution | Pass: define ordered outcomes, atomic per-file replacement, explicit uncertainty, and safe retry after incomplete runs. |
| V. Portability and Isolation | Pass: runtime resources ship from `src/factory/`; evidence needs no checkout-local metadata or GitHub integration. |
| VI. Quality by Design | Pass: include packaged-project and fresh-checkout tests distinct from implementation unit tests. |
| VII. Compatibility and Versioning | Pass: preserve bare behavior and hook registration; specify versioned evidence, upgrade and output contracts, and legacy fallback diagnostics. |
| VIII. Simplicity and Maintainability | Pass: one public Status command, one evaluator, and one shared dependency policy; no new schema framework or background service. |

### Post-design verification

The [data model](data-model.md) and [command contract](contracts/status-revalidation.md) keep all
new state project-local and describe exactly when a mutation is allowed. The
[upgrade contract](contracts/upgrade.md) keeps the native install boundary and declares partial
failure instead of promising transactional install. The [quickstart](quickstart.md) covers
the required independent-consumer and cross-platform checks. No constitutional exceptions.

The analysis follow-up makes the fail-closed boundaries explicit: verifiable activation
before migration, verifiable task inventory before deciding that no work remains, and
partial results only within a trustworthy project scope. A successful empty run requires
verified absence of Ready specs. Unreadable specs or unverified Status values make the
run `incomplete` (exit 1), even when no Ready candidate can be identified.

## Project Structure

### Documentation (this feature)

```text
specs/009-portable-readiness-revalidation/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    ├── status-revalidation.md
    └── upgrade.md
```

### Source Code (repository root)

```text
src/factory/
├── extension.yml               # Existing Status command and packaged script declaration
├── commands/status.md          # Preserve bare report and hook handoffs; document revalidate
├── scripts/status.py           # Shared freshness, dependency decisions and Status mutation
├── scripts/upgrade.py          # Native upgrade handoff, automatic v1 conversion and recovery
└── README.md                   # Consumer configuration, results and migration
tests/
├── test_status.py              # Evidence, lifecycle and failure regressions
├── test_status_hooks.py        # Generated command and unchanged hook registration
└── test_status_consumer.py     # Independent installed projects and fresh checkouts
README.md                       # Supported upgrade entry point and preflight
docs/README.md                  # Developer validation and compatibility guidance
```

**Structure Decision**: Use one existing extension package. Expose a direct invocation of
the installed Status helper for automations and let the existing skill invoke it. Keep
upgrade-only orchestration in a separate executable so neither reporting nor revalidation
can accidentally install or migrate anything.

## Implementation Sequence

1. Make input/output reporting and evidence publication use the v2 identity and fingerprints.
   Preserve the raw final-save check and the v1 validator to support conversion.
2. Wire conversion into the supported upgrade entry point. Back up or preserve v1 records,
   verify the installed target, effective Status invocation, and hook routing before
   publishing v2, and never replace usable v2 evidence with historical data. Document the
   version-controlled file layout and incomplete-upgrade recovery.
3. Validate and index the configured project scope with explicit discovery gaps, parse
   dependencies, and add one dependency gate for all existing Ready-setting paths. Reuse
   the same graph rules in revalidation.
4. Implement deterministic evaluation and propagation. Re-read applicable guard inputs before
   a demotion and call the existing guarded Status writer. Treat only a confirmed on-disk
   Draft as grounds for propagating a Draft change; preserve unrelated results on failures.
   Share the task inventory with existing lifecycle readers so examples do not decide readiness.
5. Document and exercise both entry points, the packaged upgrade, and the consumer matrix.
   Keep `/speckit-tasks` and implementation separate from this plan.

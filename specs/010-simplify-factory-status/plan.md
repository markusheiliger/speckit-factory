# Implementation Plan: Simplify Factory Status

**Branch**: `main` (existing checkout; Spec Kit feature identifier `010-simplify-factory-status`) | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: [Feature 010](spec.md), building on [feature 009](../009-portable-readiness-revalidation/spec.md).

## Summary

Make `/speckit-factory-status [spec-id ...]` validate and safely correct only the
requested specs, falling back to the selected feature when no IDs are supplied.
Replace the old whole-project operation with targeted evaluation over the existing
spec index, freshness evidence, readiness checks, and guarded Status writer. Leave
the hook and Graduate lifecycle behavior intact. Retire both old public modes
and 009's supported direct runner and result schema.

## Technical Context

**Language/Version**: Existing Python 3 standard-library runtime and Markdown command.

**Primary Dependencies**: Spec Kit v1.4.8 compatibility baseline; no new dependencies.

**Storage**: Existing `spec.md`, `plan.md`, `tasks.md`, portable freshness evidence,
and optional Factory discovery configuration. Only targeted `spec.md` Status values can change.

**Testing**: Extend existing `unittest` suites and record Windows and Linux independent
consumer results using [quickstart.md](quickstart.md).

**Target Platform**: Windows and Linux; macOS best effort.

**Project Type**: Packaged Spec Kit extension.

**Performance Goals**: Inspect readiness only for Ready targets and needed prerequisites,
reuse observations within the invocation, and avoid writes on settled repeats. No new latency SLA.

**Constraints**: No Spec Kit core patch, new public command, evidence migration or publication,
analysis, artifact generation, prompts, Git operations, or remote operations in the Status path.
Private helper output is not a consumer interface.

**Scale/Scope**: One selected feature or one or more exact IDs in configured project locations;
the existing index may inspect metadata beyond the requested set, but the result and write sets
are bounded by the request.

## Constitution Check

| Principle | Pre-design and post-design result |
|---|---|
| I. Spec-driven | Pass. Design and validation scenarios trace to FR-001–FR-008 and SC-001–SC-004. |
| II. Extension over modification | Pass. Keep Factory's registered command and hooks; use native feature resolution, with no core changes. |
| III. Reuse before reinvention | Pass. Reuse 009's index, evaluator and Status writer. New target policies belong in Factory, not a second readiness engine. |
| IV. Deterministic and recoverable | Pass. Separate target order from decision order, guard writes with evaluated inputs, report failures and continue independent work. |
| V. Portability and isolation | Pass. Keep runtime resources packaged and reuse portable IDs, evidence and path checks. |
| VI. Quality | Pass for design. Implementation must record Windows/Linux consumer validation and pass relevant suites and the full repository suite before merge. |
| VII. Compatibility and versioning | Pass. Explicitly document removed command modes, runner and schema, and treat their removal as breaking under the release process. |
| VIII. Simplicity | Pass. No new evidence, configuration, dispatcher framework, command registration or shared infrastructure. |

## Project Structure

### Documentation (this feature)

```text
specs/010-simplify-factory-status/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/status.md
└── quickstart.md
```

### Source Code (repository root)

```text
README.md
docs/README.md
src/factory/
├── README.md
├── extension.yml
├── commands/status.md
└── scripts/
    ├── status.py
    └── upgrade.py
tests/
├── test_status.py
├── test_status_hooks.py
├── test_status_consumer.py
├── test_status_upgrade.py
└── test_extension.py
```

**Structure Decision**: Keep dispatch guidance in the existing command and decisions in its
packaged helper. Keep the existing upgrade verification anchor if it remains accurate; otherwise
update the verifier and its tests together, without relaxing rendered-skill identity or body checks.
Do not edit historical feature 009 artifacts.

## Phase 0: Research

[Research decisions](research.md) resolve the integration, readiness and compatibility choices.

## Phase 1: Design

1. Separate user invocation and actual hook context in `commands/status.md`. Resolve selection
   through the native paths-only helper only for a bare invocation. Send exact target data as a
   private JSON payload, not shell-interpolated IDs or fabricated hook context.
2. Refactor the 009 revalidation entry point around a requested target set and reuse index,
   task, evidence and dependency logic. Evaluate reachable Ready prerequisites without writing
   any unnamed spec. Keep confirmed unnamed failures, unverified prerequisites, and failed
   writes to named prerequisites distinct. A named prerequisite influences its dependents as
   Draft only after a confirmed write; use the existing propagation safeguards.
3. Before correction, verify the target snapshot and observations relevant to the decision
   (including readiness inputs for a confirmed unnamed failure and relevant dependency
   resolution). Do not use an unrelated target's changed files to veto independent decisions.
   Use the existing guarded update: no replacement when drift is detected, and only an
   actual successful write counts as `corrected`. Present one result per distinct relative ID
   in first occurrence order.
4. Remove obsolete helper CLI routing for `report` and project-wide `revalidate`, the public
   result schema, and public documentation of those modes. Keep evaluator functions used
   internally, the lifecycle/evidence modes, and Factory upgrades and evidence migration.
5. Apply the [public contract](contracts/status.md) and [decision model](data-model.md).
   Update existing tests and installed-consumer coverage; use the [quickstart](quickstart.md)
   for acceptance and platform evidence. Task decomposition belongs to `/speckit-tasks`.

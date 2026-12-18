# Implementation Plan: Unified Spec Status Evaluation

**Branch**: `main` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Spec 011, building on [009](../009-portable-readiness-revalidation/spec.md) and
[010](../010-simplify-factory-status/spec.md).

## Summary

Replace Factory's event-driven lifecycle and Ready-only revalidation with one repository-state
evaluator. The public Status command and command-completion paths share it. Publish verified
generation and Analyze evidence before evaluation, never publish evidence from a failed run,
and keep Graduate's captured phase result unchanged. Converge only requests evaluation.

Evaluate observed standalone failures and failures seen by Factory-owned launchers before
the child reaches its after-hook. Unmanaged exits that Factory cannot observe are outside
the guarantee. The [Spec Kit v1.4.8 Analyze template's after-hook section](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L224-L228)
follows reporting; it is not a process-exit handler.

## Technical Context

**Language/Version**: Python 3 standard library and Markdown command instructions.

**Primary Dependencies**: Spec Kit v1.4.8 compatibility baseline; no new dependencies.

**Storage**: Status in `spec.md`; portable Plan, Tasks, and Analyze evidence under the existing
`.specify/factory/freshness-v2/` layout. Use the same Status-excluding `spec.md` fingerprint
for R2, R4, and R6 while retaining existing baseline readers.

**Testing**: Existing `unittest` suites and isolated Windows/Linux consumer runs.

**Target Platform**: Windows and Linux; macOS best effort.

**Project Type**: Packaged Spec Kit extension.

**Performance Goals**: Build the discovery index once per invocation; reuse verified snapshots
until affected by a correction; writes are zero on an unchanged rerun (SC-005).

**Constraints**: No Spec Kit core patch; no Factory execution or evidence in this repository.
Status cannot regenerate artifacts, run Analyze, prompt, or perform Git or remote operations.

**Scale/Scope**: Read within Factory discovery scope. Write only requested targets and
dependents reached after a confirmed correction, never an unnamed prerequisite solely
because it was read. Guard writes per evaluated spec; an inconclusive write does not
undo an earlier confirmed correction to another spec.

## Constitution Check

| Principle | Before design | After design |
|---|---|---|
| I. Spec-driven | FR-001–FR-015 and SC-001–SC-006 define the scope. | Contract, data model, and quickstart cover the verdicts, evidence, and output boundaries. |
| II. Extension over modification | Use registered hooks and Factory-owned orchestration. | No core modification; native hook delivery limits are explicit. |
| III. Reuse before reinvention | Reuse discovery, freshness, receipts, and guarded writes. | One evaluator for all entry points; retain 010 targeting. |
| IV. Deterministic and recoverable | Repository state alone determines the verdict. | Verified evidence gates publication; original failures and confirmed corrections survive subsequent evaluation failures. |
| V. Portability and isolation | Use portable identities and stay within the distributed extension. | No dependency on this checkout; validate in disposable projects. |
| VI. Quality | Require a rule matrix and Windows/Linux acceptance. | Include failure, capture, Converge, cascade, and no-write regression cases. |
| VII. Compatibility and versioning | Dependency syntax and Status semantics are breaking. | Document migration and release under the repository's breaking-change policy. |
| VIII. Simplicity | Remove separate lifecycle verdicts. | Keep one evidence protocol and one scanner for the existing excluded Markdown regions. |

## Project Structure

| Location | Responsibility |
|---|---|
| `src/factory/scripts/status.py` | Evaluation, dependency graph, evidence validation and guarded writes |
| `src/factory/commands/status.md`, `src/factory/extension.yml`, `src/factory/scripts/upgrade.py` | Public command, hook registration/instructions and upgrade reconciliation |
| `src/factory/commands/graduate.md`, `src/factory/workflows/phase.py` | Phase completion and failure handling without changing the captured result |
| `src/factory/README.md`, `README.md`, `specs/010-simplify-factory-status/spec.md` | Migration guidance and conversion of the existing dependency declaration without changing author-set Status |
| `tests/test_status*.py`, `tests/test_graduate_phase.py`, `tests/test_graduate_workflow.py`, `tests/test_extension.py` | Rule, hook, capture, installation and upgrade regression coverage |

The evaluator replaces 010's readiness semantics, not its public command and targeting
contract. Use the existing targeting code; do not introduce a second evaluator or carry
forward retired modes.

## Phase 0: Research

See [research.md](research.md) for rule ordering, evidence handling, and Spec Kit v1.4.8
integration constraints. No specification clarifications remain open.

## Phase 1: Design

- [Data model](data-model.md): task inventory, evidence, dependency edges and evaluation results.
- [Status contract](contracts/status.md): evaluation order, hook behavior and migration.
- [Quickstart](quickstart.md): automated and isolated consumer validation.

**Evaluation boundary**: P1 precedes P2 and FR-004a. Only specs that reach R1–R9 can
fail for missing readiness evidence (FR-015), and only evaluations that reach R7
diagnose malformed dependency declarations (SC-006). P1 and guarded-write failures
are separate from inconclusive readiness rules (FR-007).

Generate `tasks.md` separately with `/speckit-tasks`.

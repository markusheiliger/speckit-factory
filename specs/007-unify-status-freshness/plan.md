# Implementation Plan: Unified Status Updates and Artifact Freshness

**Branch**: `main` | **Resolved feature**: `007-unify-status-freshness` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/007-unify-status-freshness/spec.md`.

## Summary

Replace the four lifecycle skills with one `speckit.factory.status` command. Keep the existing
seven after-hooks and Graduate's finalization, with the same transition rules and success
requirements. Add a read-only freshness report to the same skill. Factory records a baseline
only when one native Plan or Tasks attempt can show which input bytes it used and which output
bytes it saved. The spec fingerprint ignores only the value of the designated Status field,
so neither reporting nor a status-only edit needs to touch `plan.md` or `tasks.md`.

## Technical Context

**Language/Version**: Python 3.11+ for deterministic helpers; Markdown skill and YAML manifest.
**Primary Dependencies**: Spec Kit 1.4.8+ with Copilot skills; Python standard library. No new runtime dependencies.
**Storage**: One versioned JSON baseline per artifact in local Factory state under `.specify/factory/freshness/`; the attempt and measured I/O stay in the invocation context until verification.
**Testing**: `unittest` discovery, existing Factory manifest and Graduate checks, and genuine native command runs in isolated Copilot consumer projects.
**Target Platform**: Windows and POSIX projects supported by the existing Factory install.
**Project Type**: Spec Kit extension; no core modifications or external service.
**Performance Goals**: Check one feature on demand with bounded work proportional to its tracked input and artifact bytes; no whole-repo scan, Git-history walk, or background work.
**Constraints**: No freshness gate on native commands, no writes from report mode, no timestamp inference, no regeneration or touch of downstream artifacts on Status changes, and no new status transitions.
**Scale/Scope**: `plan.md` and `tasks.md` per selected feature. Evidence is local to the checkout; older artifacts without a verifiable record remain unknown.

## Constitution Check

*Pre-research gate: pass.* The specification defines testable lifecycle and freshness behavior.
Planning is limited to extension-owned code and supported hooks; feasibility of the evidence capture
and safe install migration is the subject of [research.md](research.md).

| Principle | Post-design check |
|---|---|
| I. Spec-Driven Development | FR-001 through FR-008 map to the implementation outline and the validation scenarios. No new lifecycle state or regeneration requirement. |
| II. Extension Over Modification | Only Factory's manifest, skills, helper and runtime state change. Native Plan, Tasks, Analyze, and Implement are not patched or gated. |
| III. Reuse Before Reinvention | Use native commands and their supported hook points. Upstream has no verified artifact freshness contract in v1.4.8; Factory adds only the missing evidence and reporting. |
| IV. Deterministic and Recoverable Execution | Factory measures the input and output buffers, matches them to the same attempt and confirmed normal save, and atomically records only verified results. Insufficient evidence leaves the prior baseline intact. |
| V. Portability and Isolation | Runtime code stays in `src/factory/`; consumer state is local and does not depend on this repo's specs or developer tooling. |
| VI. Quality by Design | Reuse the test harness and add regressions for both status edit paths, mixed edits, mixed freshness, ambiguous generation, and fresh install/upgrade. Validate actual hooks separately from fixture runs. |
| VII. Compatibility and Versioning | The former command names are removed, not silently redirected. Supply migration instructions and account for the breaking interface at release; leave the source version placeholder and release machinery unchanged. |
| VIII. Simplicity and Maintainability | One skill and one shared lifecycle/freshness helper boundary. No database, generic dependency graph, replacement authoring workflow, or metadata embedded in user artifacts. |

No constitutional exception is required.

## Design and Implementation Outline

1. **Unify lifecycle routing (FR-001, FR-002, FR-006).** Register `speckit.factory.status`
   and replace `status-draft`, `status-analyze`, `status-implement`, and `status-converge`. Keep
   the seven existing mandatory hooks and their event-specific descriptions. When invoked by a
   hook, use the actual preceding command, resolved feature, and confirmed outcome; don't infer
   an event or target from arbitrary arguments. Centralize deterministic transition rules in
   the Python helper; retain the existing safe byte replacement and informative no-ops.
   Graduate hands its final outcome to `status` outside captured native command output, and its
   standalone-vs-intermediate analysis distinction is unchanged.
2. **Measure and verify a single generation attempt (FR-003 through FR-005, FR-008).**
   - The `before_plan` and `before_tasks` hooks invoke the same `status` skill automatically
     (`optional: false`). The pre-hook opens an attempt for the current operation before native
     setup. It writes no files and changes no Status. Bind the attempt to the feature directory
     returned by that operation's native setup, before measuring any inputs.
   - For its normal context loads, the agent uses the tracked input buffers delivered and
     fingerprinted by the private Factory helper, including any content supplied to delegates.
     Incomplete reads, unmeasured tracked data used in generation, or truncated context
     invalidate the evidence.
   - The helper hashes the exact final output buffer **before** the agent saves it through the
     normal native write. The agent passes the successful result of that write, for the matching
     attempt and target, to the after-hook. A digest calculated from the output path only after
     saving is not evidence of what the attempt wrote.
   - The after-hook checks the attempt, measured inputs, expected output digest, and confirmed
     final save against the current files. Only a match can publish a baseline. This rejects an
     input consumed as B and restored to A before completion, or an output replaced before the
     hook. Without complete evidence, explain the skip and keep the prior record. Native
     authoring and valid Draft transitions continue independently. A Graduate continuation
     starts a new attempt; no receipt or diagnostic prose is appended to captured phase JSON.
3. **Report without repairing (FR-003 through FR-005, FR-008).** Bare `status` uses read-only
   feature resolution and evaluates each artifact independently with [the data model](data-model.md).
   A plan baseline compares the spec and constitution; a tasks baseline also compares the plan
   and the persisted optional design inputs declared by Tasks. Keep the report scoped to those
   direct, tracked file inputs, not semantic analysis or a guarantee about the invocation
   environment. No report or status-only update creates state, touches an artifact, or refreshes
   an old record. An artifact edited independently of verified generation is unknown unless
   current bytes still match its recorded baseline.
4. **Migrate and validate (FR-007, SC-001 through SC-005).** Update extension and install docs; explain
   the migration from the four names, the local state and unknown results, and what
   omitted agent hooks mean. Refresh registered Factory installations through supported install
   operations after verifying ownership. Prove the manifest, packaging, registration, and lifecycle
   behavior in development and a separate consumer project using [quickstart.md](quickstart.md),
   including a hook-driven Draft-to-Ready transition with fresh plan and stale tasks.

## Project Structure

### Documentation (this feature)

```text
specs/007-unify-status-freshness/
  spec.md
  plan.md
  research.md
  data-model.md
  contracts/status.md
  quickstart.md
  tasks.md                     # Refresh via /speckit-tasks after this design revision
```

### Source Code (repository root)

```text
src/factory/
  extension.yml               # One status command; existing after-hooks and evidence pre-hooks
  commands/status.md          # New skill, replacing the four status-* command templates
  commands/graduate.md        # Retargets finalization; retains captured-output contract
  scripts/status.py           # Shared lifecycle, status-field handling and evidence/report logic
  README.md                   # Skill usage, compatibility and diagnostics
tests/
  test_status.py              # Status and fingerprint behavior
  test_status_hooks.py        # Caller contracts and registered hooks
  test_extension.py           # Package/manifest registration
  test_graduate_workflow.py    # Install and workflow regression checks
README.md                     # Consumer install and upgrade checks
docs/README.md                # Development install/check guidance
.gitignore                    # Ignore Factory's local freshness records in this repo
```

**Structure Decision**: Extend the existing single `factory` extension and test suite. Keep
installed copies under `.specify/extensions/` and generated skills out of source edits; they
are managed by Spec Kit.

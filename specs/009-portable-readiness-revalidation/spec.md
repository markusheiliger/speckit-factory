# Feature Specification: Portable Freshness and Readiness Revalidation

**Feature Branch**: `009-portable-readiness-revalidation`

**Created**: 2026-12-17

**Status**: Completed

**Input**: User description: "Make Factory's existing freshness evaluation portable across repository checkouts, machines, operating systems and CI environments, and extend the existing Factory Status command to support explicit readiness revalidation."

## Clarifications

### Session 2026-12-17

- Q: If a prerequisite is still marked Ready but Factory cannot verify it, how should revalidation report the specs that depend on it? → A: Keep dependents Ready and report them as inconclusive unless they have a separate confirmed violation.
- Q: Which spec directories should revalidation scan when a project keeps some feature specs outside the default `specs/` folder? → A: Cover the default folder and custom in-project locations; use version-controlled Factory configuration to include the latter.
- Q: When should Factory convert existing freshness records into portable evidence? → A: Automatically as part of the Factory upgrade, without a separate migration request.
- Q: How should a spec identify another spec that it depends on? → A: Require the full project-relative spec directory; do not resolve short names or numbers.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Trust freshness in any checkout (Priority: P1)

As a contributor or CI operator, I want evidence recorded during authoring to travel with the
project, so I can tell whether a plan and task list are current without repeating authoring.

**Why this priority**: Revalidation cannot be trusted if equivalent checkouts disagree on freshness.

**Independent Test**: Record verified evidence in an independent consumer project and check out the
same revision into a different location on another supported operating system. Compare the bare
Status reports with different checkout line endings, then change a requirement in one checkout.

**Acceptance Scenarios**:

1. **Given** version-controlled evidence for a fresh plan and stale task list, **When** another
   checkout uses a different path, machine, operating system, or line endings, **Then** it reports
   the same two states without copying local metadata or rerunning authoring.
2. **Given** verified evidence, **When** a contributor edits only the designated Status value,
   **Then** each artifact keeps its previous freshness state; a substantive input edit still
   makes the affected artifact stale, with or without a concurrent Status change.
3. **Given** a legacy record, **When** a contributor follows Factory's supported upgrade
   procedure, **Then** it automatically migrates verifiable evidence without a separate request
   or artifact regeneration. Missing, damaged, or unverifiable evidence
   cannot establish freshness, and the diagnostic explains how to recover.

---

### User Story 2 - Revalidate all Ready specs in one run (Priority: P1)

As a maintainer, I want an explicit local revalidation command, so I can stop treating
known-invalid specs as Ready without rerunning analysis or answering prompts.

**Why this priority**: A Ready label can outlive the artifacts and dependencies that justified it.

**Independent Test**: Run `/speckit-factory-status revalidate` in a project containing a valid
Ready spec, Ready specs with stale or missing artifacts or no unchecked tasks, and a chain of
Ready dependents. Include an unrelated Draft and Completed spec.

**Acceptance Scenarios**:

1. **Given** a Ready spec with fresh artifacts, at least one unchecked task, and valid
   dependencies, **When** revalidation runs, **Then** it remains Ready without a file write.
2. **Given** a Ready spec with a stale or missing required artifact, no unchecked tasks, or a
   missing, ambiguous, cyclic, or Draft dependency, **When** revalidation confirms the
   violation, **Then** it changes only that spec's Status to Draft and reports why.
3. **Given** a chain of Ready dependents, **When** the prerequisite changes to Draft during
   revalidation, **Then** all affected Ready dependents change to Draft in the same run,
   regardless of discovery order. Specs that did not start Ready are not changed.
4. **Given** a lifecycle operation that would otherwise set Ready, **When** a required
   dependency fails the same rule, **Then** the operation cannot set or leave the spec Ready
   on the basis of that outcome and reports the dependency blocker.
5. **Given** a project with a Ready spec in a configured custom location and an unrelated
   example outside the scan scope, **When** revalidation runs from a fresh checkout with no
   active feature, **Then** it evaluates the custom spec but leaves the example alone.

---

### User Story 3 - Act on results and recover safely (Priority: P2)

As a workflow author, I want a stable result that distinguishes confirmed changes from deferred
decisions and failed writes, so automation can act only on verified outcomes and people know
what to fix.

**Why this priority**: Guessing at readiness during an operational failure can corrupt the
recorded state or cause consumers to act on a change that never occurred.

**Independent Test**: Introduce an inconclusive evidence record and a simulated write failure in
separate Ready specs alongside a separately invalid spec. Run revalidation twice, fix the
failures, then run it again and inspect both outputs.

**Acceptance Scenarios**:

1. **Given** a Ready spec with unknown freshness or an evaluation error and no independently
   confirmed violation, **When** revalidation runs, **Then** it leaves Status unchanged and
   identifies the blocker and corrective action. Otherwise valid Ready dependents are
   reported as inconclusive without a Status change. Independent specs still receive outcomes.
2. **Given** a confirmed violation whose Status update fails, **When** revalidation reports the
   outcome, **Then** the failure is distinguishable from a successful change; no dependent
   is changed solely because of an unconfirmed Draft write. A subsequent run can apply
   outstanding changes after the failure is fixed.
3. **Given** the same starting project state, **When** automation runs revalidation in different
   checkouts, **Then** it receives the same machine-readable outcomes and ordering. A repeat
   after successful demotions does not repeat those updates.

### Edge Cases

- An absent artifact is missing; an existing artifact with no trustworthy evidence is unknown.
  Evidence for one artifact does not decide the other's state.
- Explicit absence of a dependency differs from an inability to read or enumerate the specs
  needed to resolve it. The latter is inconclusive, not proof that the dependency is missing.
- A self-reference is a cycle. If a directory reference still has more than one candidate,
  such as a case collision across supported filesystems, it must not be resolved by discovery
  order or the host filesystem's case rules.
- A concurrent edit or a failed write must not overwrite newer spec content or be reported
  as a change made by revalidation.
- No Ready specs is a successful empty result, not a feature-selection failure.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Factory MUST store verified freshness evidence in project files intended for
  version control. Equivalent checkouts MUST produce the same per-artifact result regardless
  of location, machine, supported operating system, CI environment, or LF versus CRLF line
  endings in tracked text. Substantive changes MUST remain detectable.
- **FR-002**: Factory MUST build on the [existing freshness and lifecycle behavior](../007-unify-status-freshness/spec.md).
  It MUST reuse the freshness evaluator and lifecycle logic, not introduce a parallel
  evaluator or separate readiness receipt. Plan and task freshness MUST remain independently
  distinguishable as fresh, stale, missing, or unknown. A change limited to the designated
  Status value MUST NOT invalidate evidence or modify downstream artifacts.
- **FR-003**: Factory's documented upgrade procedure MUST automatically migrate freshness
  records without requiring a separate migration request and MUST preserve only evidence the
  legacy records can substantiate. It MUST NOT certify an artifact from the current files
  alone, infer freshness from timestamps, or turn unverifiable legacy evidence into a fresh
  result. Migration MUST be safe to repeat, leave usable evidence recoverable on failure,
  and report outcomes without committing changes. Diagnostics MUST explain how to obtain
  verified evidence when migration cannot establish it.
- **FR-004**: With no arguments, `/speckit-factory-status` MUST retain the existing read-only
  selected-feature report, including reasons for unknown results and changed input identifiers
  when known. It MUST NOT migrate records, run project-wide revalidation, or change Status.
- **FR-005**: `/speckit-factory-status revalidate` MUST evaluate every spec marked Ready at the
  start of the run under the default `specs/` directory and any additional in-project locations
  declared in version-controlled Factory configuration. Discovery and dependency resolution MUST
  use this same scope, without relying on the active feature or scanning outside the configured
  locations. Revalidation MUST NOT prompt, rerun analysis, regenerate artifacts, or publish new
  freshness evidence. A spec can pass only with fresh required plan and tasks artifacts, at
  least one unchecked task, and all required spec dependencies verified as valid.
- **FR-006**: Factory MUST provide a documented way to declare required spec dependencies and
  apply the same dependency rule to revalidation and every lifecycle operation that can set
  Ready, including standalone Analyze, Graduate finalization, and Converge. Declarations MUST
  use the full project-relative spec directory; Factory MUST NOT infer a target from a short
  name, number, or current feature selection. Required
  dependencies, including transitive ones, MUST resolve uniquely, be acyclic, and have a
  verified Status of Ready or Completed. A definite dependency violation MUST block promotion
  and change an affected already-Ready spec to Draft when the operation evaluates readiness.
  An inconclusive dependency check MUST block promotion without demoting the spec on that basis.
- **FR-007**: Revalidation MUST change only the designated Status value to Draft for each Ready
  spec with a confirmed violation. A confirmed Draft change MUST propagate through Ready
  dependents in the same execution. Revalidation MUST NOT promote any spec or alter
  non-Ready specs.
- **FR-008**: If evaluation is inconclusive or encounters an operational error and no
  independent violation can be established, Factory MUST report why and leave that spec's
  recorded Status unchanged. Revalidation MUST also report the readiness of each affected
  Ready dependent as inconclusive without changing its Status unless it has an independent
  confirmed violation. Factory MUST distinguish unsuccessful writes from completed changes,
  preserve newer content when an edit conflict is detected, and continue evaluating independent
  specs when possible.
- **FR-009**: Factory MUST document a versioned, machine-readable result consumable by other
  Spec Kit workflows and external automation. It MUST identify each evaluated spec by a
  portable project-relative identifier, include its outcome and stable reason identifiers,
  use deterministic ordering, and distinguish retained Ready, changed to Draft, inconclusive,
  and operational failure. It MUST also report empty runs and run-level failures explicitly.
  Human-readable diagnostics MUST explain what to fix or inspect without requiring consumers
  to parse prose.
- **FR-010**: Revalidation MUST work locally and in CI without GitHub Actions, GitHub credentials,
  or network access. The command MUST NOT stage, commit, push, create issues, or perform remote
  repository operations. Consumers own those actions and decide how to act on the result.

### Key Entities *(include if feature involves data)*

- **Freshness evidence**: A verified project record that relates one artifact to the inputs
  used to generate it. Its validity does not depend on a particular checkout.
- **Required spec dependency**: A declared relationship to another spec identified by its full
  project-relative directory, which must be satisfied for Ready status.
- **Revalidation result**: The portable per-run record of evaluated specs, confirmed changes,
  and unresolved conditions, distinct from authoring evidence.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In at least two independent consumer projects and fresh checkouts on Windows and
  at least one other supported operating system, all four freshness states agree for equivalent
  project contents. Repeat with LF and CRLF, and verify that a status-only edit changes zero
  freshness outcomes while a substantive edit invalidates the affected evidence.
- **SC-002**: In automatic upgrade tests covering verifiable, absent, malformed, and unmatchable
  legacy records, 100% of verifiable current records survive upgrade without a separate migration
  request and zero unverified artifacts are reported fresh as a result of migration. Repeating
  the upgrade migration makes no duplicate changes.
- **SC-003**: One unattended run changes all Ready specs with confirmed violations to Draft,
  including a chain spanning at least three specs, and changes no unaffected or non-Ready specs.
  Each existing Ready-setting lifecycle path rejects missing, ambiguous, cyclic, and Draft
  dependencies.
- **SC-004**: Consumers can distinguish every documented outcome without parsing human-facing
  text. Equivalent runs produce the same machine-readable results across checkouts. Repeated
  execution makes zero redundant Status writes, and recovery after restored reads or writes
  completes the previously blocked work.
- **SC-005**: A standalone offline consumer run completes with zero prompts, analysis reruns,
  or remote operations. Invoking the bare command still reports just the selected feature and
  produces zero file changes.

## Assumptions

- Ready continues to mean there is implementation work to do: at least one unchecked task
  must remain. Revalidation does not infer Completed from the absence of work.
- Specs without declared required dependencies have no dependency gate. Existing standalone
  Analyze, Graduate, and Converge eligibility rules are otherwise unchanged; revalidation
  does not replace authoring or analysis.
- A confirmed violation can justify demotion even if a separate check is inconclusive.
  Unknown evidence by itself is not a violation.
- This is a Factory extension behavior change on the Spec Kit v1.4.8 compatibility baseline.
  It does not change native Spec Kit command behavior or consumer automation.
- [Spec Kit v1.4.8 supports a per-feature directory override](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/specify.md#outline).
  Its [tagged feature resolver](https://github.com/github/spec-kit/blob/v1.4.8/scripts/powershell/common.ps1)
  resolves a single active feature. The additional scan locations are Factory configuration,
  not a native Spec Kit registry.

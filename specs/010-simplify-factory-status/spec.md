# Feature Specification: Simplify Factory Status

**Feature Branch**: `main`

**Created**: 2026-12-17

**Status**: Completed

**Depends on**:

- [009-portable-readiness-revalidation](../009-portable-readiness-revalidation/spec.md)

**Input**: Make Factory Status validate and correct the recorded status of named specs or the selected feature. Remove the public `revalidate` argument and standalone freshness report. Keep evidence recording and lifecycle updates internal to Spec Kit hooks.

## Clarifications

### Session 2026-12-17

- Q: If an unnamed prerequisite is still marked Ready but Factory finds stale artifacts, what should Status do to the named spec that depends on it? → A: Correct the named Ready spec to Draft when the prerequisite's readiness failure is confirmed; leave the unnamed prerequisite untouched.
- Q: Should scripts and CI be able to run the new targeted Status check without invoking a Spec Kit agent? → A: No. Support the Spec Kit command only, with no public direct runner or machine-readable result contract.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Check the selected feature (Priority: P1)

As a contributor, I want one command to check my current feature and fix a confirmed invalid
status, so I can trust the status without choosing between reporting and revalidation.

**Why this priority**: The default command should act on the feature the contributor is working on.

**Independent Test**: Select a Ready spec with stale tasks and invoke `/speckit-factory-status` without arguments.

**Acceptance Scenarios**:

1. **Given** a selected Ready spec with a confirmed blocker, **When** Status runs without IDs,
   **Then** it changes only the Status field in that spec to Draft and reports `corrected` with the reason.
2. **Given** a selected Ready spec meeting the readiness rules, **When** Status runs without IDs,
   **Then** it reports `unchanged` and does not rewrite the spec.
3. **Given** no resolvable selected feature, **When** Status runs without IDs,
   **Then** it explains how to select or name a feature and makes no changes.

---

### User Story 2 - Check specific specs together (Priority: P1)

As a maintainer, I want to name the specs I intend to check, so a single run can correct
those specs without changing unrelated work.

**Why this priority**: A batch must stay within the maintainer's requested write scope.

**Independent Test**: Name a valid Ready spec, an invalid Ready spec, and a Ready spec with unverifiable evidence; leave another invalid Ready spec unnamed.

**Acceptance Scenarios**:

1. **Given** those four specs, **When** the first three are named, **Then** the three results
   are `unchanged`, `corrected` with reasons, and `inconclusive` with a diagnostic, respectively.
   The unnamed spec is not rewritten or listed, and the active feature selection does not change.
2. **Given** named Ready specs that depend on each other, **When** a prerequisite is successfully
   corrected to Draft, **Then** its named Ready dependents are corrected in the same run regardless
   of input order. A failed prerequisite write alone cannot cause a dependent correction.
3. **Given** a named Ready spec that depends on an unnamed prerequisite still marked Ready
   with stale artifacts, **When** Factory confirms the prerequisite's readiness failure,
   **Then** it corrects the named spec to Draft, reports the dependency blocker, and neither
   changes the unnamed prerequisite nor returns a separate result for it.

---

### User Story 3 - Keep hook operations separate (Priority: P2)

As a contributor, I want Status to have one public behavior while Spec Kit keeps managing
evidence and lifecycle transitions during authoring and implementation.

**Why this priority**: Internal operations should not be mistaken for public Status options.

**Independent Test**: Try the removed argument and internal operation names as direct arguments,
then exercise the corresponding registered hooks in their normal contexts.

**Acceptance Scenarios**:

1. **Given** a direct invocation using `revalidate` or an internal operation name as an argument,
   **When** Status processes it, **Then** it does not dispatch that operation and shows the supported usage.
2. **Given** a verified Spec Kit hook or an existing workflow lifecycle callback, **When** it
   records evidence or updates lifecycle status, **Then** its existing behavior and safeguards still apply.
3. **Given** automation that used the direct runner from 009, **When** its owner consults the
   migration guidance, **Then** it identifies the Spec Kit command as the sole supported entry
   point and explains that neither the former direct runner nor its structured result is supported.

### Edge Cases

- Unknown, ambiguous, or unreadable IDs yield one `inconclusive` result per distinct unresolved
  ID without blocking independent valid targets. Repeating an ID does not repeat the result or write.
- Missing artifacts and unknown freshness are distinct. Unknown evidence alone does not justify
  a correction, but a separate confirmed violation still can.
- An unverified unnamed prerequisite makes its named Ready dependent inconclusive unless a
  separate confirmed violation applies.
- Draft and Completed specs are reported `unchanged` when their recorded status is verified;
  Status does not promote Draft or reopen Completed. Missing or unreadable status is inconclusive.
- A failed write or concurrent edit is `inconclusive` with an actionable diagnostic, never
  `corrected`. A repeat after a successful correction reports `unchanged` without rewriting.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Factory MUST expose `/speckit-factory-status [spec-id ...]` as one public operation:
  validate and, when warranted, correct recorded status. Explicit IDs MUST be used instead of the
  selected feature, without changing that selection. With no IDs it MUST use the selected feature
  or report a selection failure without guessing.
- **FR-002**: Explicit IDs MUST use the canonical project-relative feature directory identities
  and configured discovery scope from [009](../009-portable-readiness-revalidation/spec.md).
  Factory MUST NOT guess IDs from short names or numbers or fall back to a project-wide run.
- **FR-003**: Factory MUST use 009's existing artifact, portable evidence, unchecked-task,
  and dependency rules for readiness decisions, including distinctions between definite blockers
  and inconclusive evidence. A confirmed readiness failure in an unnamed Ready prerequisite
  MUST block the readiness of a named dependent without requiring a write to the prerequisite.
  Factory MUST NOT rewrite unnamed prerequisites. For named prerequisites, confirmed
  corrections MUST propagate to named Ready dependents under 009's safeguards.
- **FR-004**: Factory MUST correct a confirmed invalid Ready status to Draft only by changing
  the designated Status value in the targeted `spec.md`. It MUST NOT overwrite a concurrent
  edit, rewrite an unchanged spec, or perform lifecycle promotions from a public invocation.
- **FR-005**: Factory MUST return exactly one result per distinct requested target, in first
  occurrence order: `unchanged`, `corrected` with confirmed reasons, or `inconclusive` with an
  actionable explanation. Unresolvable targets and failed writes MUST NOT be reported as
  corrected. Failures limited to one target MUST NOT prevent independent results.
- **FR-006**: Factory MUST remove the public `revalidate` argument and the standalone freshness
  report. The public invocation MUST NOT run analysis, regenerate artifacts, publish or migrate
  evidence, prompt, or perform Git or remote operations.
- **FR-007**: Evidence recording operations (`begin`, `read`, `measure`) and lifecycle updates
  MUST remain available only in their verified Spec Kit hook or existing internal workflow
  callback contexts. Direct user arguments MUST NOT select those operations or an arbitrary status.
- **FR-008**: Factory MUST document the breaking change, supported IDs and results, and how
  users and automation should migrate from the removed public modes. The Spec Kit command MUST
  be the sole supported public entry point for targeted validation. Factory MUST retire 009's
  public direct runner and its versioned machine-readable result contract, with no replacement
  direct runner or guaranteed output for scripts to parse. Migration guidance MUST make clear
  there is no implicit all-spec scan or standalone freshness report.

### Key Entities *(include if feature involves data)*

- **Target spec**: A selected feature or explicitly named project-relative feature directory
  whose recorded Status is subject to validation.
- **Status result**: One target's outcome, with confirmed correction reasons or an actionable
  explanation when the decision or write could not be verified.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In representative selected-feature and multi-spec runs, each distinct target receives
  exactly one result, and zero untargeted specs are changed.
- **SC-002**: In cases covering fresh, stale, missing, and unknown evidence and valid, invalid,
  and unverifiable dependencies, all targeted Ready specs follow the 009 readiness rules and
  the confirmed-blocker rule for unnamed Ready prerequisites.
- **SC-003**: No failed write is reported as a correction, and rerunning after successful
  corrections applies zero additional writes when nothing else has changed.
- **SC-004**: All direct invocations of removed or internal modes are rejected as modes, while
  existing hook-driven evidence and lifecycle scenarios continue to produce their expected outcomes.

## Assumptions

- This feature preserves the readiness criteria, portable evidence format, and lifecycle
  rules established by [009 Portable Freshness and Readiness Revalidation](../009-portable-readiness-revalidation/spec.md).
  Targeted validation can act on confirmed blockers in unnamed prerequisites without first
  changing their recorded status.
- The first-occurrence result order is for presentation; readiness decisions do not depend on
  argument order.

# Feature Specification: Spec Status Lifecycle

**Feature Branch**: `main`

**Created**: 2026-12-16

**Status**: Completed

**Input**: User description: "Maintain the Status field in spec.md automatically. Define a lifecycle of states (see example below) and advance the field after the corresponding Spec Kit command succeeds, using extension hooks without modifying Spec Kit core. Draft: whenever a spec is not ready to be implemented. Ready: once Spec Kit recommends running implementation, the spec is in Ready state. Completed: implementation succeeded and all tasks processed (caution: converge can push the spec back into Ready state if new tasks are appended)."

## Clarifications

### Session 2026-12-16

- Q: When analysis finds high-severity issues but no critical ones and work remains open, when should the spec say Ready? → A: Standalone analysis sets Ready; Graduate stays Draft until both high and critical findings clear.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See when a spec is ready to implement (Priority: P1)

As a contributor in the Factory repository or a consumer project, I want a spec's Status to change
from Draft to Ready as soon as Spec Kit's next recommended step is implementation, so I can tell
from the spec alone which features are ready to build.

**Why this priority**: Today every spec stays Draft forever, so the field carries no information.
Distinguishing "still being specified" from "ready to build" is the most common question a
contributor or reviewer asks about a spec.

**Independent Test**: Run the same disposable feature through specification, task generation and
analysis in the Factory repository with its local development installation and in an independent
consumer with Factory installed. Verify Draft after specification and task generation, then Ready
only when analysis recommends implementation. Repeat through Graduate in both environments.

**Acceptance Scenarios**:

1. **Given** a newly specified feature, **When** specification succeeds, **Then** its Status is
   Draft.
2. **Given** a Draft feature, **When** clarification, planning, or task generation succeeds,
   **Then** its Status remains Draft, because none of these steps recommends implementation.
3. **Given** a Draft feature with at least one open task, **When** standalone analysis succeeds
   and reports no critical issues, **Then** its Status becomes Ready even if high findings remain.
4. **Given** a Draft or Ready feature, **When** consistency analysis reports critical issues that
   Spec Kit says must be resolved before implementation, **Then** its Status is Draft and stays
   Draft until a later analysis recommends implementation.
5. **Given** a Ready or Completed feature, **When** clarification, planning, or task generation
   succeeds, **Then** its Status returns to Draft until a new analysis recommends implementation,
   because the earlier recommendation no longer covers the changed artifacts.
6. **Given** Graduate has generated open tasks, **When** its analysis finds high or critical
   issues, **Then** Status stays Draft through remediation and if Graduate ends not ready.
   **When** Graduate subsequently reports ready with open tasks, **Then** Status becomes Ready.
7. **Given** equivalent command outcomes in both installations, **When** the agent executes
   Factory's mandatory hooks, **Then** both produce the same Status without a separate preset
   or a repository-only implementation.

---

### User Story 2 - See when a spec is fully implemented (Priority: P2)

As a contributor or reviewer, I want a spec's Status to become Completed when implementation has
processed every task, and to drop back to Ready if convergence finds more work, so the field
reflects whether the codebase currently satisfies the spec.

**Why this priority**: Completed is only meaningful once Ready works, but it lets reviewers find
finished features without opening the task list.

**Independent Test**: Implement a Ready feature until all tasks are done and confirm the spec reads
Completed. Then have convergence append tasks and confirm Ready. A second convergence without
new tasks leaves Ready unchanged. Implement the remaining work and confirm Completed.

**Acceptance Scenarios**:

1. **Given** a Ready feature, **When** implementation succeeds and every task is complete,
   **Then** its Status becomes Completed.
2. **Given** a Ready feature, **When** implementation ends with any task still open, **Then** its
   Status remains Ready.
3. **Given** a Completed feature, **When** convergence appends new tasks, **Then** its Status
   becomes Ready.
4. **Given** a Completed feature, **When** convergence finds nothing remaining, **Then** its Status
   remains Completed.

---

### User Story 3 - Keep status changes safe and predictable (Priority: P3)

As a contributor, I want status updates to touch only the Status value and to leave my spec
unchanged whenever the outcome is uncertain, so automation never damages a spec or reports a
state it cannot justify.

**Why this priority**: A wrong or destructive update would erode trust in the field, but the
behavior only matters once Stories 1 and 2 produce updates.

**Independent Test**: Run each lifecycle command against specs with a missing Status line, a custom
Status value, and a failed command, and compare the spec before and after.

**Acceptance Scenarios**:

1. **Given** any status change, **When** it is applied, **Then** only the Status value changes and
   the rest of the spec is byte-for-byte identical.
2. **Given** a command that fails or is cancelled, **When** it ends, **Then** the Status is unchanged.
3. **Given** a spec with no Status line, or with a value outside Draft, Ready, and Completed,
   **When** a lifecycle command succeeds, **Then** the spec is left unchanged and the contributor is
   told why the status was not updated.

### Edge Cases

- The status already matches the target state: the spec is left unchanged, so repeated runs make
  no edits.
- A command succeeds but the active feature cannot be determined: no spec is changed, and the
  contributor is told no status was updated.
- An agent omits a mandatory hook: Factory makes no update. The previous value may be stale;
  record the missing hook as incomplete validation, not as a successful transition.
- Specs that already exist when Factory is installed or upgraded keep their current Status until
  their next lifecycle command succeeds; there is no bulk rewrite.
- A contributor sets the Status by hand to another of the three recognized values: the next
  successful lifecycle command applies the rules above from that value, without requiring the
  manual change to be reverted. Other hand-set values follow FR-007.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Factory MUST recognize exactly three Status values: Draft (not ready to implement),
  Ready (Spec Kit has recommended implementation for the current artifacts), and Completed
  (implementation has processed every task).
- **FR-002**: When the agent executes Factory's mandatory after-command hook and the successful
  outcome and active spec are verifiable, Factory MUST apply FR-003 without a manual status edit
  or confirmation. A hook that runs MUST report the change, an already matching value, or the
  reason for skipping the update.
- **FR-003**: Status transitions MUST follow these rules after each successful command:

  | Command | Resulting Status |
  |---------|------------------|
  | Specify | Draft |
  | Clarify, plan, or task generation | Draft |
  | Standalone analyze | Draft for critical findings; Ready with no critical findings and at least one open task, even with high findings; otherwise unchanged |
  | Analyze within Graduate (`after_analyze`) | Draft while high or critical findings block readiness; otherwise unchanged until Graduate completes successfully |
  | Graduate completion | Ready when the final result is ready, no high or critical findings remain, and at least one task is open; Draft for a successful not-ready result; otherwise unchanged |
  | Implement | Completed if every task is complete; otherwise unchanged |
  | Converge | Ready if it appends tasks, because it then recommends implementation; unchanged if it reports convergence |

- **FR-004**: Factory MUST set Ready only after a successful command that recommends
  implementation: an analysis meeting the applicable readiness rule in FR-003, including
  Graduate's completed final readiness outcome, or a convergence that appends tasks. Task
  generation or regeneration MUST NOT set Ready, even when it produces open tasks.
- **FR-005**: Factory MUST NOT change the Status when the triggering command fails, is cancelled,
  or its outcome cannot be determined.
- **FR-006**: A status update MUST change only the Status value and MUST preserve all other spec
  content, including formatting and line endings.
- **FR-007**: When the spec has no Status line or holds an unrecognized value, Factory MUST leave
  the spec unchanged and tell the contributor why.
- **FR-008**: Status updates MUST rely only on supported Spec Kit extension mechanisms and MUST NOT
  modify Spec Kit core files or behavior.
- **FR-009**: Factory documentation MUST describe the three states, the transition rules, and how a
  contributor can tell whether an update was applied, including the risk of stale status when
  an agent omits a hook.
- **FR-010**: The Factory development repository MUST use its own extension through a local
  development installation. It and independent consumer projects MUST use the same lifecycle
  hooks and rules, without duplicate lifecycle logic, a separate preset, or a consumer dependency
  on Factory's development environment.

### Key Entities

- **Spec status**: The Status value recorded in a feature's spec; one of Draft, Ready, or Completed.
- **Lifecycle command**: A Spec Kit command whose success can change the status (specify, clarify,
  plan, tasks, analyze, implement, converge), together with whether it succeeded and what it found.
- **Task progress**: Whether the feature's task list exists and how many of its tasks remain open.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Complete the full lifecycle (specify through converge) in both the Factory development
  repository and a separate consumer. Record execution of every expected hook and verify 100% of
  resulting states match FR-003 without manual edits. A missing hook makes the run incomplete.
- **SC-002**: Comparing each spec immediately before and after the hook in both walkthroughs,
  0 changes appear outside the Status value. Exclude the native command's own edits.
- **SC-003**: In failure, cancellation, missing-Status, and unrecognized-value exercises, 100% of
  specs receive no status edit. Every invoked hook that skips an update explains why.
- **SC-004**: A reviewer can identify which features are ready to build and which are complete from
  the Status field alone, without opening task lists, for every valid feature whose latest
  transition was verified and applied by the agent-run hook.
- **SC-005**: In both environments, verify that high-only findings with open tasks produce Ready
  in standalone analysis but Draft in Graduate, including at its remediation limit. Verify
  Graduate reaches Ready with open tasks after all high and critical findings clear.
- **SC-006**: In each environment, omit a mandatory hook in a controlled exercise where the
  Status would change. Verify the previous value is preserved and the run is recorded as incomplete.

## Assumptions

- "Spec Kit recommends running implementation" means the outcome of a Spec Kit step that recommends
  implementation. Standalone analysis uses the critical threshold; Factory's Graduate workflow
  also blocks on high findings. Convergence that appends
  tasks recommends implementing them. Task generation offers both analysis and implementation as
  next steps without recommending either, so it does not establish readiness.
- Automatic updates depend on the agent running Spec Kit's mandatory extension hooks after each
  command, as it already does for Factory's existing hook. A contributor whose agent skips hooks
  keeps the previous Status.
- Only the three states are in scope; custom or additional states, status history, and syncing
  status to issues or project boards are out of scope.
- Status changes are made to the working copy only; committing them remains the contributor's
  choice.
- The feature targets Factory's documented Spec Kit compatibility baseline and must work in any
  consumer project that installs Factory.
# Feature Specification: Unified Status Updates and Artifact Freshness

**Feature Branch**: `main`

**Created**: 2026-12-16

**Status**: Completed

**Input**: User description: "Unify Spec Kit status updates behind one command named `status`, and treat status-only edits to `spec.md` as metadata changes that do not make downstream artifacts stale."

## Clarifications

### Session 2026-12-16

- Q: Which tool should tell contributors whether their plan and task list are up to date? → A: Factory's `status` command reports freshness for each artifact on request, without editing files or blocking native commands.
- Q: What should `status` report for an existing plan or task list when it cannot verify whether that file reflects the current spec? → A: Report unknown for that file and explain why, without guessing from file dates or changing the result for other artifacts.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Keep downstream work valid when only status changes (Priority: P1)

As a contributor, I want to update a feature's status without changing whether its plan and
tasks are current, so I neither redo valid work nor mistake outdated work for current work.

**Why this priority**: A lifecycle update should not create rework or hide already stale artifacts.

**Independent Test**: Use `status` to report the freshness of an existing plan and task list.
Compare the report, file contents, and modification times before and after a status-only edit,
both by hand and through a hook. Run each test with both artifacts fresh and again with a fresh
plan and stale tasks.

**Acceptance Scenarios**:

1. **Given** a fresh `plan.md` and `tasks.md`, **When** a lifecycle hook changes only the
   designated Status value in `spec.md`, **Then** both artifacts remain fresh and neither
   file is rewritten, touched, or regenerated.
2. **Given** a fresh plan and a stale task list, **When** a contributor changes only the designated
   Status value, **Then** the plan stays fresh and the task list stays stale, with neither file changed.
3. **Given** an existing plan and task list, **When** a contributor requests a freshness report
   through `status`, **Then** the report shows freshness separately for each file and makes no edits.
4. **Given** an existing artifact whose freshness cannot be verified and another whose freshness
   can be verified, **When** a contributor requests the report, **Then** it shows unknown with a
   reason for the first artifact and the verified result for the second.

---

### User Story 2 - Preserve stale warnings when requirements change (Priority: P1)

As a contributor, I want changes to the specification itself to invalidate affected work, even if
I also update its status, so the lifecycle label cannot conceal outdated work.

**Why this priority**: Ignoring a real requirement change could lead to implementing the wrong
behavior from a plan or task list that no longer reflects the spec.

**Independent Test**: Start from equivalent fresh artifacts and make the same substantive spec
edit in two cases, one with an accompanying Status change and one without. Use `status` to
compare the resulting freshness of each artifact.

**Acceptance Scenarios**:

1. **Given** fresh artifacts, **When** an edit changes an input an artifact depends on,
   **Then** `status` reports that artifact as stale.
2. **Given** the same starting state and content change, **When** the same edit also changes Status,
   **Then** exactly the same artifacts become stale as when Status was unchanged.

---

### User Story 3 - Get the same lifecycle outcomes from one status command (Priority: P2)

As a Factory contributor or consumer, I want every status-updating hook to use one command named
`status`, so there is one entry point and I can still rely on the same lifecycle outcomes.

**Why this priority**: Consolidation should not change when a feature becomes Draft, Ready, or
Completed.

**Independent Test**: Inspect every status-updating hook's registered command and exercise the
successful and no-change cases for each trigger against the existing lifecycle rules.

**Acceptance Scenarios**:

1. **Given** any registered status-updating hook, **When** its existing trigger fires, **Then** the
   hook invokes `status`, not a dedicated status command, and applies the same transition as before.
2. **Given** a failed or cancelled command, or an outcome or target spec that cannot be verified,
   **When** the lifecycle outcome is handled, **Then** Status remains unchanged.
3. **Given** a completed Graduate run with a known readiness result, **When** Graduate applies
   its final status decision, **Then** it uses `status` and preserves its existing readiness rules.
4. **Given** a successful transition, **When** the hook applies it, **Then** the designated Status
   value changes and all other spec content stays the same.
5. **Given** a consumer using a former dedicated status command, **When** they consult Factory's
   migration guidance, **Then** they can identify `status` as the replacement.

### Edge Cases

- Freshness is preserved separately for each existing downstream artifact; one stale file does not
  cause another to become stale after a status-only edit.
- A mention of `Status` in a requirement, example, or other body content is not the designated
  metadata field and is not exempt from existing freshness rules.
- Status-only changes do not create an artifact that does not yet exist. A freshness report
  identifies missing artifacts separately from existing artifacts whose freshness is unknown.
- A status assignment to the current value retains the existing no-op behavior.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Factory MUST replace the dedicated status commands with one command named `status`.
  Every Factory hook that updates Status MUST invoke that command. Existing non-status hooks MUST
  remain unaffected.
- **FR-002**: Each status-updating hook MUST retain its existing trigger and mandatory behavior.
  The existing transitions, eligibility rules, and no-change cases MUST be preserved:

  | Existing trigger or completion point | Lifecycle behavior to preserve |
  |---|---|
  | After specify, clarify, plan, or tasks | Draft after successful authoring. |
  | After standalone analyze | Draft for critical findings; Ready with no critical findings and at least one open task, including high-only findings; otherwise unchanged. |
  | After analyze within Graduate | Draft while high or critical findings block readiness; otherwise unchanged pending finalization. |
  | After successful Graduate completion | Use `status`: Ready for a final ready result with at least one open task; Draft for a known not-ready result; otherwise unchanged. |
  | After implement | Completed only when implementation succeeds and every task is complete; otherwise unchanged. |
  | After converge | Ready when successful convergence appends tasks; otherwise unchanged. |

- **FR-003**: A change limited to the value of the designated Status metadata field in `spec.md`
  MUST leave each existing downstream artifact's freshness unchanged, whether the change is
  made by a hook or by a contributor.
- **FR-004**: A status-only edit MUST NOT rewrite, touch, regenerate, or create downstream
  artifacts, including `plan.md` and `tasks.md`.
- **FR-005**: A substantive spec edit that changes an artifact's inputs MUST make that artifact
  stale. If the same operation changes both Status and substantive content, each artifact MUST
  have the same resulting freshness as for that content change alone.
- **FR-006**: Factory MUST preserve its existing safeguards: apply status changes only when the
  triggering outcome and target spec can be verified, and change only the designated Status
  value when applying a transition.
- **FR-007**: Factory MUST document the replacement entry point and migration for users of the
  former dedicated status commands.
- **FR-008**: On request, Factory's `status` command MUST report freshness separately for
  `plan.md` and `tasks.md` and identify any missing artifact. For an existing artifact whose
  freshness cannot be verified, it MUST report unknown with a reason, without guessing from file
  dates or changing another artifact's result. Reporting MUST NOT edit files or introduce a new
  gate for native Spec Kit commands.

### Key Entities

- **Designated Status field**: The lifecycle value in the spec header, distinct from references to
  status elsewhere in the document.
- **Downstream artifact freshness**: Whether an existing artifact is current with respect to the
  inputs it depends on, evaluated independently for each artifact. Unknown means the available
  evidence is insufficient to report fresh or stale.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All seven registered status-updating hooks and the existing Graduate finalization
  use `status`. All existing transition and no-change cases produce the same outcomes.
- **SC-002**: Before and after a status-only edit, `status` reports both artifacts as fresh in
  the fresh-plan/fresh-tasks scenario and preserves each reported state in the mixed-freshness
  scenario. In both scenarios, zero downstream files change in content or modification time.
- **SC-003**: Across equivalent before-and-after comparisons, substantive edits with and without
  a concurrent Status change make exactly the same downstream artifacts stale.
- **SC-004**: Factory's migration guidance identifies the replacement for all four retired
  status commands.
- **SC-005**: In a report with one existing artifact of unverifiable freshness and one verifiably
  fresh or stale artifact, only the unverifiable artifact is reported as unknown, with a reason.

## Assumptions

- The existing [Spec Status Lifecycle](../006-spec-status-lifecycle/spec.md) defines the states,
  transitions, and conditions; this feature does not introduce new lifecycle states.
- `status` is the command name within Factory's namespace, consistent with the
  [Spec Kit v1.4.8 extension command convention](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/developing.md#2-create-extensionyml-manifest).
- Freshness preservation applies to artifacts that depend on the spec. It does not redefine
  what makes an artifact stale due to changes in other inputs.
- Changes to Spec Kit core are out of scope.

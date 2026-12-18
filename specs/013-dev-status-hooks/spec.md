# Feature Specification: Development Status Hooks

**Feature Branch**: `013-dev-status-hooks`

**Created**: 2026-12-18

**Status**: Completed

**Depends on**:

- [012-dev-status-skill](../012-dev-status-skill/spec.md)

**Input**: User description: "Register the dev-spec-status skill as a repository-local hook (non-Factory extension id) on every Spec Kit lifecycle event in .specify/extensions.yml, per constitution v2.4.0. The hook passes the affected spec's exact ID and is skipped when no spec is in scope (e.g., before_specify, constitution events). Update tests/test_dev_status_skill.py to allow only these hooks and no Factory entries, and update the AGENTS.md "Spec Status evaluation" section."

## Clarifications

### Session 2026-12-18

- Q: When a command runs the Status hook, should the agent pass the triggering command's resolved spec ID as the skill's argument, following a rule written in the skill? → A: Yes. Spec Kit hooks carry no arguments or context, and mandatory hooks never show their prompt. The Status skill therefore holds the rule: when run as a hook, the agent calls it with the triggering command's resolved spec ID, or the skill reports `skipped` when no spec is in scope. This is the same pattern Factory's Status command uses in hook context.
## User Scenarios & Testing *(mandatory)*

### User Story 1 - Status updates at every lifecycle step (Priority: P1)

As a maintainer of this repository, I want each native Spec Kit command to evaluate the `Status`
of the spec it works on, so recorded Status keeps up with the lifecycle without anyone having to
remember to run the Status skill.

**Why this priority**: Today Status is updated only when an agent follows the AGENTS.md
instruction after Implement or Converge, or when someone runs the skill by hand. Hooks put the
evaluation at the exact point where every command already checks for extension hooks. This is
the core value of constitution v2.4.0's on-all Status hook.

**Independent Test**: Run `/speckit-implement` on a spec whose last open task it completes. The
command's after-hook evaluates that spec, and its Status becomes `Completed` without any separate
request.

**Acceptance Scenarios**:

1. **Given** a native command that targets a spec finishes, **When** it checks its after-hooks,
   **Then** it runs the Status skill for exactly that spec's ID and reports the result.
2. **Given** a native command that targets an existing spec starts, **When** it checks its
   pre-hooks, **Then** it runs the Status skill for exactly that spec's ID before continuing.
3. **Given** a command explicitly targets a spec other than the saved feature selection, **When**
   the hook runs, **Then** it evaluates the spec the command actually targets.
4. **Given** the Status skill reports a failure, **When** the hook finishes, **Then** the failure
   is reported and the native command's own outcome is unaffected: a pre-hook failure does not
   stop the command, and an after-hook failure does not turn a successful command into a failure.

---

### User Story 2 - Skip events with no spec in scope (Priority: P1)

As a maintainer, I want the hook to do nothing when no spec is in scope, so commands such as
Constitution, and Specify before the spec exists, are not interrupted by meaningless
evaluations.

**Why this priority**: Registering on every event is only acceptable if events without a spec
stay quiet and never guess a target.

**Independent Test**: Run `/speckit-constitution` and observe both of its hook events. Neither
runs an evaluation or changes any spec, and each reports that no spec is in scope.

**Acceptance Scenarios**:

1. **Given** the `before_specify` event, **When** the hook is checked, **Then** no evaluation runs
   because the spec does not exist yet.
2. **Given** the `before_constitution` or `after_constitution` event, **When** the hook is checked,
   **Then** no evaluation runs and no spec file changes.
3. **Given** any event where the command has no single target spec, **When** the hook is checked,
   **Then** it does not fall back to the saved feature selection, the branch, or the open file.

---

### User Story 3 - Configuration and guidance stay compliant (Priority: P2)

As a maintainer, I want the repository's tests and agent guidance to reflect the hook
registration, so the configuration cannot drift into Factory hooks or untested hooks, and
contributors understand how Status now moves.

**Why this priority**: The current structural test requires an empty hook list and would fail
after registration. The current AGENTS.md guidance describes a manual trigger and a
pre-implementation `Ready` rule that constitution v2.4.0 superseded.

**Independent Test**: Run the structural tests and read AGENTS.md. The tests pass only for the
approved registrations, and AGENTS.md alone explains the hooks and the `Draft` → `Completed`
progression.

**Acceptance Scenarios**:

1. **Given** the configuration with the approved registrations, **When** the structural tests run,
   **Then** they pass.
2. **Given** a Factory hook, a hook for another command, a missing event, or an installed
   extension is introduced, **When** the structural tests run, **Then** they fail.
3. **Given** a contributor reads AGENTS.md, **When** they look up Status, **Then** they learn that
   hooks evaluate the targeted spec at every lifecycle event, that pre-implementation `Ready` is
   demoted to `Draft`, that specs move `Draft` → `Completed` with `Ready` arising only through
   FR-004a, and that the skill can still be run on demand.

---

### Edge Cases

- `after_specify` evaluates the newly created spec, which has no tasks, so it stays or becomes
  `Draft`.
- `before_implement` on an author-set `Ready` spec with no checked tasks demotes it to `Draft`
  before implementation starts. This is the intended outcome under constitution v2.4.0.
- `after_converge` on a `Completed` spec to which Converge appended unchecked tasks yields `Ready`
  (FR-004a).
- If an evaluation writes nothing because Status is already correct, the hook reports `unchanged`
  and no file changes.
- A Spec Kit upgrade or another extension's installation or removal must leave the
  repository-local registrations in place. Spec Kit only rewrites entries under the extension ID
  it is changing.
- A Spec Kit command without hook support, or a future event not registered here, triggers no
  evaluation; on-demand use still works.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The repository's Spec Kit configuration MUST register the Status skill as a
  repository-local hook on every lifecycle event that this repository's Spec Kit commands check:
  before and after Constitution, Specify, Clarify, Plan, Tasks, Checklist, Analyze, Implement,
  and Converge.
- **FR-002**: Each registration MUST use one repository-local, non-Factory extension ID, MUST be
  enabled and mandatory, and MUST NOT carry a condition. No extension may be installed or listed
  as installed to support it.
- **FR-003**: When the Status skill runs as a hook, it MUST evaluate exactly the spec ID that the
  triggering command resolved, passed explicitly as the skill's argument. The skill itself MUST
  hold this rule, because hook entries carry no arguments and mandatory hooks do not show their
  prompt.
- **FR-004**: When no single target spec is in scope (the spec does not exist yet, or the command
  is not about a spec), the hook MUST report that it was skipped and MUST NOT run an evaluation.
  It MUST NOT derive a target from the saved feature selection, the branch, or the open file.
- **FR-005**: A hook's evaluation outcome, including failure, MUST NOT change whether the
  triggering native command proceeds or succeeds. Failures are reported, not retried.
- **FR-006**: The configuration MUST continue to contain no Factory entries and MUST preserve all
  non-hook settings unchanged.
- **FR-007**: The structural tests MUST accept exactly the approved registrations. They MUST fail
  on any Factory entry, any other hook command, any extra or missing lifecycle event, any
  condition, or any installed extension.
- **FR-008**: The AGENTS.md "Spec Status evaluation" section MUST describe the hook-driven trigger,
  the skip behavior, the `Draft` → `Completed` progression with `Ready` only through FR-004a, the
  demotion of pre-implementation `Ready`, and continued on-demand use.
- **FR-009**: The Status skill's own guidance about pre-implementation `Ready` MUST match
  constitution v2.4.0. The skill MUST remain evaluate-only, MUST NOT register or invoke hooks,
  and MUST keep working on demand without them. Recognizing hook context and choosing the
  target or a skip (FR-003, FR-004) is part of the skill.

### Key Entities

- **Hook registration**: One entry per lifecycle event with the repository-local extension ID,
  the Status skill as its command, enabled, mandatory, and no condition. It is only a trigger;
  the skill decides the target spec and when to skip.
- **Lifecycle event**: One of the 18 before- and after-events of the nine commands listed in
  FR-001.
- **Target spec**: The single spec a triggering command resolves as its subject, or none.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the 18 lifecycle events carry exactly one Status hook registration, and the
  configuration contains zero Factory references and zero installed extensions.
- **SC-002**: After `/speckit-implement` completes a spec's last open task, the spec's Status is
  `Completed` with no separate request.
- **SC-003**: Running `/speckit-constitution` changes zero spec files and runs zero evaluations.
- **SC-004**: An immediate repeat of any spec-targeting command without content changes leads to
  zero Status writes from its hooks.
- **SC-005**: The structural tests pass on the approved configuration and fail on each of the
  violations listed in FR-007.
- **SC-006**: A contributor can learn from AGENTS.md alone how Status is triggered and why specs
  move `Draft` → `Completed`.

## Assumptions

- Constitution v2.4.0 permits repository-local, non-Factory hooks on any lifecycle event that
  invoke only the `dev-spec-status` skill, and accepts the demotion of pre-implementation
  `Ready`.
- The lifecycle events are those checked by the Spec Kit v1.4.8 command skills generated in this
  repository: 9 commands with before- and after-events, 18 in total. Commands not generated here,
  such as tasks-to-issues, are out of scope.
- Spec Kit hooks are executed by the agent following each command's hook instructions, not by a
  separate runtime. A hook can therefore be skipped by an agent, and hand edits to tasks between
  commands are not detected. A CI check is out of scope.
- The extension ID is `dev`; the plan may choose another non-Factory ID that meets FR-002.
- The `dev-spec-status` skill from spec 012 is unchanged apart from aligning its
  pre-implementation `Ready` guidance (FR-009).

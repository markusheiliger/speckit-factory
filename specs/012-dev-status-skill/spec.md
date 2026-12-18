# Feature Specification: Development Status Skill

**Feature Branch**: `012-dev-status-skill`

**Created**: 2026-12-18

**Status**: Completed

**Depends on**:

- [011-unified-status-evaluation](../011-unified-status-evaluation/spec.md)

**Input**: User description: "Add a development-only repository skill, outside the `speckit-factory-*` namespace, that runs `python src/factory/scripts/status.py evaluate` with explicit spec IDs and presents one result per spec, per constitution v2.3.0's Status evaluation exception. Run it after implement/converge or on demand; it must not record evidence or register hooks. Remove the stale Factory hook registrations from `.specify/extensions.yml`, and document the skill in AGENTS.md."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Update spec Status on demand (Priority: P1)

As a maintainer of this repository, I want to name one or more specs and have their `Status`
evaluated by Factory's own rules, so the recorded Status reflects actual progress instead of
being edited by hand.

**Why this priority**: Spec Status in this repository is currently maintained manually and has
already drifted: spec 011 is `Draft` although every task is checked. This story alone delivers
the value of the constitution's Status evaluation exception.

**Independent Test**: Invoke the skill for spec 011 and for an already Completed spec. Spec 011
is corrected to `Completed`; the other is reported unchanged and its file is not touched.

**Acceptance Scenarios**:

1. **Given** a spec whose tasks are all checked and whose Status is `Draft`, **When** the
   maintainer invokes the skill with that spec's ID, **Then** its Status becomes `Completed` and
   the result shows the previous and resulting Status and the reason.
2. **Given** several spec IDs, **When** the skill runs, **Then** it presents exactly one result
   per named spec, in the order given, each as `unchanged`, `corrected` (previous → resulting
   Status), or `inconclusive` with an actionable diagnostic.
3. **Given** the evaluation also corrects a spec that depends on a named spec, **When** results
   are presented, **Then** that spec appears after the named specs and is labelled as a
   dependent correction.
4. **Given** the skill is invoked with no spec IDs, **When** it starts, **Then** it explains how
   to name specs and stops without evaluating anything; it does not guess a target from the
   saved feature selection, the branch, or the open file.
5. **Given** an evaluation run has finished, **When** the skill is invoked again with no
   repository changes, **Then** every result is `unchanged` and no file is written.

---

### User Story 2 - Keep Status current after implementation work (Priority: P2)

As a contributor using an agent, I want the agent to evaluate the spec it just implemented or
converged, so Status keeps up with task progress without relying on Spec Kit hooks.

**Why this priority**: Status is most likely to change right after Implement or Converge.
Without hooks, the guidance to evaluate at that point is what keeps Status current.

**Independent Test**: Following the repository guidance, finish an Implement run that checks
the last open task of a spec, then a Converge run that appends tasks to a Completed spec.
Evaluating afterwards yields `Completed` and then `Ready` respectively.

**Acceptance Scenarios**:

1. **Given** Implement or Converge has finished for a spec, **When** the agent follows the
   repository guidance, **Then** it invokes the skill with exactly that spec's ID and reports the
   result.
2. **Given** a `Completed` spec to which Converge appended unchecked tasks, **When** the skill
   evaluates it, **Then** the spec becomes `Ready`, not `Draft`.
3. **Given** Implement, Converge, or another Spec Kit command runs in this repository, **When**
   it checks for extension hooks, **Then** it finds no Factory hooks to execute.

---

### User Story 3 - Remove stale Factory configuration (Priority: P2)

As a maintainer, I want the repository's Spec Kit configuration to stop registering Factory
hooks, so native commands no longer surface mandatory hooks that the constitution forbids
running.

**Why this priority**: The current configuration lists Factory as installed and registers eight
mandatory hooks pointing to commands that no longer exist. This contradicts the constitution
and requires every command run to explicitly skip them.

**Independent Test**: Inspect the configuration after the change and run a native command such
as Specify or Implement; no Factory entry is present and no Factory hook is reported.

**Acceptance Scenarios**:

1. **Given** the current configuration, **When** the change is applied, **Then** it contains no
   Factory hook registrations and does not list Factory as installed.
2. **Given** the configuration contains settings unrelated to Factory, **When** the Factory
   entries are removed, **Then** those settings remain unchanged and the configuration is still
   readable by Spec Kit.

### Edge Cases

- A named ID that does not resolve to exactly one spec, or a spec without exactly one recognized
  Status, produces an `inconclusive` result for that ID; other named specs are still evaluated.
- A spec that has not started implementation (no checked tasks) and is recorded `Ready` is
  demoted to `Draft`, because this repository records no readiness evidence. The result states
  the missing evidence as the reason, so the maintainer can see the demotion was rule-driven.
- If the evaluator itself fails (for example, the interpreter is unavailable or the helper
  reports an error), the skill reports the failure, claims no correction, and does not retry.
- If a spec changes while it is being evaluated, its result is `inconclusive` and its Status is
  not written; confirmed corrections to other specs remain in place and are reported.
- Running the skill never changes the saved feature selection.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The repository MUST provide one development-only skill, available only in this
  repository and never distributed with the extension. Its name MUST be outside both the
  `speckit-factory-*` and the native `speckit-*` namespaces.
- **FR-002**: The skill MUST evaluate Status by running Factory's evaluator directly from the
  extension source in this repository (`src/factory/scripts/status.py`, evaluate mode). It MUST
  NOT install Factory, copy or re-implement any evaluation logic, or depend on an installed
  copy of the extension.
- **FR-003**: The skill MUST accept one or more explicit spec IDs and MUST evaluate only those
  specs and the dependents the evaluator corrects. With no IDs, it MUST explain how to name specs
  and stop without evaluating.
- **FR-004**: The skill MUST present exactly one result per distinct named spec in first
  occurrence order, followed by any dependent results labelled as such. Each result MUST show
  its outcome (`unchanged`, `corrected` with previous and resulting Status, or `inconclusive`)
  and the evaluator's reasons or diagnostics.
- **FR-005**: The skill MUST use only the evaluator's evaluation mode. It MUST NOT start
  attempts, measure inputs or outputs, complete commands, or otherwise record Plan, Tasks, or
  Analyze evidence, and it MUST NOT create Factory evidence files in this repository.
- **FR-006**: The skill MUST NOT register, invoke, or depend on Spec Kit hooks. It MUST NOT
  change the saved feature selection, run Analyze, regenerate artifacts, prompt for Status
  values, or perform Git or remote operations.
- **FR-007**: When the evaluator fails or its output cannot be read, the skill MUST report the
  failure, MUST NOT claim any correction, and MUST NOT retry the evaluation automatically.
- **FR-008**: The repository's Spec Kit configuration MUST NOT list Factory as installed or
  contain any Factory hook registration. All non-Factory configuration MUST be preserved.
- **FR-009**: The repository's agent guidance (AGENTS.md) MUST document the skill: its purpose,
  how to invoke it with spec IDs, that agents invoke it with the affected spec's ID after
  Implement or Converge, that Status before implementation starts remains author-set and
  evaluating such a spec demotes it to `Draft`, and that this usage is the constitution's
  bounded exception, not a validation of Factory.

### Key Entities

- **Spec ID**: The project-relative identity of a spec folder (for example,
  `specs/011-unified-status-evaluation`), as accepted by Factory's Status targeting.
- **Evaluation result**: Per spec, the outcome, previous and resulting Status, role (named or
  dependent), and the rule-based reasons.
- **Repository Spec Kit configuration**: The local extension registry and hook list that native
  commands consult before and after running.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Evaluating all eleven existing specs in one invocation corrects spec 011 to
  `Completed`, reports the other ten as unchanged, and modifies no file other than spec 011's
  Status line.
- **SC-002**: An immediate second invocation with the same IDs reports 100% of results as
  unchanged and writes zero files.
- **SC-003**: After any number of invocations, zero Factory evidence files exist in this
  repository and the saved feature selection is byte-for-byte unchanged.
- **SC-004**: After the configuration change, native Spec Kit commands in this repository report
  zero Factory hooks, and the configuration contains zero references to Factory.
- **SC-005**: A contributor can find in AGENTS.md, without reading other files, how and when to
  run the skill and what Status it cannot confirm.

## Assumptions

- The skill is named `dev-spec-status` and lives alongside the repository's other agent skills;
  the plan may choose another name that meets FR-001.
- Factory's evaluator (spec 011) is complete and already accepts explicit project-relative spec
  IDs and reports per-spec results, including dependent corrections.
- The repository's Python interpreter used for the test suite is available to run the
  evaluator; no new dependencies are introduced.
- The configuration's only Factory content is the installed-extension entry and the eight hook
  registrations from an earlier Factory version; no other extension is installed.
- Running the evaluator on this repository's specs is not acceptance evidence for Factory;
  Factory validation continues in disposable projects as the constitution requires.

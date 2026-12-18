# Feature Specification: Graduate Flow Control and Per-Repository Consent

**Feature Branch**: `main`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Redesign /speckit-factory-graduate so its loops are reliable and fully tested, and require tool-approval consent once per OS user and repository. Goal: starting from an existing spec.md, automate the Spec Kit command flow until the spec can safely be implemented with /speckit-implement. Clarify runs first and repeats until it has no more questions; then Plan, Tasks and Analyze run; CRITICAL or HIGH Analyze findings restart the flow at the earliest affected artifact. Keep the 5-round limits and existing readiness results. Spec Kit v1.4.8 gates can't pause again inside a loop, so the decision about which phase runs next must be deterministic executable logic outside the workflow's gates; Spec Kit workflows remain the way phases are executed. Consent applies to one OS user in one local repository, is stored inside the repository but never committed, is enforced by the workflow itself, and can be revoked. Automated tests without Copilot must cover every loop condition and transition, the consent rules, and end-to-end runs of the shipped workflow on Windows and Linux. Update the Graduate command page, its flowcharts and related scenario pages in docs/."

## Context

[Spec 001](../001-graduate-skill/spec.md) introduced Graduate as one Spec Kit workflow that runs
every Clarify and remediation round in a single run, pausing at gates for the user's answers. In
Spec Kit v1.4.8 an approved gate stays approved for the rest of a run: the
[gate verdict input documentation](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#gate-verdict-inputs)
states that approve outcomes leave the bound input unchanged. A gate inside a loop therefore
cannot pause a second time, so the current workflow carries one numbered gate per possible round.
In addition, the installed v1.4.8 engine ends a loop silently when it reaches its iteration limit
(observed implementation detail, not a documented contract). This spec replaces spec 001's
single-run, gate-pool design and its every-run consent prompt.

## Clarifications

### Session 2026-12-18

- Q: When Analyze sends the flow back to Clarify during a remediation round, does that Clarify loop get its own limit of 5 answered rounds, or do all Clarify rounds share one limit? → A: Each Clarify loop, the first one and each remediation round's, gets its own limit of 5 answered rounds.
- Q: Does a git worktree of a repository the user has already consented in need its own consent, or does it share consent with the main clone? → A: All worktrees of one clone share the consent given in any of them.
- Q: How should users revoke their recorded consent? → A: Graduate accepts a revoke argument that removes the current user's record for this clone and confirms it; deleting the record by hand also works.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Graduate a spec through every loop reliably (Priority: P1)

A spec author runs Graduate on an existing spec. Clarify asks questions in the author's own chat
session, round after round, until it has none left. Plan, Tasks and Analyze follow. When Analyze
reports blocking findings, the flow goes back to the earliest affected artifact and repeats the
following phases, asking the author whenever a phase needs a decision, until the spec is ready or
a limit is reached.

**Why this priority**: This is Graduate's purpose. Without reliable loops, the author cannot trust
that a "ready" result means the spec can safely be implemented.

**Independent Test**: Run Graduate against a project whose phase outcomes are scripted, covering
each loop path, and confirm the phase order, the questions shown, the answers applied and the
final readiness.

**Acceptance Scenarios**:

1. **Given** a spec for which Clarify finds no questions and Analyze finds no CRITICAL or HIGH
   findings, **When** the author runs Graduate, **Then** Clarify, Plan, Tasks and Analyze each run
   once and Graduate reports **ready**.
2. **Given** Clarify asks questions in two consecutive rounds, **When** the author answers each
   round, **Then** each round's answers are applied before the next round starts, a third Clarify
   check finds no questions, and the flow continues to Plan.
3. **Given** Clarify still has questions after 5 answered rounds, **When** the next check runs,
   **Then** Graduate stops and reports **not ready (clarification)** with the remaining questions.
4. **Given** Analyze reports a blocking finding in `spec.md`, **When** the flow continues, **Then**
   it restarts at Clarify, including its question loop with its own limit of 5 answered rounds,
   followed by Plan, Tasks and Analyze.
5. **Given** Analyze reports blocking findings only in `plan.md` and `tasks.md`, **When** the flow
   continues, **Then** it restarts at Plan, followed by Tasks and Analyze.
6. **Given** Analyze reports blocking findings only in `tasks.md`, **When** the flow continues,
   **Then** it restarts at Tasks, followed by Analyze.
7. **Given** blocking findings remain after 5 remediation rounds, **When** the last Analyze
   finishes, **Then** Graduate reports **not ready (findings)** and lists every finding.
8. **Given** Plan, Tasks or Analyze needs a decision, in the first pass or during a remediation
   round, **When** the author answers, **Then** the questions were shown unchanged, the exact
   answers are applied, and the flow continues from the phase that asked.
9. **Given** Analyze reports only MEDIUM and LOW findings, **When** it finishes, **Then** Graduate
   reports **ready** and lists the MEDIUM and LOW counts as non-blocking.

---

### User Story 2 - Give consent once per repository (Priority: P1)

The first time an author runs Graduate in a local repository, Graduate explains that phases run in
separate Copilot CLI processes with every tool approved automatically and asks for consent. The
decision is remembered for that author in that repository, without changing anything that would
be committed. Later runs start without asking. A run without recorded consent refuses to start.

**Why this priority**: Automatic tool approval lets phases run shell commands and write files
without per-tool approval. The author must agree to that knowingly, but should not be asked on
every run.

**Independent Test**: In disposable repositories, give, decline, reuse and revoke consent as
different OS users and in different clones, and start the shipped workflow directly; confirm when
Graduate asks, when it runs, when it refuses, and that version control never sees the record.

**Acceptance Scenarios**:

1. **Given** no recorded consent, **When** the author runs Graduate and consents, **Then** the
   consent is recorded for that OS user in that repository and the run starts.
2. **Given** no recorded consent, **When** the author declines, **Then** nothing runs, nothing is
   changed, and no consent is recorded.
3. **Given** recorded consent, **When** the same OS user runs Graduate again in the same
   repository, **Then** Graduate does not ask for consent.
4. **Given** consent recorded by one OS user, **When** another OS user runs Graduate in the same
   repository, **Then** Graduate asks that user for their own consent.
5. **Given** consent recorded in one clone, **When** the same OS user runs Graduate in a separate
   clone of the same repository, **Then** Graduate asks for consent there.
6. **Given** consent recorded in one worktree of a clone, **When** the same OS user runs Graduate
   in another worktree of that clone, **Then** Graduate does not ask for consent and the run starts.
7. **Given** no recorded consent for the current OS user, **When** the shipped workflow is started
   directly instead of through Graduate, **Then** it runs no phase and fails with an error that
   names the missing consent and how to give it.
8. **Given** recorded consent, **When** the author checks the repository's version control status,
   **Then** the consent record does not appear as a new or changed file, and the project's tracked
   ignore rules were not edited.
9. **Given** recorded consent whose covered scope differs in any way from the scope Graduate
   currently asks consent for, **When** the author runs Graduate, **Then** Graduate asks for
   consent again before running, and a direct workflow start fails with the missing-consent error
   until it is given.
10. **Given** recorded consent, **When** the author runs `/speckit-factory-graduate revoke-consent`,
    **Then** Graduate removes that author's record for this clone, runs no phase and confirms the
    removal; the next Graduate run asks for consent again and a direct workflow start fails with
    the missing-consent error.
11. **Given** `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` and no recorded consent, **When** the author runs
    Graduate, **Then** Graduate still asks for consent and runs nothing without it; once consent is
    given, phases run without automatic tool approval.

---

### User Story 3 - Recover from interruptions without repeating work (Priority: P2)

An author cancels a question, leaves one unanswered, gives an invalid answer, or the run fails or
is interrupted. When the author returns, Graduate continues from the same point without repeating
phases that already completed.

**Why this priority**: Graduate runs several long, AI-driven phases. Losing completed work or
re-asking answered questions after an interruption wastes time and can change the spec
unexpectedly.

**Independent Test**: Interrupt a scripted run at every pause point and after every phase, then
continue it; confirm that no completed phase runs again and the flow ends with the same result as
an uninterrupted run.

**Acceptance Scenarios**:

1. **Given** a phase is waiting for answers, **When** the author cancels, leaves a question
   unanswered or gives an answer outside the offered choices, **Then** no answers are applied and
   Graduate can later continue from the same questions.
2. **Given** a run was interrupted after some phases completed, **When** the author continues it,
   **Then** completed phases are not run again.
3. **Given** a phase returned malformed, truncated or inconsistent output, **When** the run stops,
   **Then** Graduate reports the phase, the round and a corrective action, reports readiness as
   **unknown**, and the run can be continued after the cause is fixed.

---

### User Story 4 - Read accurate Graduate help (Priority: P3)

An author opens the Graduate help page and its related scenario pages and finds flowcharts and
descriptions that match the redesigned flow and the consent rules.

**Why this priority**: The help is the user's reference for what Graduate will do; it must match
the new behavior.

**Independent Test**: Compare the help pages and flowcharts with the implemented flow and consent
behavior.

**Acceptance Scenarios**:

1. **Given** the redesign is implemented, **When** the author reads the Graduate command page,
   **Then** its flowcharts show the Clarify loop, the remediation routes, the limits, the
   readiness results and the consent check, using straight connectors.
2. **Given** the redesign is implemented, **When** the author reads the related scenario pages,
   **Then** they describe giving, reusing and revoking consent.

### Edge Cases

- Analyze reports findings in more than one artifact: the flow restarts at the earliest one
  (spec before plan before tasks).
- The remediation limit is reached in a round that asked the author questions: the answers are
  applied, the round finishes, and the limit then applies.
- A phase asks for a decision again immediately after its answers were applied: treated as
  invalid phase output, not as a new pause.
- Analyze reports blocking findings but no route, a route but no blocking findings, or
  non-integer counts: treated as inconsistent output and readiness is **unknown**.
- Two Graduate runs for the same feature are started at once: only one proceeds; the other
  reports that a run is already in progress.
- The consent record is missing, unreadable or malformed: treated as no consent.
- The repository is not under version control: consent is still recorded locally, in the project
  folder.
- Automatic tool approval is disabled with `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0`: consent is still
  required and asked for when missing; phases then run without automatic approval, and any phase
  whose tools need approval fails with a clear error.
- `plan.md` or `tasks.md` already exists: Graduate asks before regenerating them, independently
  of consent; declining stops without changes.

## Requirements *(mandatory)*

### Functional Requirements

**Flow**

- **FR-001**: Graduate MUST start from the selected feature's existing `spec.md` and run Clarify
  first, repeating it until a Clarify check finds no questions.
- **FR-002**: Each Clarify round's questions MUST be asked in the user's own chat session, and the
  answers MUST be applied before the next Clarify check.
- **FR-003**: After Clarify, Graduate MUST run Plan, Tasks and Analyze in that order.
- **FR-004**: When Analyze reports CRITICAL or HIGH findings, Graduate MUST start a remediation
  round at the earliest affected artifact: Clarify (with its question loop) for `spec.md`, Plan
  for `plan.md`, Tasks for `tasks.md`; each remediation round MUST then run every later phase and
  Analyze.
- **FR-005**: MEDIUM and LOW findings MUST be reported and MUST NOT block readiness or start a
  remediation round.
- **FR-006**: Each Clarify loop, the first one and the one in each remediation round that restarts
  at Clarify, MUST allow at most 5 answered rounds of its own (followed by one final check).
  Graduate MUST allow at most 5 remediation rounds, and MUST report the limit that was reached.
- **FR-007**: Graduate MUST report exactly one readiness result: **ready** (final Analyze has no
  CRITICAL or HIGH findings), **not ready (clarification)**, **not ready (findings)** or
  **unknown** (the run failed or did not finish).
- **FR-008**: Clarify, Plan, Tasks and Analyze MUST each be able to ask the user questions in any
  round; the questions and their choices MUST be shown unchanged, the user's exact answers MUST
  be applied, and the flow MUST continue from the phase that asked.
- **FR-009**: The decision about which phase runs next MUST be made by deterministic, testable
  logic from the recorded phase results, not by a fixed set of workflow gates, and MUST NOT impose
  a round limit other than those in FR-006.
- **FR-010**: Phases MUST continue to be executed through Spec Kit workflows bundled with the
  Graduate skill and run from the skill folder.

**Pauses, failures and recovery**

- **FR-011**: A cancelled, unanswered or invalid answer MUST leave the flow resumable at the same
  questions, with no answers applied.
- **FR-012**: An interrupted or failed run MUST be continuable without repeating phases that
  already completed.
- **FR-013**: Missing, malformed, truncated, prose-only or inconsistent phase output MUST stop the
  flow before any dependent phase, report the phase, round and corrective action, and report
  readiness as **unknown**.
- **FR-014**: Only one Graduate run per feature MUST be able to proceed at a time.
- **FR-015**: Before regenerating an existing `plan.md` or `tasks.md`, Graduate MUST ask the user
  to confirm; declining MUST stop without changes. One confirmation covers later remediation
  rounds of the same run.
- **FR-016**: After a run completes, Graduate MUST evaluate the feature's `Status` as it does
  today and report it separately from readiness.

**Consent**

- **FR-017**: Graduate MUST NOT start any phase unless the current OS user has recorded consent to
  automatic tool approval in the current local repository.
- **FR-018**: When consent is missing, Graduate MUST explain that phases run in separate Copilot
  CLI processes with every tool approved automatically, and that phase output and answers are kept
  in local run state, then ask for consent once; consenting MUST record it, and declining MUST
  record nothing and run nothing.
- **FR-019**: Consent MUST apply only to the OS user who gave it and the local clone it was given
  in, and MUST be shared by all worktrees of that clone. A separate clone MUST require its own
  consent. A project that is not a git repository is its own consent location.
- **FR-020**: The consent record MUST be stored inside the clone's local folder structure, in a
  location shared by all of its worktrees, MUST identify the OS user who gave it and the scope it
  covers, MUST never appear as a new or changed file to version control, and MUST NOT require
  editing the project's tracked ignore rules.
- **FR-021**: The shipped workflow MUST itself check for recorded consent before running any
  phase and MUST fail with an error naming the missing consent and how to give it, including when
  it is started directly rather than through Graduate.
- **FR-022**: The consent record MUST state the scope it covers. Whenever that recorded scope
  differs in any way from the scope Graduate currently asks consent for, the record MUST no longer
  count as consent: Graduate MUST ask again, and the workflow MUST fail as in FR-021 until consent
  is given.
- **FR-023**: Users MUST be able to revoke their recorded consent by invoking Graduate with a revoke
  argument (`/speckit-factory-graduate revoke-consent`), which removes only the current OS user's
  record for the current clone, runs no phase, and confirms whether a record was removed. Deleting
  the record by hand MUST also count as revocation. After revocation, FR-017 and FR-021 apply
  again.
- **FR-024**: Setting `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` MUST continue to disable automatic tool
  approval for phases. It MUST NOT remove the consent requirement: FR-017, FR-018 and FR-021 apply
  regardless of this setting.

**Testing and documentation**

- **FR-025**: Automated tests that do not need Copilot MUST cover every loop condition and
  transition, every pause and its cancelled, unanswered and malformed answers, every Analyze route
  including mixed findings, both limits, invalid output at every phase, and interruption and
  continuation at every pause point.
- **FR-026**: Automated tests MUST cover the consent scenarios: first consent, declined consent,
  reuse, another OS user, a separate clone, another worktree of the same clone, a direct workflow
  start without consent, the record staying out of version control, a changed scope, revocation
  and the opt-out.
- **FR-027**: End-to-end tests MUST run the shipped workflow with scripted phase outcomes on
  Windows and Linux.
- **FR-028**: The Graduate command page, its flowcharts and the related scenario pages in `docs/`
  MUST describe the new flow and the consent rules.

### Key Entities

- **Graduate run state**: the persisted progress of one graduation of one feature: the current
  phase, the Clarify and remediation round counts, the latest result of each phase, any pending
  questions, and the readiness result once known.
- **Phase result**: the structured outcome one phase returns: complete, a request for decisions
  with its questions, or an error; for Analyze, also the finding counts, the route and the
  blocking findings.
- **Consent record**: a local, never-committed record that one OS user consented to automatic tool
  approval in one local clone (shared by its worktrees), with the scope it covers and when it was
  given.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every phase transition, both loop limits and every Analyze route is exercised by at
  least one automated test that runs without Copilot.
- **SC-002**: In scripted runs, 100% of interruptions at any pause point or after any phase
  continue to the same readiness result as an uninterrupted run, with no completed phase run
  twice.
- **SC-003**: An author who has consented in a clone is asked for consent 0 times on later runs in
  that clone or any of its worktrees, and exactly once in each other clone or as another OS user.
- **SC-004**: Without recorded consent, 0 phases run, whether Graduate or the workflow is started.
- **SC-005**: After consent is recorded, the repository's version control status shows 0 new or
  changed files caused by it.
- **SC-006**: Graduate's results for an existing spec match the readiness results of spec 001 in
  every scenario that spec 001's tests cover.
- **SC-007**: The end-to-end tests pass on both Windows and Linux.

## Assumptions

- Graduate keeps its existing prerequisites: the Copilot integration installed with skills,
  Copilot CLI, Python 3, and Spec Kit 1.4.8 or later.
- The scope covered by consent is what Graduate's consent request describes: automatic approval of
  all tools in Graduate's separate phase processes, and keeping phase output and answers in local
  run state. Any change to that described scope, whatever its cause, invalidates existing records.
- A "local repository" is one local clone on this machine, including all of its worktrees. A
  separate clone needs its own consent.
- Each workflow run's results remain in Spec Kit's local run storage, and the graduation's
  progress across runs is kept in `.specify/factory/local/graduate/`, which is never committed;
  the warning not to enter secrets as answers stays.
- Existing paused or failed runs from the old gate-pool workflow are not migrated; the author
  starts a new Graduate run after upgrading.
- Graduate's public invocation (`/speckit-factory-graduate`) and its readiness result names do not
  change; the only new argument is `revoke-consent` (FR-023).

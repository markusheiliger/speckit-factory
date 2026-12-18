# Feature Specification: Unified Spec Status Evaluation

**Feature Branch**: `011-unified-status-evaluation`

**Created**: 2026-12-18

**Status**: Completed

**Depends on**:

- [010-simplify-factory-status](../010-simplify-factory-status/spec.md)
- [009-portable-readiness-revalidation](../009-portable-readiness-revalidation/spec.md)

**Input**: User description: "Unify Factory spec status evaluation into one rule set derived only from repository state, replacing the separate lifecycle (event-driven) and revalidation rules. Every caller (Spec Kit hooks and `/speckit-factory-status [spec-id ...]`) runs the same evaluation and corrects Status in either direction."

## Clarifications

### Session 2026-12-18

- Q: If someone edits `plan.md` or `tasks.md` by hand after it was generated, should that alone send the spec back to Draft? → A: Yes. Until implementation starts, the spec and all related artifacts must be in sync for Ready; any hand edit makes the spec stale and Draft. Converge is a post-implementation action outside this rule: its added tasks keep the spec Ready and only block Completed until they are checked.
- Q: When a spec drops to Draft, should Factory also update, in the same run, the Ready specs that depend on it, even if they weren't named? → A: Yes. After any Status change, Factory re-evaluates every spec that depends on the changed spec, transitively, and writes their corrections (Ready→Draft or Draft→Ready) in the same run.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One status verdict for every caller (Priority: P1)

As a contributor, I want a spec's Status to be decided by one set of rules that reads only what
is in the repository, so the result is the same whether a Spec Kit hook or I run Status, and
it never depends on which command happened to run last.

**Why this priority**: Today a spec can be promoted by one rule set and demoted by the other
for the same repository state. A single verdict removes that contradiction and is the basis
for every other story.

**Independent Test**: For one repository state, run the evaluation from each hook context and
from `/speckit-factory-status <spec>`, and compare the outcomes.

**Acceptance Scenarios**:

1. **Given** a spec and an unchanged repository state, **When** the evaluation runs after any
   supported hook and again through `/speckit-factory-status`, **Then** all runs produce the
   same outcome and reasons.
2. **Given** standalone Analyze reports zero critical findings while `tasks.md` is stale,
   **When** the post-Analyze evaluation runs, **Then** the spec is Draft with the stale
   artifact as the reason, not Ready.
3. **Given** a Graduate run finishes or Converge appends tasks, **When** its hook completes,
   **Then** the spec's Status equals the evaluation result, not a verdict supplied by that
   command.
4. **Given** a standalone native command reports a failure to Factory, **When** Factory
   handles the failure, **Then** it evaluates Status against the current repository state,
   publishes no evidence for the failed run, leaves existing evidence untouched, and
   preserves the original failure.
5. **Given** a Factory-owned launcher observes that its native child failed before reaching
   its after-hook, **When** the launcher handles the failure, **Then** Factory still
   evaluates Status, publishes no evidence for the failed run, leaves existing evidence
   untouched, and preserves the original child failure.

---

### User Story 2 - Correct Status in either direction (Priority: P1)

As a maintainer, I want `/speckit-factory-status` to set each spec to the status its
repository state supports, so a spec that qualifies becomes Ready, one that no longer
qualifies drops to Draft, and finished work becomes Completed.

**Why this priority**: Downstream automation, such as issue synchronization, needs the
recorded Status to be trustworthy without rerunning authoring commands.

**Independent Test**: Prepare a Draft spec meeting every Ready rule, a Ready spec with a stale
plan, a Ready spec with every task checked, and a Completed spec with a new unchecked task, then
name all four.

**Acceptance Scenarios**:

1. **Given** a Draft spec that passes every Ready rule, **When** Status evaluates it, **Then**
   it is corrected to Ready. An immediate rerun with no intervening edits leaves it Ready
   and performs zero writes.
2. **Given** a Ready spec with a definite failure, **When** Status evaluates it, **Then** it is
   corrected to Draft with each definite reason listed.
3. **Given** a spec whose verifiable task list has at least one task and none unchecked,
   **When** Status evaluates it, **Then** it is Completed regardless of its previous Status.
4. **Given** a Completed spec whose task list now has an unchecked task, for example after
   Converge appended tasks, **When** Status evaluates it, **Then** it becomes Ready without
   re-applying the pre-implementation rules.
5. **Given** a spec with only inconclusive results, **When** Status evaluates it, **Then** its
   Status is unchanged and the result is inconclusive with an actionable diagnostic.
6. **Given** a Ready spec without readiness evidence, **When** Status evaluates it, **Then**
   it becomes Completed if P2 applies, remains Ready if FR-004a applies, and becomes
   Draft if the evaluation reaches R1–R9 and finds evidence missing.
7. **Given** Status has confirmed a correction to one spec, **When** a later spec's input
   changes during evaluation or its write cannot be confirmed, **Then** the later result is
   inconclusive and the earlier correction remains in place and is reported.

---

### User Story 3 - Analyze results count as readiness evidence (Priority: P1)

As a contributor, I want the result of an Analyze run to be kept as evidence, so readiness can
later be confirmed without rerunning analysis and without trusting a command's memory.

**Why this priority**: Without a persisted Analyze result, no evaluation that reads only the
repository can ever confirm Ready.

**Independent Test**: Run Analyze on a spec, re-evaluate without changes, edit `plan.md`, and
re-evaluate again.

**Acceptance Scenarios**:

1. **Given** Analyze completes with zero critical and zero high findings, **When** the spec is
   later evaluated with unchanged inputs, **Then** the Analyze rule passes.
2. **Given** Analyze completes with any critical or high finding, **When** the spec is
   evaluated, **Then** it is Draft with the finding counts as the reason.
3. **Given** a clean Analyze record and a later change to `spec.md`, `plan.md`, or `tasks.md`
   before implementation starts, **When** the spec is evaluated, **Then** it is Draft because
   the record is stale.
4. **Given** a spec with no Analyze record, **When** it is evaluated, **Then** it is Draft,
   not inconclusive.
5. **Given** Graduate's Analyze phase completes with verified critical and high finding
   counts, **When** Factory records the run, **Then** the Analyze record is available for
   evaluation and the captured phase result contains only the Analyze output.

---

### User Story 4 - Declare dependencies as readable links (Priority: P2)

As an author, I want to list a spec's prerequisites as ordinary Markdown links, so they are
clickable in previews and checked by the same evaluation.

**Why this priority**: Dependencies gate readiness; a declaration authors can read and verify
avoids silently ignored prerequisites.

**Independent Test**: Declare dependencies with relative links to a Ready, a Draft, and a
missing spec, plus a malformed variant, and evaluate each case.

**Acceptance Scenarios**:

1. **Given** a `**Depends on**:` field followed by a bullet list of relative links to Ready or
   Completed specs, **When** the dependent is evaluated, **Then** the dependency rule passes.
2. **Given** a linked prerequisite that is Draft or does not exist, **When** the dependent is
   evaluated, **Then** the dependent is Draft with that prerequisite named.
3. **Given** a list item that is not exactly one relative link, a repeated field, or a
   near-miss label such as `Depends on:` without bold, **When** the dependent is evaluated,
   **Then** the declaration is malformed and the result is inconclusive unless a separate
   definite failure applies.
4. **Given** the former single-line JSON-array declaration, **When** the dependent is
   evaluated, **Then** it is treated as malformed and the diagnostic explains the link-list form.
5. **Given** a Ready spec B that depends on spec A and is not named, **When** Status corrects A
   to Draft, **Then** B is re-evaluated and corrected to Draft in the same run and reported as
   a dependent correction; when A later becomes Ready, B is re-evaluated again.

### Edge Cases

- Before implementation starts, any hand edit to `spec.md` (other than its Status value),
  `plan.md`, `tasks.md`, or a design document makes the affected evidence stale, so the spec is
  Draft until the artifacts are regenerated and analyzed again.
- Once implementation has started on a Ready spec, ticking tasks, editing artifacts, or
  Converge appending tasks does not return it to Draft. It stays Ready until every task is
  checked.
- A Draft spec with checked tasks but at least one unchecked task is evaluated with the full
  Ready rules; checking a task does not by itself promote it.
- A spec with every task checked becomes Completed even if it was Draft, because the rules
  read only repository state.
- A prerequisite in the same run that is corrected to Draft blocks its dependents regardless
  of argument order. A prerequisite promoted to Ready unblocks them.
- When any spec's Status changes, every spec that depends on it, transitively, is re-evaluated
  and corrected in the same run, even if it was not named. Specs in the implementation phase
  (FR-004a) are unaffected by prerequisite changes.
- An unnamed prerequisite whose own Status did not change is evaluated but not written. Its
  dependents are blocked if it is recorded Draft or definitely fails a rule, and inconclusive
  if it cannot be verified.
- A spec that is unreadable or lacks exactly one recognized Status is inconclusive and is not
  written.
- A concurrent input change or an unconfirmed write makes only the affected spec's result
  inconclusive. Confirmed corrections to other specs remain in place and are reported.
- A native command failure that Factory observes still triggers Status evaluation without
  publishing evidence. An unmanaged exit that Factory does not observe does not guarantee
  evaluation.
- A clarification marker inside fenced code, an HTML comment, or a quotation does not count,
  nor does the phrase without its opening bracket. A marker in inline code still counts. Task
  checkboxes in fenced code, HTML comments, or quotations do not count either.
- When evaluation reaches R1–R9, a Ready spec missing a generation baseline or Analyze
  record becomes Draft. Regenerating the missing evidence allows it to become Ready again
  if all readiness rules pass.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Factory MUST determine a spec's Status by one evaluation that reads only
  repository state: the spec folder's artifacts, persisted Factory evidence, the project
  constitution, and the specs it depends on. No command outcome, run context, or
  caller-supplied verdict may influence the result.
- **FR-002**: Every Status change MUST come from this evaluation, whether triggered by a
  Spec Kit hook, Factory-owned launcher, or `/speckit-factory-status [spec-id ...]`. When a
  successful command produces evidence required by this spec, Factory MUST record it before
  requesting evaluation. Whenever Factory observes a native command failure, including when
  a Factory-owned launcher observes a child failure before its after-hook, Factory MUST
  request evaluation, publish no evidence for the failed run, leave existing evidence
  untouched, and preserve the original failure. Evaluation is not guaranteed for unmanaged
  exits Factory cannot observe. Graduate finalization, Analyze, Implement, and Converge
  MUST NOT set Status directly.
- **FR-003**: Precondition P1: the spec MUST be readable and contain exactly one recognized
  Status value (Draft, Ready, Completed). Otherwise that spec's result MUST be inconclusive
  and its Status MUST NOT be written.
- **FR-004**: Completed (P2): when the task list is verifiable and has at least one task and no
  unchecked tasks, the result MUST be Completed and the Ready rules are not evaluated.
- **FR-004a**: Implementation phase: when the recorded Status is Ready or Completed, the task
  list is verifiable, and at least one task is checked and at least one is unchecked, the
  result MUST be Ready. R1–R9 are not re-applied, so post-implementation edits and tasks
  appended by Converge keep the spec Ready and only block Completed.
- **FR-005**: Otherwise the spec MUST be Ready only if all of these rules pass:
  - **R1**: `plan.md` exists.
  - **R2**: `plan.md` is fresh: its generation baseline exists, matches the saved output, and
    `spec.md` (excluding the Status value) and the constitution are unchanged since generation.
  - **R3**: `tasks.md` exists.
  - **R4**: `tasks.md` is fresh: its generation baseline exists, matches the saved output, and
    `spec.md` (excluding the Status value), the constitution, `plan.md`, `research.md`,
    `data-model.md`, `quickstart.md`, and the files in `contracts/` are unchanged since generation.
  - **R5**: `tasks.md` has at least one unchecked task. Checkboxes in fenced code, HTML
    comments, or quotations do not count.
  - **R6**: an Analyze record exists, reports zero critical and zero high findings, and is
    fresh against `spec.md` (excluding the Status value), `plan.md`, and `tasks.md`.
  - **R7**: the dependency declaration, if present, is well formed (FR-008).
  - **R8**: every declared dependency, followed transitively, resolves to exactly one spec,
    forms no cycle, and is Ready or Completed (FR-009).
  - **R9**: no unresolved clarification marker appears in `spec.md`, `plan.md`, `tasks.md`,
    `research.md`, `data-model.md`, `quickstart.md`, or `contracts/`. A marker is the bracketed
    form Spec Kit uses: an opening square bracket, the capitalized phrase NEEDS CLARIFICATION,
    then a colon or a closing square bracket. Markers in fenced code, HTML comments, or
    quotations do not count; all other markers, including in inline code, do.
- **FR-006**: A definite failure of any rule MUST result in Draft. Definite failures are:
  missing artifacts; missing or mismatched generation baselines; stale inputs; a missing,
  stale, or non-clean Analyze record; zero unchecked tasks when P2 does not apply; any
  clarification marker (R9); and a dependency that is missing, ambiguous, cyclic, or Draft.
- **FR-007**: Within R1–R9, when no readiness rule fails definitely but at least one
  cannot be verified, Status MUST remain unchanged and the result MUST be inconclusive
  with an actionable diagnostic. Inconclusive readiness cases are limited to evidence or
  artifacts that exist but cannot be read, a task list that cannot be counted, a malformed
  dependency declaration, and a dependency that cannot be verified. A definite readiness
  failure MUST outrank an inconclusive readiness case. P1 and guarded-write failures
  are separate inconclusive paths (FR-003 and FR-012).
- **FR-008**: Dependencies MUST be declared in the spec header, before the first section
  heading, as a `**Depends on**:` label (case-insensitive) followed by a Markdown bullet list.
  Each item MUST be exactly one link whose target is a relative path from the current spec
  folder to a dependency's `spec.md` or spec folder, inside the project and Factory's discovery
  scope. Link text is display only. An omitted field or empty list means no dependencies.
  Non-link items, absolute or external targets, targets outside the project, a repeated field,
  or a near-miss label MUST be treated as malformed.
- **FR-009**: A prerequisite MUST block its dependent (Draft) when it is missing, ambiguous,
  part of a cycle, recorded as Draft, or definitely fails its own evaluation. It MUST make its
  dependent inconclusive when it cannot be verified. Corrections made in the same run MUST
  propagate to dependents regardless of argument order. After any Status change, Factory MUST
  re-evaluate every spec that depends on the changed spec, transitively, including unnamed
  ones, and write their corrections in either direction in the same run. Prerequisites whose
  own Status is not targeted or changed MUST be evaluated but not written.
- **FR-010**: Factory MUST persist an Analyze record when a standalone or Graduate Analyze run
  completes with verified critical and high finding counts. The record MUST identify the spec
  and the inputs it was measured against so freshness can be checked later. Recording during
  Graduate's Analyze phase MUST NOT add output to the captured phase result.
- **FR-011**: Converge is a post-implementation action and MUST NOT record evidence.
  When FR-004a applies, tasks appended by Converge MUST leave a Ready spec Ready or return
  a Completed spec to Ready. The new tasks only block Completed until they are checked;
  they do not trigger the pre-implementation rules.
- **FR-012**: Status MUST change only the Status value of evaluated specs (targets and the
  dependents re-evaluated under FR-009) and MUST NOT write when the value already matches.
  If an input to a spec's evaluation changes during evaluation, Factory MUST NOT write
  that spec's Status. An input change or unconfirmed write MUST be reported as
  inconclusive for that spec, not as a correction. Earlier confirmed corrections to
  other specs MUST remain in place and be reported.
- **FR-013**: The public command MUST report one result per distinct target with its outcome
  (`unchanged`, `corrected` with the old and new Status, or `inconclusive`) and the rule IDs
  and details behind it, plus one result per dependent corrected under FR-009, marked as a
  dependent correction. It MUST NOT run Analyze, regenerate artifacts, prompt, or perform Git
  or remote operations.
- **FR-014**: The JSON-array `Depends on` syntax MUST be removed with no compatibility alias.
  Factory MUST convert the declarations in this repository's specs, and MUST document the
  breaking change and the migration of dependency declarations and Status behavior for
  consumer projects.
- **FR-015**: Existing specs MUST NOT be grandfathered when evaluation reaches R1–R9.
  A Ready spec missing required evidence MUST become Draft in that case. Missing readiness
  evidence MUST NOT override P2 or FR-004a.

### Key Entities *(include if feature involves data)*

- **Spec Status**: Draft, Ready, or Completed, recorded in `spec.md` and derived by the
  evaluation.
- **Generation baseline**: Evidence that `plan.md` or `tasks.md` was saved from specific
  inputs; used by R2 and R4.
- **Analyze record**: Evidence of an Analyze run's critical and high finding counts and the
  inputs it measured; used by R6.
- **Dependency declaration**: The header link list naming prerequisite specs; used by R7 and R8.
- **Evaluation result**: Per spec, the outcome, the previous and resulting Status, and the
  rule IDs with reasons.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a fixed repository state, 100% of evaluations from every hook context and
  from the public command produce the same outcome and reasons.
- **SC-002**: In a test matrix with one case per rule (P1, P2, R1–R9) for both definite and,
  where applicable, inconclusive conditions, every case produces the specified outcome.
- **SC-003**: Before implementation starts, no spec is ever left Ready while any rule fails
  definitely, and none is set to Ready or Completed without passing the corresponding rules.
- **SC-004**: For specs recorded as Ready or Completed, checking off any number of tasks
  during implementation causes zero transitions to Draft.
- **SC-005**: Rerunning the evaluation with no repository changes causes zero writes.
- **SC-006**: When evaluation reaches R7, every malformed dependency declaration,
  including the former JSON-array form, is reported with a diagnostic; none is silently
  treated as "no dependencies".

## Assumptions

- This feature supersedes the readiness and lifecycle decisions of
  [009](../009-portable-readiness-revalidation/spec.md) and
  [010](../010-simplify-factory-status/spec.md) where they conflict: 010's FR-003 (use 009's
  rules), FR-004 (no promotions from the public command), and its rule that Status does not
  promote Draft or reopen Completed, and its rule that only a targeted spec's Status may
  change (superseded by dependent correction in FR-009). 010's command surface, target
  resolution, and one-result-per-target behavior still apply.
- Existing generation baselines from 009 remain valid evidence.
- Implementation has started when `tasks.md` has at least one checked task; Factory reads this
  from the repository, not from an Implement run.
- Analyze still produces no artifact of its own; the record is Factory evidence stored with the
  other evidence.
- Spec discovery scope and project-relative spec identities follow 009.
- A spec reaching Completed through P2 without an Implement run is accepted, because Status is
  derived from repository state only.

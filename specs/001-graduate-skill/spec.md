# Feature Specification: Graduate Skill

**Feature Branch**: `main`

**Created**: 2026-12-15

**Status**: Completed

**Input**: User description: "a graduate skill as part of the extension that runs a speckit workflow (skill artifact). the workflow will covers the clarify > plan > task > analyze from in an automated way. the skill handles potential user interaction thruout the workflow. important; the workflow must not go into the usual speckit workflow folder but lives in the skill folder and is addressed by speckit using the path option"

## Clarifications

### Session 2026-12-15

- Q: Where must the graduate workflow be located? → A: In the folder where the graduate skill is located, never in the usual Spec Kit workflows folder or anywhere else under `.specify/`.
- Q: What should graduate do for integrations that don't install skills as folders? → A: The initial skills-folder-wide support decision was superseded by the Copilot-only decision below.
- Q: Which severity of analysis findings marks the feature as not ready for implementation? → A: Superseded by the CRITICAL-and-HIGH decision below.
- Q: How do clarification questions reach the user when workflow steps run headless? → A: Each Clarify round uses two passes: the first pass only lists questions, the run pauses so the skill can ask the user, and the second pass applies the answers. Rounds repeat as decided below.
- Q: May headless workflow steps auto-approve tools? → A: Only after the skill tells the user and gets explicit consent before starting the run.
- Q: Is the extension's own install copy under `.specify/extensions/` acceptable? → A: Yes, as the source the skill folder's copy is made from; the workflow is never run from there.
- Q: What happens when graduation is re-run over an existing plan or tasks? → A: The skill asks the user to confirm regeneration first; declining stops without changes.
- Q: Which integrations does graduate support? → A: Only the Copilot integration installed with skills as folders, with Copilot CLI available; any other integration is reported as unsupported.
- Q: If you cancel or decline to answer a required question, should Graduate leave the run paused so you can answer later, or end it? → A: Leave the same run paused, preserve completed work, and report its run ID and how to resume.
- Q: Should Graduate drive the specification to ready-to-implement instead of running each phase once? → A: Yes. Clarify repeats until a discovery pass finds no questions. After Analyze, blocking findings are remediated and the affected phases and Analyze run again until no blocking findings remain.
- Q: Which analysis findings block readiness and trigger remediation? → A: CRITICAL and HIGH findings; MEDIUM and LOW are reported only.
- Q: How are decisions that arise during remediation answered? → A: By the user, using the same pause and resume of the same run as any other required decision.
- Q: How many rounds may each loop run before Graduate stops? → A: At most 5 Clarify rounds and 5 remediation rounds; reaching a limit stops the run as not ready and reports what remains.
- Q: Should Graduate split into a parent workflow that runs the retry loop and a child workflow that runs Clarify through Analyze? → A: No. Keep one workflow in the skill folder that runs every round in a single run; no child workflow is registered, called or started per round.

## User Scenarios & Testing *(mandatory)*

**Graduate workflow**

The phases run in order; each follows the same rules for required decisions and failures.

```mermaid
flowchart TD
    start([Invoke Graduate for an existing specification]) --> preflight{"Prerequisites met and required confirmations given?"}
    preflight -->|No| notStarted([Report why the workflow did not start])
    preflight -->|Yes| bundled["Start the workflow bundled with the skill"]
    bundled --> phases

    subgraph phases["Phase order"]
        direction TB
        clarify["Clarify round: read-only discovery, then apply answers"] --> clarifyCheck{"Discovery found questions?"}
        clarifyCheck -->|"Yes, round limit not reached"| clarify
        clarifyCheck -->|No| plan["Plan"]
        plan -->|Plan complete| tasks["Tasks"]
        tasks -->|Tasks complete| analyze["Analyze"]
        analyze --> readiness{"CRITICAL or HIGH findings in the analysis report"}
        readiness -->|"One or more, remediation limit not reached"| remediate["Remediate: route findings to the earliest affected phase"]
        remediate -->|Specification findings| clarify
        remediate -->|Plan findings| plan
        remediate -->|Task findings| tasks
    end

    readiness -->|None| ready([Ready for implementation])
    readiness -->|Count unavailable| unknown([Readiness unknown])
    clarifyCheck -->|"Yes, round limit reached"| limit([Not ready: limit reached; report what remains])
    readiness -->|"One or more, remediation limit reached"| limit

    phases -.-> handling
    subgraph handling["Decision and failure handling within each phase"]
        outcome{"Phase outcome"}
        outcome -->|Complete| advance["Advance without a prompt"]
        outcome -->|Structured decision needed| pause["Pause and show the question and any choices"]
        pause -->|User answers| resume["Resume the same run with the exact answer"]
        pause -->|User cancels or declines| pending["Keep the run paused; report its ID and how to resume"]
        pending -->|User returns and answers| resume
        resume --> continuePhase["Continue the requesting phase; Clarify applies answers in pass two"]
        continuePhase --> outcome
        outcome -->|Failure, interruption or unstructured request| stopped["Stop, preserve completed work and report the blocker and next step"]
    end
```

Confirmations include consent to automatic tool approval and, when existing plans or tasks are
present, consent to regenerate them. In a Clarify round, the second pass is skipped when
discovery finds no questions, which also ends the Clarify loop. Each loop runs at most 5 rounds.
On completion, Graduate reports the artifacts and findings; MEDIUM and LOW findings do not
block readiness.

### User Story 1 - Graduate a specification (Priority: P1)

An extension user starts the graduate skill for an existing feature specification. The skill
starts its bundled workflow, which progresses through clarification, planning, task generation
and cross-artifact analysis in that order. The user receives the outcome and knows whether the
feature is ready for implementation.

**Why this priority**: Automating this sequence is the feature's primary value.

**Independent Test**: Start the skill for a suitable specification that needs no clarification;
confirm that the four phases run in order, the expected artifacts are available and the outcome
reflects the analysis.

**Acceptance Scenarios**:

1. **Given** an existing feature specification with no unresolved ambiguities, **When** the user
   starts the graduate skill, **Then** it runs clarification, planning, task generation and
   analysis in that order and reports the resulting artifacts and readiness.
2. **Given** a Clarify round's answers introduce new ambiguities, **When** that round ends,
   **Then** another Clarify round runs, and planning starts only after a discovery pass finds
   no questions.
3. **Given** the analysis reports CRITICAL or HIGH findings, **When** the remediation limit has
   not been reached, **Then** the workflow returns to the earliest affected phase, runs
   every following phase and Analyze again, and reports ready only once no CRITICAL or HIGH
   findings remain.
4. **Given** a Clarify or remediation limit is reached with questions or blocking findings
   remaining, **When** the workflow ends, **Then** the skill reports the feature as not ready
   and lists the remaining questions or findings.
5. **Given** the workflow is running in a consumer project with the extension installed, **When**
   the skill starts the workflow, **Then** it uses the workflow bundled with the skill rather than
   requiring a separately installed project workflow.

---

### User Story 2 - Answer questions during graduation (Priority: P2)

A user is asked for input when a workflow phase needs a decision. The skill presents the relevant
question and choices, accepts the user's response and continues the same workflow with that
response rather than asking the user to run individual phases manually.

**Why this priority**: Clarification and other required interactions must remain under the user's
control while the surrounding sequence is automated.

**Independent Test**: Exercise a required decision in Clarify, Plan, Tasks and Analyze. Verify
that each structured request pauses the run and its requesting phase receives the unchanged
answer when the same run resumes. Separately verify that cancellation leaves the run paused
and that an unstructured request stops dependent work and reports a blocker.

**Acceptance Scenarios**:

1. **Given** Clarify, Plan, Tasks or Analyze needs a user decision, **When** the workflow pauses
   with a structured request, **Then** the skill names the requesting phase, presents the
   question and any available choices, and waits for an answer.
2. **Given** the user answers a pending question, **When** the skill resumes the same run,
   **Then** it forwards the user's exact response to that request and the requesting phase
   receives it before dependent work proceeds.
3. **Given** a user declines to answer or cancels a required question, **When** the skill stops
   asking, **Then** the run stays paused, no dependent work proceeds, completed artifacts are
   preserved, and the skill reports what remains incomplete, the run ID and how to resume.
4. **Given** a phase cannot proceed without a decision but supplies no usable structured
   request, **When** the skill handles that outcome, **Then** it reports the blocked phase and
   an actionable next step without guessing an answer or proceeding with dependent work.

---

### User Story 3 - Recover from an interrupted or failed run (Priority: P3)

When a prerequisite is missing or a phase fails, the user sees what stopped, what was completed
and how to proceed without losing completed work.

**Why this priority**: Explicit, recoverable failures make the automation safe to use on real
feature artifacts.

**Independent Test**: Force a phase to fail and verify that later phases do not run, existing
artifacts remain available and the user receives actionable recovery information.

**Acceptance Scenarios**:

1. **Given** a required specification or workflow prerequisite is missing, **When** graduation is
   requested, **Then** the skill identifies the missing prerequisite and does not start dependent
   phases.
2. **Given** a phase fails or the run is interrupted, **When** the skill reports the outcome,
   **Then** it identifies the affected phase, preserves completed artifacts and indicates how the
   user can continue or retry.

### Edge Cases

- If clarification finds nothing to ask, the workflow proceeds to planning without a redundant
  user prompt.
- While a required question is unanswered, dependent work does not run. Cancelling or
  declining to answer is not a response and leaves the pending question available for resume.
- If a phase needs a decision but does not expose a usable structured request, report that
  phase as blocked. Do not infer a question, choices or an answer from free-form output.
- If planning or task generation fails, subsequent phases must not execute.
- If analysis completes with CRITICAL or HIGH findings, the feature remains unready for
  implementation even though the analysis phase ran successfully; remediation runs if its
  limit has not been reached.
- If remediation repeats the same blocking findings, each attempt still counts toward the
  limit, so the run cannot loop indefinitely.
- Regenerating the plan or tasks during remediation is covered by the run's consent to regenerate
  and does not require another confirmation.
- If existing feature artifacts are present, they must not be silently discarded or overwritten
  in a way that loses user work.
- If the bundled workflow cannot be located or started, the skill reports the problem rather
  than falling back to an unrelated project workflow or a copy under `.specify/`.
- If the project's integration is not Copilot installed with skills as folders, graduate reports
  that it is unsupported rather than running.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The extension MUST provide a user-invocable graduate skill for an existing feature
  specification in a consumer project.
- **FR-002**: The skill MUST run a Spec Kit workflow that performs clarification, planning, task
  generation and cross-artifact analysis in that order, using the existing Spec Kit capabilities.
- **FR-003**: The workflow MUST be located in the folder where the graduate skill is located and
  MUST be run only from there, by passing its local YAML file path as the workflow source to Spec
  Kit. It MUST NOT be installed in the usual Spec Kit workflows folder. The extension's own install
  copy under `.specify/extensions/` is accepted only as the source of the skill folder's copy and
  MUST NOT be run directly. Graduate MUST use this single workflow for every Clarify and
  remediation round; it MUST NOT register, call or start a separate child workflow.
- **FR-013**: Graduate MUST be supported only for the Copilot integration installed with skills as
  folders, with Copilot CLI available. For any other integration or layout, the skill MUST report
  clearly that graduate is unsupported and MUST NOT run the workflow from an alternative location.
- **FR-004**: A required decision in Clarify, Plan, Tasks or Analyze MUST pause the workflow
  with a structured request identifying the requesting phase, the question and available choices
  (if any). The skill MUST present those details, wait for the user, and resume the same run with
  the user's exact answer or selected choice attached to that request. The requesting phase MUST
  receive the response before dependent work proceeds. Decisions raised during remediation follow
  the same rule. Each Clarify round MUST use two passes: the first only identifies questions; if
  there are any, the run pauses for answers and the second pass applies them. Clarify rounds MUST
  repeat until a discovery pass finds no questions, for at most 5 rounds, before planning starts.
- **FR-005**: The workflow MUST NOT invent an answer or bypass a required decision. If the user
  cancels or declines to answer a structured request, the skill MUST leave the run paused with
  the request pending and report the run ID and how to resume it.
- **FR-006**: If a Clarify discovery pass finds no questions, the workflow MUST end the Clarify
  loop and proceed to planning without a continue-only prompt.
- **FR-007**: A successful run MUST make the resulting specification, plan, tasks and analysis
  outcome available to the user and report whether CRITICAL or HIGH findings block
  implementation.
- **FR-008**: A missing prerequisite, failed phase, unresolved required input or interruption MUST
  prevent dependent phases from proceeding. The skill MUST report the blocker, completed work
  and an actionable way to continue or retry. If a phase reports that it needs a decision but
  supplies no usable structured request, the skill MUST stop and name the blocked phase, report
  the run ID if available, and explain how to address the decision before retrying. It MUST NOT
  infer a prompt or response from free-form output or resume automatically.
- **FR-009**: Graduation MUST preserve existing user work and completed artifacts on failure or
  interruption and MUST NOT silently discard or overwrite user-owned content. If a plan or task
  list already exists for the feature, the skill MUST ask the user to confirm regeneration before
  running; declining stops without changes.
- **FR-010**: The skill and its workflow MUST work from the installed extension without depending
  on this repository's development environment or a separately installed project workflow.
- **FR-011**: The workflow MUST end only after an Analyze run reports no CRITICAL or HIGH
  findings, after a loop limit is reached, or after the run stops as required by FR-008.
  Specification creation, implementation, commit, push and release are outside this feature's
  automated sequence.
- **FR-012**: CRITICAL and HIGH findings from analysis MUST be reported as blocking
  implementation readiness; a completed analysis alone MUST NOT be reported as readiness. MEDIUM
  and LOW findings MUST be reported but do not block readiness or trigger remediation.
- **FR-015**: When Analyze reports CRITICAL or HIGH findings, the workflow MUST remediate them by
  returning to the earliest affected phase: Clarify for specification findings, Plan for plan
  findings, or Tasks for task findings. It MUST provide the findings to that phase, then rerun
  each following phase and Analyze. A remediation round MUST NOT skip a later phase. Returning
  to Clarify runs one Clarify round that resolves the findings in the specification, asking the
  user only when a fix needs a decision; that round's Analyze reports anything still unresolved.
- **FR-016**: Remediation MUST run at most 5 rounds. If the Clarify or remediation limit is
  reached while questions or blocking findings remain, the workflow MUST stop. The skill MUST
  report the feature as not ready, list the remaining questions or findings, and preserve all
  artifacts.
- **FR-014**: Before starting a run, the skill MUST tell the user that workflow steps run headless
  with automatic tool approval and MUST start only after the user's explicit consent; declining
  stops without changes.

### Key Entities

- **Feature specification**: The existing description of the feature to be graduated.
- **Graduate workflow**: The skill-bundled sequence of four Spec Kit phases, their Clarify and
  remediation loops, and their outcomes.
- **Round**: One Clarify iteration, or one remediation iteration from the earliest affected
  phase through Analyze, numbered within its loop and capped at 5.
- **Feature artifacts**: The specification, plan, tasks and analysis outcome associated with the
  selected feature.
- **User decision**: A question tied to its requesting phase and workflow run, with available
  choices when provided and the user's response when supplied.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In all successful acceptance runs, one graduate-skill invocation completes the
  four phases in the required order, including any Clarify and remediation rounds, without the
  user manually launching individual phases.
- **SC-002**: For each of Clarify, Plan, Tasks and Analyze, an acceptance run with a structured
  required decision pauses, resumes with the same run ID after the user answers, and delivers
  the unchanged response to the requesting phase before dependent work proceeds.
- **SC-003**: In all tested cases involving a missing prerequisite, phase failure, unstructured
  request or cancellation, dependent work does not proceed and the outcome identifies the blocker
  and next step. If a user cancels or declines to answer a structured request, the outcome also
  identifies the run as paused and includes the run ID and resume instructions.
- **SC-004**: In all acceptance runs, the feature is reported ready only when the final Analyze
  run reports no CRITICAL or HIGH findings; runs with only MEDIUM or LOW findings are reported as
  ready with those findings listed.
- **SC-006**: An acceptance run whose first Analyze reports a CRITICAL or HIGH finding performs
  remediation and reruns the affected phases and Analyze within the same run. An acceptance run
  whose Clarify answers raise a new question performs another Clarify round before planning. A
  run that reaches either 5-round limit stops as not ready and lists what remains.
- **SC-005**: A representative independent consumer project can complete a successful graduation
  using the installed extension without files from this development repository.

## Assumptions

- The user has an existing feature specification selected using the consumer project's normal
  Spec Kit feature-selection mechanism.
- Required Spec Kit capabilities and a compatible execution environment are available in the
  consumer project; missing prerequisites are reported rather than installed silently.
- Clarification may conclude that no questions are needed. Analysis itself only reports
  findings; changes to resolve them are made by the phase that remediation returns to.
- When a paused or failed run can be resumed, it resumes by its Spec Kit run ID without
  repeating completed steps; loop rounds are new steps, not repeats.

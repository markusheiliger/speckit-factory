# Data Model: Graduate Skill

**Feature**: [spec.md](spec.md)

The workflow coordinates existing project artifacts and Spec Kit run state; it introduces no
application database or new persistent domain data.

## Entities

### Feature Specification

- **Identity**: the feature selected by the consumer project's normal Spec Kit feature-selection
  mechanism.
- **Fields**: feature directory, `spec.md` path, current contents.
- **Validation**: the feature directory and specification must exist before dependent phases run.
- **Relationships**: associated with zero or one plan and task list during graduation.

### Feature Artifacts

- **Identity**: artifact type and path within the selected feature directory.
- **Fields**: specification, plan, tasks, analysis outcome and phase completion state.
- **Validation**: plan and tasks are outputs of their respective native phases; analysis runs
  only after clarification, planning and task generation complete in the current pass or round.
  A phase awaiting input is incomplete even if the command that requested the decision exited
  successfully.
- **Relationships**: artifacts belong to one feature specification and are produced in workflow
  order. A remediation round may regenerate the artifact it returns to and every later artifact.
- **Preservation**: pre-existing artifacts and completed phase outputs remain available if a
  later phase fails, the workflow pauses or a limit is reached. Regeneration within a run is
  covered by the pre-run regeneration confirmation.

### Round

- **Identity**: run ID, loop (`clarify` or `graduate`) and iteration index within that loop.
- **Fields**: loop, iteration index, phases run, decision gate used (if any), resulting outcome.
- **Validation**:
  - `clarify` loop: iterations 1–5 are answered rounds; iteration 6 only discovers. An
    iteration whose discovery returns no questions ends the loop.
  - `graduate` loop: iteration 1 is the first pass (Plan → Tasks → Analyze); iterations 2–6 are
    remediation rounds 1–5, each starting at the previous Analyze outcome's `route`. An
    iteration whose Analyze outcome has no CRITICAL or HIGH findings ends the loop.
  - The runner's `max_iterations` is 6 for both loops. Reaching it is not itself an error; the
    limit outcome is derived from the final phase outcomes.
- **Relationships**: a run has one Clarify loop and at most one Graduate loop; each round uses at
  most one gate per decision site.

### Analysis Outcome

- **Identity**: the Analyze step result of one Graduate loop iteration.
- **Fields**: `critical`, `high`, `medium`, `low` (non-negative integers); `findings` (each
  CRITICAL and HIGH finding with `id`, `severity`, `artifact` and `summary`); `route`; `report`
  (full native report text).
- **Validation**: `artifact` is `spec`, `plan` or `tasks`, the earliest artifact the finding
  affects. `route` is `clarify` if any finding affects `spec`, else `plan` if any affects
  `plan`, else `tasks`; it is `none` exactly when `critical` and `high` are both 0. The explicit
  `validate_analyze` step enforces `phase`, `outcome`, `route`, integer counts and route/count
  consistency on the effective outcome. The effective outcome comes from the continuation when
  Analyze asked a question in this iteration, and otherwise from Analyze itself. On violation,
  the step fails the run before the loop condition or any route branch reads the outcome.
- **Relationships**: the latest outcome decides whether the Graduate loop continues and where the
  next remediation round starts; its findings are passed to that phase.

### User Decision

- **Identity**: run ID, gate step ID and question ID within that gate.
- **Fields**: associated workflow run, requesting phase, gate step ID (equal to its verdict input
  name), answers input name, question ID, prompt, available choices (if supplied), response.
- **Validation**: the requesting phase is `clarify`, `plan`, `tasks` or `analyze`. Each
  pending gate has one or more questions with unique non-empty IDs and non-blank prompts.
  Choices, when supplied, are distinct non-empty strings. A response is absent until supplied
  by the user, then preserves the exact text or selected choice inside the payload
  `{"gate":"<gate id>","answers":{...}}`. No defaults, stale answers or substitutions. The
  control verdict is not a user response. A gate is approved at most once per run.
- **Gate pools**: `clarify_verdict_1..5`, `fix_spec_verdict_1..5`, `plan_verdict_1..6`,
  `tasks_verdict_1..6`, `analyze_verdict_1..6`; answers inputs `clarify_answers`,
  `fix_spec_answers`, `plan_answers`, `tasks_answers`, `analyze_answers`. Each decision takes the
  first gate in its pool whose choice is not `approve`. An exhausted Clarify pool records
  `clarify_limit`; any other exhausted pool fails the run.
- **Relationships**: a decision unblocks only the continuation of its requesting phase.

### Graduate Workflow Run

- **Identity**: Spec Kit workflow `run_id`.
- **Fields**: selected feature, current phase, current loop and round, status, active decision
  (if paused), completed artifacts, latest analysis outcome, `clarify_limit` marker, failure
  details.
- **Statuses**: created, running, paused, completed, failed or aborted, matching the workflow
  runner's externally reported lifecycle.
- **Transitions**:
  - created → running after inputs and prerequisites are valid;
  - running → paused when a valid decision request reaches its gate in any phase or round;
  - paused → paused on no answer, incomplete input, cancellation or refusal to answer;
  - paused → running on the same ID only after valid answers to all pending questions;
  - running → failed on a command failure, invalid or unstructured phase result (including a
    rejected Analyze outcome in `validate_analyze`), a second decision from a continuation, or an
    exhausted non-Clarify pool;
  - failed → running only on an explicit supported retry after correcting the blocker;
  - an actual runner abort → aborted (terminal), never inferred from a cancelled question;
  - running → completed when the Clarify limit is recorded, or when the Graduate loop ends
    because Analyze is clear or its 6th iteration finished.
- **Recovery**: a pause retains the active decision and completed artifacts. Failure details
  identify the blocked phase, round, completed work and corrective action. A resumed run continues
  the unfinished step without rerunning completed steps or iterations.
- **Readiness** (only for `completed`): ready when the final Analysis Outcome has `critical` and
  `high` equal to 0; not ready when `clarify_limit` is recorded (remaining questions listed) or the
  final Analysis Outcome still has CRITICAL or HIGH findings (findings listed); unknown when the
  run failed or did not finish, including a rejected Analysis Outcome; never reported as ready. MEDIUM and LOW findings are listed but do
  not block.

### Graduate Skill Installation

- **Identity**: the generated graduate skill folder in the consumer project.
- **Fields**: active integration, integration skills support, skill folder path, workflow
  resource path (`workflows/graduate.yml` inside the skill folder).
- **Validation**: the active integration must be Copilot installed with skills as folders, and
  the workflow resource must exist inside the skill folder. The workflow is run only from the
  skill folder, never from a path under `.specify/`.
- **Relationships**: one installation starts zero or more graduate workflow runs.

## Relationships

```text
Feature Specification 1 ── 0..1 Plan
Feature Specification 1 ── 0..1 Tasks
Feature Specification 1 ── 0..* Graduate Workflow Runs
Graduate Skill Installation 1 ── 0..* Graduate Workflow Runs
Graduate Workflow Run 1 ── 1..6 Clarify Rounds
Graduate Workflow Run 1 ── 0..6 Graduate Rounds ── 1 Analysis Outcome each
Graduate Workflow Run 1 ── 0..28 User Decisions
Graduate Workflow Run 1 ── 0..* Feature Artifacts
```

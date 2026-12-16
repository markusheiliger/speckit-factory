---

description: "Implementation tasks for the Graduate Skill feature"

---

# Tasks: Graduate Skill

**Input**: Design documents from `specs/001-graduate-skill/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`,
`contracts/graduate-skill.md`, `quickstart.md`

**Tests**: Automated tests are included because the constitution requires validation of
manifest and resource registration, meaningful behavior, failure cases and the existing suite.
Workflow behavior tests run a derived copy of `graduate.yml`. In that copy, each native `command`
step is replaced by a fixture dispatcher that reads the next outcome queued for that step. These runs are
**structural evidence**. The quickstart also requires a separate live Copilot consumer run as
**live evidence**. Neither kind of evidence substitutes for the other.

**Organization**: Tasks are grouped by user story and priority. Foundational work precedes all
stories; later stories build on the shared workflow and skill.

## Phase 1: Setup

**Purpose**: No repository setup is needed; the extension layout and Python test suite exist.

## Phase 2: Foundational

**Purpose**: Confirm and declare the supported Spec Kit baseline and provide the stub-workflow
test harness that later stories use.

- [X] T001 Verify that Spec Kit 1.4.8 supports every workflow feature used in `specs/001-graduate-skill/plan.md` (local YAML source, `do-while` with `max_iterations`, `if`, `gate`, `command` capture, `shell`, the `from_json`, `map`, `to_json`, `join` and `contains` filters, `specify workflow status --json` and `resume --input`). Set the verified minimum in `src/speckit-factory/extension.yml`, and add a focused compatibility assertion in `tests/test_extension.py`. If a required feature is missing at 1.4.8, update the baseline in `specs/001-graduate-skill/research.md` and `specs/001-graduate-skill/plan.md` before story work.
- [X] T002 Create the stub-workflow harness in `tests/graduate_harness.py` following the round-aware fixture design in `specs/001-graduate-skill/research.md`.
  - Derive a temporary consumer copy of `src/speckit-factory/workflows/graduate.yml`. Replace native command steps only, preserving step IDs and control flow. Dispatch fixtures from independent ordered queues per command site, including continuations. Persist cursors and an ordered dispatch log across resume; fail on missing or exhausted fixtures.
  - Keep payloads out of shell source. Invoke the test-only Python dispatcher through a quoted interpreter environment variable with the appropriate `cmd` or `sh` syntax. Emit ASCII-escaped JSON from fixture files, with a raw-output option for malformed and noisy fixtures. Verify both launchers in `tests/test_graduate_workflow.py` by checking two distinct captured results and their dispatch order, including quotes, Unicode, newlines and shell metacharacters.
  - Use piped stdin for `specify workflow run <path> --json` and `resume --input`. Return the run ID, status, executed steps, dispatch log and pending gate. If the required Spec Kit CLI is unavailable, skip with an explicit reason; never count a skip as passing.
  - For continuation stubs, bind the original `input.args` expression through the replacement shell step's `env`, using the runner to resolve it. Record the received value in the dispatch log, separately from stdout. Do not copy the expected answer or CLI resume arguments into the recorded observation.

**Checkpoint**: A verified compatibility floor is declared, and workflow behavior can be tested
without Copilot.

---

## Phase 3: User Story 1 - Graduate a specification (Priority: P1) — MVP

**Goal**: With consent, one invocation repeats Clarify until no questions remain. It then runs
Plan, Tasks and Analyze, and remediates CRITICAL or HIGH findings from the earliest affected
phase, up to 5 rounds. It runs from the skill-local workflow and reports accurate readiness.

**Independent Test**: In a clean Copilot skills consumer project, select a feature with no
Clarify questions, invoke Graduate and consent. Verify that each phase runs in order and the
expected artifacts are available. Verify that no continue-only gate appears, and that a clear
Analyze ends the run as ready without a remediation round. Using stub outcomes, verify each
route, the remediation limit and every invalid Analyze outcome.

### Implementation for User Story 1

- [X] T003 [P] [US1] Create the base workflow in `src/speckit-factory/workflows/graduate.yml`:
  - Declare metadata and inputs.
  - Add `clarify_loop` as a `do-while` with `max_iterations: 6` and a read-only `clarify_discover` step.
  - Add `graduate_loop` as a `do-while` with `max_iterations: 6` whose condition reads only an accepted Analysis Outcome.
  - In that loop, add the `fix_spec_discover`/`fix_spec_apply` steps guarded by `route` = `clarify`, Plan guarded by the first pass or `route` in `[clarify, plan]`, Tasks for any pass, and Analyze every iteration.
  - Pass `Analysis Outcome.findings` to the target phase in its `input.args`.
  - Use only fail-fast command steps and `shell` steps limited to `echo` and `exit`.
  - Advance only when `Feature Artifacts.phase completion state`, `Feature Artifacts.specification`, `Feature Artifacts.plan`, `Feature Artifacts.tasks` and `Feature Artifacts.analysis outcome` satisfy `specs/001-graduate-skill/data-model.md`.
  - Implement `Round.loop`, `Round.iteration index` and `Round.phases run` per their canonical definitions there.
- [X] T004 [US1] Add `validate_analyze` as the last step of each `graduate_loop` iteration in `src/speckit-factory/workflows/graduate.yml`. Use the probed expression from `specs/001-graduate-skill/research.md` (Remediation routing and outcome evaluation). It applies to the effective outcome, which is the Analyze continuation's result if Analyze asked a question in that iteration and Analyze's own result otherwise. It checks `Analysis Outcome.critical`, `Analysis Outcome.high`, `Analysis Outcome.route` and route/count consistency per `specs/001-graduate-skill/data-model.md`. On rejection, an `analyze_invalid` shell step runs `exit 1`. Neither the loop condition nor any route branch may read an outcome that this step has not accepted.
- [X] T005 [P] [US1] Create `src/speckit-factory/commands/graduate.md` as `speckit.speckit-factory.graduate`:
  - Require explicit consent before headless tool approval.
  - Resolve the workflow only through `Graduate Skill Installation.skill folder path` and `Graduate Skill Installation.workflow resource path` from `specs/001-graduate-skill/data-model.md`, then start it with `specify workflow run <path> --json`.
  - After a completed run, derive readiness from `Graduate Workflow Run.latest analysis outcome` and `Graduate Workflow Run.clarify_limit marker`, as one of ready, not ready (findings), not ready (clarification) or unknown.
  - List `Analysis Outcome.findings` with `Analysis Outcome.medium` and `Analysis Outcome.low` as non-blocking, and include `Analysis Outcome.report`.
  - Never report readiness merely because the loop ended or the run completed.
- [X] T006 [US1] Register the graduate skill in `src/speckit-factory/extension.yml` with its namespaced command file, its `workflows/graduate.yml` resource, four native command dependencies and the required Copilot CLI. Do not register or install the workflow under `.specify/workflows/`.
- [X] T007 [US1] Add packaging and structure tests in `tests/test_extension.py`:
  - Command namespace, resource existence and package inclusion.
  - Both loops declare `max_iterations: 6`.
  - The phase order and the guards for the first pass and each route.
  - `validate_analyze` is the last body step of `graduate_loop`, and its `else` branch exits non-zero.
  - Shell steps use only `echo` and `exit`.
- [X] T008 [US1] Add stub-outcome tests in `tests/test_graduate_workflow.py` using `tests/graduate_harness.py`:
  - **Clear first Analyze**: completes with no remediation steps.
  - **`route: plan`**: reruns Plan, Tasks and Analyze but not the fix step.
  - **`route: tasks`**: reruns only Tasks and Analyze.
  - **`route: clarify`**: runs the fix step, then Plan, Tasks and Analyze.
  - **Persistent HIGH**: completes after 6 `graduate_loop` iterations, and the latest outcome still blocks.
  - **Invalid outcomes**: each of these ends `failed` at `validate_analyze`, before any further round or post-loop step:
    - missing `critical` or missing `high`;
    - a string, negative, float, boolean, null, list or object count;
    - an unknown route;
    - `route: none` with blocking counts;
    - a non-`none` route with zero counts.
  - **Progress text before the JSON**: fails at `from_json`.

**Checkpoint**: A consented graduation runs from the skill folder, routes remediation correctly,
stops at its limit, rejects every invalid Analyze outcome, and reports readiness only from a
clean final Analyze.

---

## Phase 4: User Story 2 - Answer questions during graduation (Priority: P2)

**Goal**: A structured decision in any phase or round pauses the same run on a gate that has
never been approved. The skill forwards the user's exact answers to a continuation of the
requesting phase before dependent work proceeds. The Clarify loop repeats until no questions
remain.

**Independent Test**: For each of Clarify, a Clarify fix round, Plan, Tasks and Analyze, a
structured question pauses at the next unused gate of its pool. An answer resumes the same run
and reaches the requesting phase unchanged. An earlier approval never releases a later round.
Cancelling leaves the gate pending. Exhausting the Clarify pool reports not ready (clarification).

### Implementation for User Story 2

- [X] T009 [US2] Extend `src/speckit-factory/workflows/graduate.yml` with phase-tagged JSON outcomes and gate pools:
  - **Captured outcomes**: capture phase-tagged JSON outcomes for every phase.
  - **Clarify passes**: `clarify_discover` stays read-only. If it returns questions, pause, then run `clarify_apply` with the answers. If it returns none, skip both and end the loop.
  - **Gate pools**: declare `clarify_verdict_1..5`, `fix_spec_verdict_1..5`, `plan_verdict_1..6`, `tasks_verdict_1..6` and `analyze_verdict_1..6`. Each gate ID equals its verdict input name, and each input has an empty default. Select gates with a nested `if` chain that takes the first gate whose choice is not `approve`.
  - **Answer inputs**: declare `clarify_answers`, `fix_spec_answers`, `plan_answers`, `tasks_answers` and `analyze_answers`.
  - **Continuations**: rerun only the requesting phase, passing the answer payload. A continuation that requests a second decision fails the run.
  - **Exhausted pools**: an exhausted Clarify pool records the `clarify_limit` marker, and later phases are skipped. Any other exhausted pool fails the run.
  - **Canonical fields**: implement `User Decision.associated workflow run`, `User Decision.requesting phase`, `User Decision.gate step ID`, `User Decision.answers input name`, `User Decision.question ID`, `User Decision.prompt`, `User Decision.available choices`, `User Decision.response`, `Round.decision gate used`, `Round.resulting outcome` and `Graduate Workflow Run.clarify_limit marker` per their canonical definitions in `specs/001-graduate-skill/data-model.md`.
- [X] T010 [P] [US2] Update `src/speckit-factory/commands/graduate.md` to mediate decisions:
  - Implement the `User Decision` and `Graduate Workflow Run` fields cited below using their canonical definitions in `specs/001-graduate-skill/data-model.md`.
  - **Read the pause**: read the JSON run and status output. Identify the paused `Graduate Workflow Run.run_id`, `User Decision.requesting phase`, `Graduate Workflow Run.current loop and round` and the pending `User Decision.gate step ID`.
  - **Present the question**: present each `User Decision.prompt` and its `User Decision.available choices` unchanged.
  - **Collect answers**: collect one exact string per `User Decision.question ID`, and validate choice membership.
  - **Resume**: resume the same run with that gate's `approve` verdict and the answers payload `{"gate":"<gate id>","answers":{...}}` in its `User Decision.answers input name`.
  - **Decline or cancel**: send neither a verdict nor a resume. This preserves `Graduate Workflow Run.status` as paused with its `Graduate Workflow Run.active decision`.
  - **Before resuming**: recheck the run and `Graduate Workflow Run.selected feature`, and allow only one active resume per run ID.
  - **Not ready (clarification)**: when the `clarify_limit` marker is set, report not ready (clarification) and list the remaining questions.
- [X] T011 [US2] Add gate-pool structure tests in `tests/test_extension.py`:
  - Exactly 28 gates across the five pools, with the stated sizes.
  - Each gate ID equals its declared verdict input, which has an empty default.
  - The answers inputs are declared.
  - No gate ID is reused.
  - Each pool's `if` chain checks gates in ascending order.
  - The continuation of each site reads only its own answers input.
- [X] T012 [US2] Add stub-outcome decision tests in `tests/test_graduate_workflow.py` using `tests/graduate_harness.py`:
  - **Clarify, one question per round**: the run pauses at `clarify_verdict_1`, `_2` and `_3` on the same run ID, and each answer is approved only once.
  - **Clarify limit**: after 5 answered rounds, the 6th discovery completes the run with the `clarify_limit` marker and no Plan step.
  - **Other decision sites**: a decision in the fix step, Plan, Tasks or Analyze pauses at the first gate of its pool. After that pool's first gate has been approved, a decision in a later round pauses at the second gate.
  - **Answer payload**: read the continuation's received `input.args` from the dispatcher log, not from saved resume inputs or the gate verdict. Decode the answer payload and compare its gate ID, question IDs and strings to the submitted values, including an exact selected choice and free text with `A=B & 'quoted'`, newlines, doubled spaces, leading and trailing spaces, and Unicode. Assert that the requesting continuation received it before any dependent dispatch; this proves stub transport only.
  - **Effective Analyze outcome**: run the four regressions in `specs/001-graduate-skill/quickstart.md#effective-analyze-outcome-regression` through a real workflow gate and same-ID resume. An invalid continuation fails before remediation; a clear one ends without remediation. A blocking continuation routes to Plan once, then a later direct clear result stops the loop despite the stale continuation. Repeat with an invalid direct result; it must fail validation without a third round or post-loop step. Assert status, dispatch order and counts.
  - **Cancel**: cancelling without a resume leaves the same gate pending.
  - **Second decision**: a continuation that requests a second decision fails the run.
  - **Exhausted non-Clarify pool**: fails the run.

**Checkpoint**: Every structured request in any phase or round pauses on an unused gate and
delivers the user's unchanged answer before dependent work; the Clarify loop repeats until clear
or limited.

---

## Phase 5: User Story 3 - Recover from an interrupted or failed run (Priority: P3)

**Goal**: Unsupported installations, cancellation, phase failures, invalid outcomes and
unstructured requests preserve recoverable state and give actionable guidance.

**Independent Test**: Run each of these in a separate consumer project:
- missing feature, workflow or CLI;
- a non-Copilot integration with skills enabled;
- Copilot with skills disabled;
- declined regeneration;
- a cancelled decision;
- malformed or truncated output;
- a rejected Analyze outcome;
- a failed phase.

Verify that no dependent phase runs. Paused questions remain resumable, and terminal aborts are
distinguished. Blockers identify the phase, round, run ID and recovery action.

### Implementation for User Story 3

- [X] T013 [US3] Add preflight and regeneration-confirmation handling in `src/speckit-factory/commands/graduate.md`:
  - Require `Feature Specification.feature directory` and `Feature Specification.spec.md path`.
  - Require `.specify/integration.json` to have `Graduate Skill Installation.active integration` set to `copilot` and `Graduate Skill Installation.integration skills support` set to true.
  - Require Copilot CLI and the `Graduate Skill Installation.workflow resource path`.
  - Before replacing an existing `Feature Artifacts.plan` or `Feature Artifacts.tasks`, ask for confirmation. That confirmation also covers regeneration by remediation rounds.
  - Use the canonical definitions in `specs/001-graduate-skill/data-model.md`.
- [X] T014 [US3] Extend outcome handling in `src/speckit-factory/commands/graduate.md`:
  - Use the canonical definitions in `specs/001-graduate-skill/data-model.md` for the `Graduate Workflow Run` fields cited below.
  - Distinguish the `Graduate Workflow Run.status` values `paused`, `failed`, `aborted` and `completed`.
  - Keep cancelled questions paused rather than rejecting their gate, and treat an actual runner abort as terminal.
  - Report `Graduate Workflow Run.current phase`, `Graduate Workflow Run.current loop and round`, `Graduate Workflow Run.run_id`, `Graduate Workflow Run.completed artifacts` and `Graduate Workflow Run.failure details`.
  - For a failure at `validate_analyze` or `from_json`, report readiness as unknown, never ready.
  - Missing, malformed, mismatched, truncated or prose-only phase results must block dependent steps and readiness, with corrective instructions.
- [X] T015 [US3] Extend `tests/test_extension.py` with static checks that `src/speckit-factory/commands/graduate.md` instructs Copilot to enforce the Copilot skills preflight, report missing prerequisites, request regeneration consent, leave cancelled decisions pending, distinguish terminal aborts and run statuses, and report unknown readiness for rejected Analyze output.
  - In `tests/test_graduate_workflow.py`, use stub runs to verify that command errors and invalid, truncated or unstructured output block dependent phases. Do not treat Markdown checks or stub runs as evidence that Copilot followed the skill instructions; verify user-facing behavior in T018.

**Checkpoint**: Unsupported, paused, failed and aborted outcomes are distinct, preserve completed
artifacts, and never imply successful graduation or readiness.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Document the user contract, run automated tests and validate the installed package
in a representative consumer.

- [X] T016 [P] Document in `src/speckit-factory/README.md`:
  - Copilot skills-only support and the Spec Kit minimum version.
  - The local workflow resource.
  - Consent.
  - The Clarify loop and remediation loop with their 5-round limits.
  - CRITICAL and HIGH blocking, and remediation routing.
  - Structured decisions and exact answer forwarding.
  - Resumable cancellation.
  - Failures for invalid outcomes and unstructured requests.
  - Privacy of captured output.
  - The four readiness states.
- [X] T017 [P] Run the complete repository test suite with `python -m unittest discover -s tests`, which covers `tests/test_extension.py` and `tests/test_graduate_workflow.py`. Confirm that all tests pass, and confirm that no harness test was skipped on a machine with Spec Kit at the verified minimum.
- [X] T018 Run every scenario in `specs/001-graduate-skill/quickstart.md` in an independent, clean Copilot skills consumer project, and record live and structural evidence separately in `specs/001-graduate-skill/quickstart.md`. Delivery is blocked until live evidence covers all of the following:
  - **SC-002**: a decision pauses and resumes the same run with the exact answer in Clarify, Plan, Tasks and Analyze.
  - **SC-006**: at least two consecutive Clarify rounds, each pausing on its own gate.
  - **SC-006**: a remediation round for a live HIGH or CRITICAL finding that reruns the routed phases and a following Analyze.
  - **Fix round**: a decision during a fix round, paused at `fix_spec_verdict_1`.

  Verify the user-facing preflight, consent, cancellation, abort and failure reporting from T015 in the consumer scenarios; static prompt checks cannot establish that behavior. Keep any untriggered scenario marked unverified. Do not count static or stub evidence as live evidence. Leave T018 incomplete, and delivery blocked, while any required live scenario remains unverified.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No tasks; repository structure exists.
- **Foundational (Phase 2)**: T001 declares the baseline; T002 depends on T001. Both block all
  user stories.
- **US1 (Phase 3)**: T003 ∥ T005 after T002; T004 follows T003 (same file); T006 requires T003 and
  T005; T007 and T008 validate after T004 and T006.
- **US2 (Phase 4)**: Depends on US1. T009 (workflow) ∥ T010 (skill); T011 after T009; T012 after
  T009 and T010.
- **US3 (Phase 5)**: Depends on US2. T013 → T014 (same file); T015 after T014.
- **Polish (Phase 6)**: T016 ∥ T017 after all story tasks; T018 depends on everything.

### User Story Dependencies

- **US1 (P1)**: Depends on T001–T002; delivers the MVP (loops, routing, validation, readiness).
- **US2 (P2)**: Builds on US1's workflow and skill; adds gate pools and decision mediation.
- **US3 (P3)**: Builds on US2's paused-run contract; adds preflight and recovery reporting.

Stories are sequential because they evolve the same workflow and skill files; each has its own
independent acceptance test.

### Parallel Opportunities

- T003 ∥ T005
- T009 ∥ T010
- T016 ∥ T017

---

## Parallel Example: User Story 1

```text
Task: "T003 Create the looped base workflow in src/speckit-factory/workflows/graduate.yml"
Task: "T005 Create the consented graduate skill with readiness reporting in src/speckit-factory/commands/graduate.md"
```

## Parallel Example: User Story 2

```text
Task: "T009 Add phase-tagged outcomes and gate pools in src/speckit-factory/workflows/graduate.yml"
Task: "T010 Mediate exact user decisions and resume by run ID in src/speckit-factory/commands/graduate.md"
```

## Parallel Example: User Story 3

No safe parallel pair: T013 and T014 update the same skill file, and T015 checks their
instructions and structural failure handling before T018 verifies live behavior.

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete T001–T002.
2. Complete T003–T008.
3. Validate a consented, no-question graduation and the stub route, limit and invalid-outcome
   tests.
4. Do not treat the feature as ready for delivery until T009–T018 pass. T018 requires live
   decision/resume evidence for all four phases, live repeated Clarify rounds and a live
   remediation round. Any unverified item leaves T018 incomplete and blocks delivery.

### Incremental Delivery

1. US1 establishes packaging, both loops, routing, outcome validation and readiness.
2. US2 adds gate pools, structured questions and exact-answer continuation in every round.
3. US3 adds preflight, cancellation, invalid-output and recovery reporting.
4. Polish documents the contract and validates the package and consumer project.

## Notes

- Every task uses the required checkbox, sequential ID, applicable parallel and story labels,
  and a concrete repository path.
- `data-model.md` is canonical for constrained fields; implementing tasks cite them by exact
  `Entity.field`.
- T018 replaces the former T015 as the blocking live acceptance task; its blocking rule is unchanged
  and extends to SC-006.

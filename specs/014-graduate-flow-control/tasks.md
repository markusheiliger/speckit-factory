# Tasks: Graduate Flow Control and Per-Repository Consent

**Input**: Design documents from `specs/014-graduate-flow-control/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Requested by the spec (FR-025 to FR-027, SC-001, SC-002, SC-007). Test tasks come before
the implementation they cover in each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (US1–US4)

## Path Conventions

Extension source in `src/factory/`, tests in `tests/`, help in `docs/`, contributor guide in
`CONTRIBUTING.md`. Run tests with `python -m unittest discover -s tests -p "<module>.py"`.

---

## Phase 1: Setup

**Purpose**: Register the controller and give it its command-line skeleton.

- [X] T001 Add `workflows/graduate.py` to the `speckit.factory.graduate` resources (alongside `workflows/graduate.yml` and `workflows/phase.py`) in src/factory/extension.yml, and update the expected resource list in `GraduateManifestTests` in tests/test_extension.py
- [X] T002 Create the controller skeleton in src/factory/workflows/graduate.py: subcommand dispatch for `consent status|grant|revoke`, `status`, `answer`, `begin`, `next`, `record`, `end`; one JSON object on stdout; exit `0`, or `1` with `{"error", "kind"}` using the failure kinds in contracts/controller-cli.md; UTF-8 stdout and stderr; atomic write helper (temporary file then rename)

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: Local storage, graduation state, lease, file-based phase exchange and the new
workflow shape. Every story depends on this phase.

- [X] T003 Implement the self-ignoring local folder `.specify/factory/local/` (created with its own `.gitignore` containing `*`) and the per-feature graduation folder `graduate/<feature-key>/` (readable slug plus short hash of the project-relative feature path) in src/factory/workflows/graduate.py, per research.md R8
- [X] T004 Implement graduation state load, strict validation and save in src/factory/workflows/graduate.py for data-model.md `Graduation state` fields `schema`, `feature`, `regenerate_confirmed`, `next`, `clarify_answered`, `remediation_round`, `findings`, `pending`, `answers`, `in_flight`, `last_analyze`, `failure`, `result`, `history`; unknown keys or out-of-range values raise `state_invalid`; a state with `result` set is archived when a new graduation starts (data-model.md Lifecycle)
- [X] T005 Implement the lease in src/factory/workflows/graduate.py for data-model.md `Lease.holder` and `Lease.renewed_at`: exclusive create for a given or generated holder, renew and release only by the same holder, takeover after 20 minutes without renewal, injectable clock (research.md R7)
- [X] T006 [P] Change src/factory/workflows/phase.py to read the request file named by `GRADUATE_REQUEST` (data-model.md `Phase request.phase`, `Phase request.prompt`, `Phase request.outcome`) and write the validated outcome to `Phase request.outcome` as well as stdout; write launcher failures (Copilot missing, non-zero exit, timeout, unparsable output) as an `error` outcome and exit `0`, exiting non-zero only when the outcome file cannot be written; keep JSONL parsing, the `SPECKIT_COPILOT_ALLOW_ALL_TOOLS` / `SPECKIT_ALLOW_ALL_TOOLS` handling and failed-phase Status evaluation unchanged (contracts/controller-cli.md, Phase launcher changes)
- [X] T007 [P] Extend tests/test_graduate_phase.py for the request and outcome files: request read, outcome written only after validation, each launcher failure written as an `error` outcome with exit `0`, missing or malformed request rejected
- [X] T008 [P] Update `test_installed_graduate_captures_success_and_evaluates_managed_failure` in tests/test_status_consumer.py for the request-file launcher (contracts/controller-cli.md, Phase launcher changes): write a request file and set `GRADUATE_REQUEST` instead of `GRADUATE_PHASE` and `GRADUATE_ARGS`; on success expect the terminal outcome in the outcome file and on stdout; on a native failure expect an `error` outcome in the outcome file with exit `0`, and keep the checks that Status falls back to Draft and the verified Analyze record is unchanged
- [X] T009 Rewrite src/factory/workflows/graduate.yml to the shape in contracts/controller-cli.md: inputs `feature`, `regenerate` and `holder`; steps `begin`, `drive` (`do-while`, `max_iterations: 64`, body `decide`, `run` → `phase`, `record`), `end`; shell steps through `python3 -c` with `runpy` and `SPECKIT_WORKFLOW_DIR`; no gates and no answer inputs; bump the workflow `version`
- [X] T010 Implement `begin` (consent check placeholder for T030, lease acquire for the `holder` input or a generated token, state create or load, clear a stale data-model.md `Graduation state.in_flight`, `regenerate_unconfirmed` when a new graduation finds `plan.md` or `tasks.md` without `--regenerate confirmed`, returns `holder`) and `end` (release the lease) in src/factory/workflows/graduate.py
- [X] T011 [P] Change tests/graduate_dispatch.py to read `GRADUATE_REQUEST`, log the request, and write the queued outcome to the request's outcome file as well as stdout
- [X] T012 Rewrite tests/graduate_harness.py for the new workflow: derive the shipped graduate.yml replacing only the `phase` step with the fixture dispatcher, run it with the real Spec Kit CLI in a temporary consumer project, expose `start()` (new workflow run), controller calls (`status`, `answer`, `consent grant`), dispatch log and graduation state; keep the skip-with-reason behavior when `specify` 1.4.8 or later is missing
- [X] T013 Add storage, state validation and lease tests in tests/test_graduate_controller.py: self-ignoring folder, feature key stability, strict schema rejection, atomic write, archive on new graduation, lease acquire, renew, wrong holder, stale takeover with injected clock

**Checkpoint**: The new workflow runs end to end with a stubbed phase and the controller persists
state; stories can start.

---

## Phase 3: User Story 1 - Graduate a spec through every loop reliably (Priority: P1) 🎯 MVP

**Goal**: The controller drives Clarify, Plan, Tasks and Analyze through every loop and
remediation route, asking the user whenever a phase needs a decision.

**Independent Test**: Run the shipped workflow with scripted phase outcomes for each loop path and
confirm phase order, questions shown, answers applied and readiness (spec User Story 1).

### Tests for User Story 1

- [X] T014 [P] [US1] Add transition tests in tests/test_graduate_controller.py covering every row of the data-model.md Transition table: Clarify complete, decision below and at the limit of 5, continuation increments the counter; Plan and Tasks complete and continuation; Analyze `none` → ready, blocking below and at 5 remediation rounds; Analyze continuation `complete` handled as Analyze `complete`; routes `clarify` (counter reset), `plan`, `tasks`; mixed findings choose the earliest artifact; MEDIUM and LOW only → ready; continuation returning `decision` → failure
- [X] T015 [P] [US1] Add outcome validation tests in tests/test_graduate_controller.py for every rule in contracts/phase-exchange.md (Validation): non-object, duplicate keys, wrong phase, unknown outcome, empty or invalid questions, non-integer or negative counts, `route` and count mismatch, findings and count mismatch, unknown severity or artifact, `route` not the earliest artifact, `error` outcome → `phase_error`
- [X] T016 [P] [US1] Add answer tests in tests/test_graduate_controller.py for data-model.md `Graduation state.answers`: exactly one non-empty answer per pending ID, choices matched unchanged, extra or missing IDs and off-list choices rejected with `invalid_answers` and the state unchanged
- [X] T017 [P] [US1] Add end-to-end loop tests in tests/test_graduate_workflow.py using the harness: no questions → ready with each phase once (spec US1 scenario 1); two Clarify rounds then Plan (scenario 2); Clarify limit → not ready (clarification) (scenario 3); each Analyze route with the following phases (scenarios 4–6), including a remediation Clarify loop with its own limit of 5; remediation limit → not ready (findings), also when the last round asked questions (scenario 7); Plan, Tasks and Analyze decisions in the first pass and in a remediation round with exact answers applied and continuation from the asking phase (scenario 8); MEDIUM and LOW only → ready (scenario 9)
- [X] T018 [P] [US1] Before replacing the old tests, list every readiness scenario covered by the spec 001 tests in tests/test_graduate_workflow.py and make sure each has an equivalent case in T014 or T017 with the same readiness result (SC-006); record the mapping as a comment at the top of tests/test_graduate_workflow.py

### Implementation for User Story 1

- [X] T019 [US1] Implement outcome validation in src/factory/workflows/graduate.py per contracts/phase-exchange.md for data-model.md `Phase outcome` (`complete`, `decision`, `error`, and the Analyze fields `critical`, `high`, `medium`, `low`, `route`, `findings`, `report`), recomputing the earliest route from `findings`
- [X] T020 [US1] Implement `record` in src/factory/workflows/graduate.py: read the current request's outcome file and apply the data-model.md Transition table to `Graduation state.next`, `Graduation state.clarify_answered`, `Graduation state.remediation_round`, `Graduation state.findings`, `Graduation state.pending`, `Graduation state.last_analyze`, `Graduation state.in_flight` (cleared), `Graduation state.result` and `Graduation state.history`
- [X] T021 [US1] Implement the prompt builders and `next` in src/factory/workflows/graduate.py per contracts/phase-exchange.md (Prompts): first-pass and remediation Clarify, continuations embedding the original decision and answers, Plan, Tasks and Analyze with findings; write data-model.md `Phase request` (`phase`, `round`, `continuation`, `prompt`, `outcome`), set `Graduation state.in_flight`, and return `{"action": "phase", "request": <path>}`, or `{"action": "stop"}` when answers are pending, a result is set, or this run recorded a failure; renew the lease
- [X] T022 [US1] Implement `answer` and `status` in src/factory/workflows/graduate.py per contracts/controller-cli.md: validate and store `Graduation state.answers` against `Graduation state.pending`; report `state` (including `running` and `interrupted`), pending questions, failure, result, Analyze counts, whether `plan.md` or `tasks.md` exist, and a held lease's age and expiry
- [X] T023 [US1] Rewrite src/factory/commands/graduate.md for the ask-and-run loop in contracts/graduate-command.md: preflight (adds `workflows/graduate.py`), regeneration confirmation for a new graduation passed as `--input regenerate=confirmed`, a new holder token per run passed as `--input holder=<token>`, `specify workflow run <path> --input feature=<dir> --json`, and `end --holder <token>` after a run that ended abnormally, read `status`, show questions unchanged and record answers with `answer`, run again until a result, readiness report, then Status finalization with `Invocation mode: graduate-finalization` as today (FR-016); remove all gate, verdict and `specify workflow resume` instructions
- [X] T024 [US1] Replace the gate-pool structure and instruction tests in tests/test_extension.py (`GraduateWorkflowStructureTests`, `GraduateGatePoolTests`, `GraduateSkillInstructionTests`) with checks for the new workflow shape (no gate steps, `drive` loop with `max_iterations: 64`, `phase` step environment) and the new command's required instructions

**Checkpoint**: Graduate reaches every readiness result through every loop path with scripted
phases (consent still unenforced).

---

## Phase 4: User Story 2 - Give consent once per repository (Priority: P1)

**Goal**: Consent is asked once per OS user per clone, shared by worktrees, kept out of version
control, enforced by the workflow, and revocable.

**Independent Test**: In temporary repositories, give, decline, reuse and revoke consent as
different users, clones and worktrees, and start the workflow directly (spec User Story 2).

### Tests for User Story 2

- [X] T025 [P] [US2] Add consent tests in tests/test_graduate_controller.py with injected identity and temporary directories: grant then `valid` (scenario 1); the consent text states the separate Copilot processes with automatic approval of every tool, the opt-out, local run state with the no-secrets warning, and the user-and-clone scope with how to revoke (FR-018, contracts/consent-record.md Consent text); no record → `missing` (scenario 2); reuse (scenario 3); another user → `missing` (scenario 4); separate clone → `missing` (scenario 5); worktree with a `.git` file and `commondir` shares the record (scenario 6); not a git repository → `.specify/factory/local/consent/` behind the self-ignoring `.gitignore`; changed consent text → `stale` (scenario 9); revoke removes only the current user's file and reports `removed` (scenario 10); unreadable or malformed record → `missing`; `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` does not change the result (scenario 11); `git status --porcelain` shows nothing after grant when Git is available, otherwise skip with a reason (scenario 8)
- [X] T026 [P] [US2] Add end-to-end consent tests in tests/test_graduate_workflow.py: a direct workflow run without consent, with a stale record, and with `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` fails at `begin` with `consent_missing` or `consent_stale`, names `/speckit-factory-graduate`, and dispatches no phase (scenario 7)

### Implementation for User Story 2

- [X] T027 [P] [US2] Implement git common directory discovery without the git CLI in src/factory/workflows/graduate.py per contracts/consent-record.md (Location): `.git` directory, `.git` file with `gitdir:`, `commondir`, upward search, malformed entries ignored
- [X] T028 [P] [US2] Implement the OS identity in src/factory/workflows/graduate.py per research.md R5: effective UID and password-database name on POSIX, `GetUserNameExW(NameSamCompatible)` through `ctypes` on Windows, never environment variables; injectable for tests
- [X] T029 [US2] Implement the consent text exactly as described in contracts/consent-record.md (Consent text), its SHA-256 scope digest and `consent status|grant|revoke` in src/factory/workflows/graduate.py for data-model.md `Consent record.schema`, `Consent record.user`, `Consent record.scope` and `Consent record.granted_at`, with the valid, stale and missing rules in contracts/consent-record.md (Rules)
- [X] T030 [US2] Make `begin` in src/factory/workflows/graduate.py check consent before acquiring the lease or touching state, failing with `consent_missing` or `consent_stale` and a message naming `/speckit-factory-graduate` (FR-021)
- [X] T031 [US2] Add the consent flow and the `revoke-consent` argument to src/factory/commands/graduate.md per contracts/graduate-command.md: read `consent status`; if not `valid`, show the consent text and ask once; grant on consent, record and run nothing on decline; `revoke-consent` calls `consent revoke`, runs no phase and reports whether a record was removed; remove the every-run consent prompt
- [X] T032 [US2] Add command instruction checks for the consent flow and `revoke-consent` in tests/test_extension.py

**Checkpoint**: Without consent nothing runs, through the command or directly; with consent,
Graduate never asks again in that clone or its worktrees.

---

## Phase 5: User Story 3 - Recover from interruptions without repeating work (Priority: P2)

**Goal**: Cancelled answers, failures, interruptions and concurrent starts leave a graduation that
continues from the same point.

**Independent Test**: Interrupt or fail scripted runs at every pause point and after every phase,
continue them, and compare with uninterrupted runs (spec User Story 3, SC-002).

### Tests for User Story 3

- [X] T033 [P] [US3] Add recovery tests in tests/test_graduate_controller.py: each of the four stored failure kinds (`invalid_output`, `phase_error`, `inconsistent_analyze`, `budget_exhausted`) recorded in data-model.md `Graduation state.failure` with `run` set to the current holder, `next` unchanged, `record` exiting `0`, the following `next` returning `stop`, `end` releasing the lease and exiting `1`, and the failure cleared by the next valid outcome in a later run; the six error-only kinds leave the state unchanged; `end` records `budget_exhausted` when a phase is still due; `begin` refuses with `lease_held` while another holder's lease is fresh, takes over a stale one and clears a stale `in_flight`; `status` reports `interrupted` for `in_flight` without a fresh lease; a corrupt state file fails with `state_invalid`
- [X] T034 [P] [US3] Add end-to-end recovery tests in tests/test_graduate_workflow.py: for every pause point and after every phase, stop the run (scripted failure or interrupted process) and start a new run immediately; assert the new run is not refused, reaches the same readiness as an uninterrupted run, and dispatches no completed phase twice; malformed, truncated and inconsistent output at every phase stops before dependent phases with readiness unknown; a cancelled answer leaves the same questions pending; a second concurrent start is refused; a 64-iteration budget overrun (reduced `max_iterations` in the derived workflow) fails with `budget_exhausted` and continues on the next run

### Implementation for User Story 3

- [X] T035 [US3] Implement failure recording and clearing in `record` (exit `0` after recording), the stop-on-failure check in `next`, and the failure exit and budget check in `end`, in src/factory/workflows/graduate.py for data-model.md `Graduation state.failure` (`phase`, `round`, `kind`, `message`, `run`)
- [X] T036 [US3] Add failure and continuation reporting to src/factory/commands/graduate.md: report phase, round, failure kind and corrective action from `status`, including an `interrupted` phase; readiness **unknown**; running Graduate again continues without repeating completed phases; a refused concurrent start says another run is in progress, when its lease expires, and to wait for it or stop it

**Checkpoint**: Every interruption continues to the same result as an uninterrupted run.

---

## Phase 6: User Story 4 - Read accurate Graduate help (Priority: P3)

**Goal**: The help describes the new flow, consent rules and recovery (FR-028; plan.md
Documentation impact assessment).

**Independent Test**: Follow only the help pages to run Graduate, answer, revoke consent and
continue after a failure (spec User Story 4).

- [X] T037 [P] [US4] Rewrite docs/commands/graduate.md: invocation including `revoke-consent`; consent once per OS user per clone, shared by worktrees, never committed, also required with `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0`; new flowcharts with `%%{init: {"flowchart": {"curve": "linear"}}}%%` for the command sequence (including the run-in-progress and interrupted paths, matching contracts/graduate-command.md) and the controller's phase loop; per-loop Clarify limit; results; failures and continuing, including a run in progress and when its lease expires; migration note that old paused runs are not continued
- [X] T038 [P] [US4] Update docs/scenarios/ready-to-implement.md for consent once per clone, answering in the chat, and continuing after questions or failures
- [X] T039 [P] [US4] Update "Verify the result" in docs/install.md to list `workflows/graduate.py` in Graduate's skill folder
- [X] T040 [P] [US4] Update "Run the tests" in CONTRIBUTING.md to describe tests/test_graduate_controller.py and the rewritten end-to-end harness in place of the gate-pool workflow tests

**Checkpoint**: The help matches the implementation; all links and anchors resolve.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [x] T041 Update the run-state assumption in specs/014-graduate-flow-control/spec.md to name both locations: each run's results in Spec Kit's run storage, the graduation state in `.specify/factory/local/graduate/` (research.md R8)
- [X] T042 After T018, remove leftovers of the gate-pool design (unused helpers, fixtures and test cases) from tests/test_graduate_workflow.py, tests/graduate_harness.py and tests/test_extension.py
- [X] T043 Render every changed Mermaid flowchart in docs/commands/graduate.md with the Mermaid CLI and check every relative link and anchor in the changed documentation
- [X] T044 Run the full suite on Windows (`python -m unittest discover -s tests`) and record the result in specs/014-graduate-flow-control/quickstart.md (Recorded results)
- [X] T045 Run the full suite on Linux or WSL2 and record the result in specs/014-graduate-flow-control/quickstart.md (Recorded results)
- [ ] T046 Run the manual checks in specs/014-graduate-flow-control/quickstart.md in a disposable consumer project on Windows and on Linux, and record the results there

---

## Dependencies & Execution Order

### Phase dependencies

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    setup["Phase 1: Setup"] --> foundation["Phase 2: Foundational"]
    foundation --> us1["Phase 3: US1 loops (MVP)"]
    foundation --> us2["Phase 4: US2 consent"]
    us1 --> us3["Phase 5: US3 recovery"]
    us1 --> us4["Phase 6: US4 help"]
    us2 --> us4
    us3 --> us4
    us4 --> polish["Phase 7: Polish"]
```

- **US1** and **US2** depend only on Phase 2 and can proceed in parallel, except that both edit
  src/factory/commands/graduate.md (T023, T031) and tests/test_extension.py (T024, T032); do those
  tasks one after the other.
- **US3** builds on US1's `record` and command loop (T020, T023).
- **US4** documents the finished behavior of US1–US3.

### Within each story

Tests first, then implementation in task order. Tasks in src/factory/workflows/graduate.py are
sequential because they share the file.

## Parallel Opportunities

- Phase 2: T006, T007, T008 and T011 touch separate files.
- US1: T014–T018 can be written in parallel (T014–T016 share a test file; split by
  test class to avoid conflicts).
- US2: T025 and T026 in parallel; T027 and T028 in parallel before T029.
- US3: T033 and T034 in parallel.
- US4: T037–T040 all in parallel.

### Parallel example: User Story 2

```text
T025 consent tests in tests/test_graduate_controller.py
T026 end-to-end consent tests in tests/test_graduate_workflow.py
T027 git common directory discovery in src/factory/workflows/graduate.py
```

## Implementation Strategy

### MVP (User Story 1)

1. Phases 1 and 2.
2. Phase 3; stop and validate: every loop path reaches the right readiness with scripted phases.

Do not release after the MVP alone: the old every-run consent prompt is removed in US2, and US2 is
the same priority. Release after US1 and US2 at the earliest.

### Incremental delivery

1. Setup and Foundational → US1 (loops) → US2 (consent): a releasable Graduate.
2. US3 (recovery hardening).
3. US4 (help) and Polish, including the Windows and Linux records required by the constitution.

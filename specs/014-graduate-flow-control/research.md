# Research: Graduate Flow Control and Per-Repository Consent

All findings use the compatibility baseline, Spec Kit v1.4.8. "Documented" means the v1.4.8
documentation states it; "observed" means the installed v1.4.8 engine behaves that way but no
documentation promises it.

## R1. Where the loop decisions live

**Decision**: A bundled Python controller, `workflows/graduate.py`, decides every transition from
a persisted graduation state. The Spec Kit workflow keeps executing phases, but contains no gates.

**Rationale**:

- Documented: an approved gate verdict input keeps its value for the rest of the run
  ([gate verdict inputs](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#gate-verdict-inputs)).
  A gate inside a loop therefore pauses only once, which forced spec 001's numbered gate pools
  (5–6 gates per phase) and a hard ceiling on rounds.
- Observed: a `do-while` or `while` loop that reaches `max_iterations` ends with status
  `completed` and no error (`specify_cli/workflows/_execution.py`, the `LOOP_TYPES` branch).
- A loop that never pauses is safe: it is bounded by `max_iterations`, and the controller can tell
  whether it ended because the flow stopped or because the budget ran out.
- Plain functions over a JSON state can be tested exhaustively without Spec Kit or Copilot
  (FR-025), which the gate-pool expressions could not.

**Alternatives considered**:

- Keep gate pools and add tests: the round ceiling and the 600-line workflow stay; rejected.
- Let the agent drive the loop from the command's prose alone: decisions stay in model reasoning
  and cannot be unit tested; rejected (Principle IV).
- Composite `workflow` steps calling a sub-workflow per round: still one run, so the same gate
  limitation applies; rejected.

## R2. How a graduation pauses for answers

**Decision**: Each workflow run executes phases until the controller says to stop, then completes.
The flow stops when a phase asks questions, a readiness result is reached, or a phase fails. The
command asks the questions in the user's chat session, records the answers through the controller,
and starts a **new** workflow run. The graduation continues from the persisted state.

**Rationale**: No pause happens inside a run, so the gate limitation does not apply. Continuation
after an interruption, a failure or a cancelled question is the same operation as continuing after
answers: start a new run (FR-011, FR-012). `specify workflow resume` is no longer needed.

**Alternatives considered**: one gate per run at the end of the run, resumed once. It adds a resume
path that behaves differently from a fresh start without any benefit; rejected.

## R3. Passing phase requests and outcomes between steps

**Decision**: The controller writes each phase request (phase, prompt, outcome path) to a file in
the graduation's local folder and returns only that file's path. The phase launcher reads the
request and writes the validated outcome to the requested file as well as stdout. The record step
reads the file.

**Rationale**: Spec 001 interpolated prompts, findings and answers into environment variables.
Windows limits an environment variable to 32,767 characters, and an Analyze report or a findings
list can exceed that. Files have no such limit and keep the workflow expressions trivial.

**Alternatives considered**: reading the previous step's stdout from Spec Kit's run state (relies
on an undocumented state layout); rejected.

## R4. Where consent is stored

**Decision**:

- In a git repository: `<git common directory>/speckit-factory/consent/<user-key>.json`.
- In a project that is not a git repository: `.specify/factory/local/consent/<user-key>.json`, in a
  folder that contains its own `.gitignore` with `*`.

The common directory is found by reading `.git` from the project root upward without the git CLI:
a `.git` directory is the common directory, a `.git` file names the worktree's git directory, and
that directory's `commondir` file names the common directory.

**Rationale**:

- The clarification requires all worktrees of a clone to share consent (FR-019). The common
  directory is the one location every worktree of a clone uses; a separate clone has its own.
- Git never tracks files inside its own directory, so the record can never appear in
  `git status`, and no tracked ignore rule needs editing (FR-020, SC-005).
- Reading `.git` directly keeps Git out of Graduate's prerequisites. The layout used (`.git` file
  with `gitdir:`, `commondir`) is git's documented
  [repository layout](https://git-scm.com/docs/gitrepository-layout).

**Alternatives considered**:

- `.specify/factory/local/` in every case: each worktree would need its own consent, contradicting
  the clarification; rejected for git repositories.
- An entry in `.git/info/exclude`: a second file to manage, lost when that file is rewritten;
  rejected.
- A per-user folder outside the repository: one consent for all repositories, which the user
  rejected.

## R5. Identifying the OS user

**Decision**: On Linux and macOS, the effective user ID and its account name from the password
database. On Windows, the `DOMAIN\user` account name from `GetUserNameExW(NameSamCompatible)`,
called through `ctypes`. The record file name is a hash of that identity, and the record stores the
readable identity.

**Rationale**: Environment variables such as `USERNAME` or `USER` can be changed by any process;
the OS calls cannot. Both are in the Python standard library.

**Threat model**: the consent record is a deliberate-acknowledgement safeguard, not an
authorization boundary. Any process running as the same user can write it. Other users on the
machine can read the common directory, which is acceptable because the record contains only an
account name, a scope digest and a timestamp.

## R6. Consent scope and change detection

**Decision**: The controller defines the consent text Graduate shows. The record stores a SHA-256
digest of that text. A record counts only when its digest equals the digest of the text the
current Factory version shows (FR-022).

**Rationale**: Any change to what the user agrees to, for any reason, changes the digest. No
version bookkeeping is needed, and the rule tests itself: edit the text, and every existing record
is invalid.

## R7. One graduation per feature at a time

**Decision**: A lease file in the graduation's local folder. The first workflow step acquires it,
every controller call renews it, and the last step releases it. A lease that has not been renewed
for 20 minutes is stale and can be taken over. Creation uses an exclusive create (`O_EXCL`), and
renewal and release check that the lease still belongs to the same holder. The command passes a
new holder token to each workflow run, and phase failures are recorded without failing a step, so
the last step always releases the lease after an ordinary failure; after an abnormal end the
command releases it with the same token.

**Rationale**: No process lives across the whole run, so an OS file lock cannot be held for the
run's duration. The longest gap between two controller calls is one phase, bounded by the 610-second
phase timeout, so 20 minutes cannot expire a live run. Only a killed command leaves a lease nobody
releases; it blocks the feature for at most 20 minutes. Tests inject the clock.

## R8. Graduation state location

**Decision**: `.specify/factory/local/graduate/<feature-key>/` in the project (per worktree),
inside the self-ignoring `.specify/factory/local/` folder. It holds `state.json`, the lease, and
the request and outcome files. `<feature-key>` is a readable slug of the project-relative feature
path plus a short hash.

**Rationale**: Feature files differ per worktree, so their graduation progress must too. Spec Kit's
own run folders (`.specify/workflows/runs/`) still hold each run's step results; the graduation
state spans several runs, so it needs its own location. All writes go to a temporary file and are
then renamed into place.

**Spec consistency note**: the spec's assumption that "Graduate run state remains in Spec Kit's
local run storage" is true for each run but not for the graduation state that spans runs. Analyze
should confirm the spec wording is updated to name both locations.

## R9. Remediation Clarify behavior

**Decision**: Clarify has one loop shape in both passes. Each Clarify call either asks questions
without editing anything (`decision`) or finishes (`complete`). In a remediation round, `complete`
means it also resolved the spec findings. Each answered round increments the loop's own counter;
the counter resets when a remediation round starts at Clarify (clarification of 2026-12-18).

**Rationale**: Spec 001 had three Clarify variants (discover, apply, fix). A single shape keeps the
transition table small and matches "restart at Clarify, including its question loop".

## R10. Testing strategy

**Decision**: Three layers.

1. **Controller unit tests** (`tests/test_graduate_controller.py`): the transition table, answer
   validation, both limits, every Analyze route, malformed outcomes, consent, lease and state
   persistence. No Spec Kit, no Copilot, injected clock, user identity and paths.
2. **End-to-end workflow tests** (`tests/test_graduate_workflow.py`, rewritten): run the shipped
   `graduate.yml` with the real Spec Kit CLI, replacing only the phase step with the fixture
   dispatcher. Cover each loop path, pause and continuation, failure and retry, the loop budget,
   and the direct-start consent error. Skipped with a reason when `specify` 1.4.8 or later is
   missing.
3. **Launcher tests** (`tests/test_graduate_phase.py`, extended): request and outcome files.

Windows and Linux: the release workflow runs the suite on Linux. Windows results are run locally
and recorded in `quickstart.md`, as Principle VI requires.

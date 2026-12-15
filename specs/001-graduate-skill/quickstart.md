# Quickstart: Graduate Skill Validation

**Feature**: [spec.md](spec.md)
**Contract**: [contracts/graduate-skill.md](contracts/graduate-skill.md)

## Prerequisites

- Spec Kit CLI 1.4.8 for the baseline run, Copilot CLI installed and signed in, and an
  unpacked extension package containing `extension.yml`. Use disposable, non-sensitive inputs:
  captured output and answers may remain in local workflow state.
- From a directory outside the development checkout, set `$package` to the absolute path of
  the unpacked extension root and run in PowerShell:

```powershell
specify version
copilot --version
specify init graduate-consumer --integration copilot --integration-options="--skills"
Set-Location .\graduate-consumer
specify extension add --dev $package
```

Use `/speckit-specify` in the consumer project to create and select a fresh test feature.
Invoke `/speckit-speckit-factory-graduate` from the generated Copilot skills list. Run the
following scenarios on separate features or clean consumer copies.

## Install and verify the skill resource

Install the extension through its normal release or local development installation path. Verify
that the generated graduate skill directory contains both its `SKILL.md` and the bundled workflow
YAML. Confirm that the graduate workflow is never run from `.specify/`.

## Successful run without a clarification question

1. Select a feature specification with no unresolved clarifications.
2. Invoke the graduate skill once. Verify it states that steps run headless with automatic tool
   approval and waits for consent; give consent.
3. Verify that clarify pass 1 leaves `spec.md` unchanged, no Clarify gate or second pass runs, and
   planning, task generation and analysis follow in order.
4. Verify that no continue-only question is presented and that the skill reports the plan, tasks,
   analysis outcome and readiness accurately. If the first Analyze is clear, no remediation round
   runs.

## User decision and resume

1. Select a specification that requires a clarification decision.
2. Invoke the graduate skill and wait for the workflow to pause after clarify pass 1.
3. Verify that the skill presents the actual questions and available choices, if any, and that
   `spec.md` is still unchanged.
4. Answer and verify that the skill resumes the same run using its run ID, `clarify_verdict_1`
   and a `clarify_answers` payload naming that gate.
5. Verify clarify pass 2 records the answers in `spec.md`, then a new discovery pass runs before
   planning starts.

## Repeated Clarify rounds

1. Give Graduate test context such as “In Clarify, ask one question per round; after applying
   an answer, ask exactly one follow-up question about it, for two rounds.”
2. Verify the run pauses at `clarify_verdict_1`, then `clarify_verdict_2` and
   `clarify_verdict_3` on the same run ID; each answer appears in `spec.md` before the next
   discovery pass; and planning starts only after a discovery pass finds no questions.
3. Verify an earlier approval never releases a later round: each round pauses until answered.

## Remediation rounds

1. Use a specification whose first analysis reports a HIGH finding in the plan, for example by
   giving Plan context that contradicts a stated requirement. Verify the Analyze outcome reports
   `route: plan`, Plan reruns with the findings, then Tasks and Analyze, and Clarify does not.
2. Repeat with a task-only HIGH finding (`route: tasks`): only Tasks and Analyze rerun.
3. Repeat with a CRITICAL specification finding (`route: clarify`): the Clarify fix round runs,
   followed by Plan, Tasks and Analyze. A decision raised during the fix pauses at
   `fix_spec_verdict_1` and resumes the same run.
4. Verify readiness is reported only after an Analyze outcome with 0 CRITICAL and 0 HIGH.

## Loop limits

Use controlled dispatch recording or deliberately unresolvable test context to force the limits;
record live and simulated evidence separately.

- **Clarify limit**: discovery keeps finding questions. After 5 answered rounds, the 6th
  discovery runs without a gate, the run completes without Plan, and the skill reports not ready
  with the remaining questions.
- **Remediation limit**: Analyze keeps reporting a HIGH finding. After 5 remediation rounds, the
  run completes and the skill reports not ready with the remaining findings; all artifacts remain.
- **Invalid outcome**: test each of these Analyze outcomes:
  - missing `critical` or `high`;
  - a count that is a string, negative, a float, a boolean or null;
  - an unknown `route`;
  - `route: none` with blocking counts;
  - a non-`none` route with zero counts;
  - progress text before the JSON.

  For every case, verify the run ends `failed` at `validate_analyze` (or at `from_json` for
  noisy output). No Clarify fix, Plan, Tasks or Analyze step of a further round may run, and no
  step after the loop may run. Readiness must be reported as unknown, with the round and run ID.
  These cases can be checked without Copilot by using a stub Analyze outcome; record them as
  structural evidence, separate from live evidence.

## Effective Analyze outcome regression

Run the workflow tests with `python -m unittest discover -s tests -p test_graduate_workflow.py`
once the harness is implemented. Use the verified Spec Kit baseline and the
[round-aware fixture dispatcher](research.md#round-aware-test-fixtures). Queue outcomes
independently for Analyze and its continuation. Resume the actual paused gate before
checking these results:

| Fixture sequence | Expected evidence |
|---|---|
| Decision → continuation missing `high` | Same run fails at `validate_analyze`; no remediation or post-loop step runs. |
| Decision → clear continuation | Same run completes without a remediation round. |
| Decision → blocking continuation with `route: plan` → direct clear result | Exactly one remediation starts at Plan; the second Analyze does not run its continuation and the run completes without a third round. |
| Decision → blocking continuation with `route: plan` → direct result missing `high` | The second Analyze fails validation; the stale continuation does not mask it and no third round or post-loop step runs. |

Check fixture delivery separately on `cmd` and `sh`: dispatch two different JSON fixtures
from the same site, including one with quotes, Unicode, newlines and shell metacharacters.
Compare captured results with the original fixture data and verify the call order. Record
the shell and whether it ran just the dispatcher or the full workflow. These regressions
are structural evidence, not live Copilot acceptance.

## Decisions in Plan, Tasks and Analyze

Repeat for each phase in a separate run. Give Graduate test context such as “In Plan, before
completing the phase, require my choice between Local and Remote storage; do not ask in
Clarify.” Substitute a task grouping decision for Tasks or a choice of review focus for
Analyze. Keep the decision out of earlier phases. If the phase does not actually request
input, mark the scenario unverified, not passed.

1. At the pause, set `$runId` to the reported ID. Run `specify workflow status $runId --json`.
   Check the phase, gate, question and choices against the [contract](contracts/graduate-skill.md#phase-decisions).
   No later phase may start; Analyze must not report readiness yet.
2. Cancel the question. Repeat the status command. Expect the same paused ID and pending gate,
   unchanged completed artifacts, and resume guidance. No rejection or automatic resume.
3. Return to Graduate with that ID and select a choice. Verify the same run continues with the
   paused gate's verdict input and the requesting native command receives that exact choice
   before completing. Check the
   resulting plan, task list or analysis report for its effect. Earlier phases must not repeat.
4. Repeat with a free-text request and a two-line answer containing `A=B & 'quoted'`, doubled
   spaces, leading and trailing spaces, and Unicode. Compare the decoded continuation input to the original text, not the
   gate verdict or an agent paraphrase. Use controlled dispatch recording for this comparison
   if the consumer does not expose command inputs. Record live and simulated evidence separately.
5. In a controlled negative run, have the phase return only `Which store?` as prose, then
   repeat with a missing prompt or a mismatched phase. Expect a blocker naming the phase,
   run ID, preserved work and corrective action; no guessed question, resume or readiness.

## Pre-run confirmations

- Decline consent to headless tool approval. Verify nothing runs and nothing changes.
- With an existing `plan.md` or `tasks.md`, verify the skill asks to confirm regeneration;
  declining stops without changes.
- Without Copilot CLI available, verify the skill reports it as missing and runs nothing.

## Failure and blocking-analysis cases

- Cause a required prerequisite or phase to fail. Verify later phases do not run, completed
  artifacts remain available, and the skill reports the failed phase plus recovery guidance.
- Distinguish a runner abort from cancelling a question: an aborted run is not resumable.
- With an Analyze outcome missing its severity counts, verify the run fails at
  `validate_analyze` without starting remediation and readiness is unknown.
- Use a specification whose analysis keeps reporting CRITICAL or HIGH findings. Verify the
  findings are surfaced and the skill does not report implementation readiness.
- Use a specification whose analysis reports only MEDIUM or LOW findings. Verify no remediation
  round runs, the findings are listed and the skill reports the feature as ready.

## Portability and package integrity

- Install the extension in a clean consumer project without the extension development checkout.
- Verify the skill starts the workflow from its installed skill-local resource path.
- Verify missing resource or unsupported CLI errors are explicit, with no fallback to an unrelated
  installed workflow or a copy under `.specify/`.
- Independently test a non-Copilot active integration **with skills enabled** and Copilot
  **with skills disabled**. Use a controlled copy of the consumer configuration with the
  installed skill still available. Both must report unsupported and run no phase.

## Evidence record

Structural evidence does not substitute for live evidence. Delivery stays blocked until every
required live scenario below is verified.

### Structural evidence (stub dispatcher, no Copilot)

Recorded 2026-12-15 on Windows with Spec Kit 1.4.8 (`python -m unittest discover -s tests`):

- Routing: clear first Analyze, `plan`, `tasks` and `clarify` routes, findings passed to the
  routed phase, persistent HIGH ending after 6 iterations.
- `validate_analyze` rejection of all 12 invalid outcomes, and progress text before the JSON.
- Repeated Clarify rounds on `clarify_verdict_1..3`, the Clarify limit, and the second unused
  gate for the fix round, Plan, Tasks and Analyze sites.
- Exact answer transport to the continuation before dependent work, observed in the dispatcher
  log; cancellation leaves the gate pending; second decision and exhausted pool fail.
- The four effective Analyze outcome regressions above.
- Unusable phase results (command error, prose only, wrong phase, unknown outcome, decision
  without questions) block dependent phases.
- `cmd` and Git `sh` launchers preserve the fixture JSON in order; a development install copies
  the workflow into the skill folder only.

Not covered: Linux workflow runs and truncated captures, which the stub cannot produce.

### Live evidence (Copilot consumer project)

| Required scenario | Status |
|---|---|
| SC-002: Clarify decision pauses and resumes the same run with the exact answer | Unverified |
| SC-002: Plan decision pauses and resumes with the exact answer | Unverified |
| SC-002: Tasks decision pauses and resumes with the exact answer | Unverified |
| SC-002: Analyze decision pauses and resumes with the exact answer | Unverified |
| SC-006: two consecutive Clarify rounds, each on its own gate | Unverified |
| SC-006: remediation round for a live HIGH or CRITICAL finding, with the routed phases and a following Analyze | Unverified |
| Fix round decision paused at `fix_spec_verdict_1` | Unverified |
| Preflight, consent, cancellation, abort and failure reporting by the skill | Unverified |

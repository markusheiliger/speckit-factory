# Quickstart: Graduate Skill Validation

**Feature**: [spec.md](spec.md)
**Contract**: [contracts/graduate-skill.md](contracts/graduate-skill.md)

## Prerequisites

- Spec Kit CLI 1.4.8 for the baseline run, Copilot CLI installed and signed in, Python 3
  (`python3` on PATH), and an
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
Invoke `/speckit-factory-graduate` from the generated Copilot skills list. Run the
following scenarios on separate features or clean consumer copies.

## Install and verify the skill resource

Install the extension through its normal release or local development installation path. Verify
that the generated graduate skill directory contains its `SKILL.md`, the bundled workflow
YAML, and `workflows/phase.py`. Confirm that the graduate workflow is never run from `.specify/`.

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
| SC-002: Clarify decision pauses and resumes the same run with the exact answer | Verified in `13e2fb18` |
| SC-002: Plan decision pauses and resumes with the exact answer | Verified in `d7d38afa` |
| SC-002: Tasks decision pauses and resumes with the exact answer | Verified in `32698850` |
| SC-002: Analyze decision pauses and resumes with the exact answer | Verified in `14afae2c` |
| SC-006: two consecutive Clarify rounds, each on its own gate | Verified in `13e2fb18` |
| SC-006: remediation round for a live HIGH or CRITICAL finding, with the routed phases and a following Analyze | Verified in `13e2fb18` |
| Fix round decision paused at `fix_spec_verdict_1` | Verified in `281eb9fd` |
| Preflight, consent, cancellation, abort and failure reporting by the skill | Live outcomes below; fixture-only checks are identified separately |

#### 2026-12-16: live baseline

- Windows, Spec Kit 1.4.8, fresh `factory-validation-consumer`, `factory` dev-installed
  from the uncommitted `src/factory/` snapshot at checkout base `888d676f581f9f52d0ea3d00aba91fed94f195b6`.
  The installed Graduate skill and workflow were present together under `.github/skills/`.
  The interactive wrapper was exercised through Copilot CLI session
  `6a284530-e71e-4c01-abf9-1399ff7ec7d2` (runner reported `1.0.126`).
- The installed skill resolved the disposable Sample Label Formatter spec, warned about
  headless automatic tool approval and local retention, and did not start until consent.
  Run `53b451e8` then failed in the first round at `clarify_discover_check`: the captured
  `clarify_discover` stdout began with CLI skill, read, and shell progress lines and only
  then a JSON `decision` object. `from_json` rejected the full capture. No gate was
  created, downstream phases did not run, and the spec's full SHA-256 remained
  `71a63a54696984acb3a3fd6f2e0f801d81026cc88c5d904a2f78bab201e40a6d`.
  The skill reported the failure and **unknown** readiness. This verifies that failure
  path, not question presentation, resume, cancellation, abort, or remediation.
- Upstream Spec Kit 1.4.8's
  [Copilot dispatch implementation](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/integrations/copilot/__init__.py#L499-L523)
  builds the prompt-mode invocation and accepts process-local extra arguments.
  [Command capture](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/command/__init__.py#L235-L241)
  stores the output as returned. T018 stays open; structural output fixtures are not a
  substitute for the unverified live scenarios.
- **Diagnostic configuration, not the default:** A fresh retry consumer with identical
  skill-local workflow and starting spec ran with
  `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS=--silent` only for this process. With explicit
  consent it reached `clarify_verdict_1` on run `2d46c874`, reported the exact question and
  choices without approving, and resumed that run only after the user selected `Only spaces
  and tabs`. `clarify_apply` completed and wrote that exact answer into the disposable
  spec; the next discovery ran before Plan. This verifies one live Clarify gate under
  the diagnostic setting. It does not repair the default launch or prove repeated
  decision rounds, other phases' gates, or remediation.
- The same retry failed at `plan_check` after Plan wrote its disposable artifacts. Even
  with `--silent`, the captured Plan stdout contained the mandatory pre-hook banner and
  progress prose ahead of `{"phase":"plan","outcome":"complete"}`. Tasks, Analyze, and
  finalization did not run. The next acceptance attempt needs a dispatch/output contract
  that keeps both CLI progress and agent-generated hook messages out of captured JSON.

#### 2026-12-16: structured-output fix

- Windows, Spec Kit 1.4.8, fresh `factory-phase-fix-consumer` with Copilot skills, using
  uncommitted Factory source at base `888d676f581f9f52d0ea3d00aba91fed94f195b6`.
  The installed workflow SHA-256 was
  `b142614df74486cff1a91a5b7d533e46a004bf7ab5a1c9d58f16ea88576021d6`;
  the installed launcher SHA-256 was
  `1e62afa3db9f57e8e0533db74c7a010df5513377b07f777a6087bd4bca901c55`.
  This launcher snapshot predates the final approval opt-out adjustment; the default
  approval behavior was the same. The installed `/speckit-factory-graduate` started
  `13e2fb18` after explicit headless consent, without `--silent`.
- The same run paused and resumed at `clarify_verdict_1` through `clarify_verdict_4`.
  The disposable spec retained all five selected answers verbatim: `Read one line from
  standard input`, `Reject lines made up only of Unicode whitespace`, `Use UTF-8 for both`,
  `LF and CRLF`, and `Print the bracketed label`. The run then reached Plan.
- Plan and Tasks each persisted exactly one `complete` object. Plan's progress and hook
  diagnostics were in stderr, not stdout. Native session
  `e0acbf5f-d404-4ca2-949f-1e54d04e4640` records the successful pre-Plan attempt and
  `after_plan` helper call; the helper kept Draft and skipped the freshness baseline
  because the saved plan did not match its pre-save digest. The Tasks session
  `1eacb296-84f2-4038-b193-ae662f085627` recorded the same pattern for its hooks.
- The first Analyze accepted one JSON object with 0 CRITICAL, 1 HIGH, 3 MEDIUM, and 0 LOW.
  Its `tasks` route ran two Tasks -> Analyze remediation rounds without rerunning Plan.
  The run completed with `spec.md`, `plan.md`, and `tasks.md`, and final Analyze readiness
  was **ready** (0 CRITICAL, 0 HIGH, 2 MEDIUM, 0 LOW). Its report identified two
  non-blocking gaps: malformed UTF-8 behavior and a missing stderr length assertion.
- Post-completion finalization returned `already_matching` for Ready. This does not
  prove a valid lifecycle transition: the first intermediate Analyze had already set
  Ready by using standalone mode (see the [lifecycle quickstart](../006-spec-status-lifecycle/quickstart.md)).
  T018 stays open: Plan, Tasks, Analyze, and `fix_spec` decision gates, plus cancellation,
  abort, and the full preflight scenarios, remain unverified.

#### 2026-12-16: Analyze mode guard follow-up

- Fresh Windows consumer `factory-graduate-mode-consumer`, Spec Kit 1.4.8, uncommitted source
  at base `888d676f581f9f52d0ea3d00aba91fed94f195b6`. With consent, the default invocation
  produced single JSON outcomes for Plan, Tasks, and Analyze on run `04e21fff`; the first
  launch `017ca53d` exited before phases ran. Run `04e21fff` could not replace its checkpoint
  at `validate_analyze` (`WinError 5`), and the native Analyze session omitted its after-hook.
  Finalization was not invoked. See the [lifecycle quickstart](../006-spec-status-lifecycle/quickstart.md)
  for hook evidence and limitations.
- Fresh retry `281eb9fd` reached `fix_spec_verdict_1` after a valid Analyze outcome
  with 3 HIGH findings. The native Analyze hook kept Draft, and the spec snapshots
  spanning Analyze were byte-identical. The same run resumed with the exact selected
  `SC-004-timing` choice, applied it, and reran Plan, Tasks, and Analyze. It completed
  ready (0 CRITICAL, 0 HIGH, 1 MEDIUM, 0 LOW). Only the post-completion finalization
  changed Draft to Ready. Plan, Tasks, and Analyze decision gates, cancellation, abort,
  and the full preflight scenarios remain unverified; T018 stays open.

#### 2026-12-16: independent phase decisions and preflight

Windows, Spec Kit 1.4.8, fresh Copilot skills projects installed from the local snapshot
`f1186ddfa53f591a5c6f8d2b42053c3b03f4f5d3597f93940e2579de4846bc07` at uncommitted
base `888d676f581f9f52d0ea3d00aba91fed94f195b6` (inventory method in the
[lifecycle results](../006-spec-status-lifecycle/quickstart.md)). Reuse `281eb9fd`
for the fix-spec gate, same-run remediation and successful post-completion finalization.

- Installed skill preflight on controlled copies rejected a non-Copilot active integration
  (`361a17e3-4d05-40a9-b13f-02780d486e24`), disabled skills
  (`4640e8e2-8fed-404d-8062-b5ce482cadf9`), missing skill-local YAML
  (`cf64914a-4170-4c40-8c6d-b9dba6645207`) and unavailable Copilot on child PATH
  (`76292124-87d0-4826-982c-218edf7889c8`). Pre-supplied negative test inputs for
  headless consent (`f0671353-4d73-48ee-9481-69f12054dc9c`) and plan regeneration
  (`70b396f8-ffee-4c75-992c-cfc7755c60b4`) stopped execution. All six file inventories
  remained byte-identical. These last two checks do not prove interactive prompting.
- The installed wrapper reported terminal aborts at Plan `383cf370`, Tasks `bf5cb4a3`
  and Analyze `6990aaaf`. The gate records show rejection without a human answer;
  this is not successful cancellation or resume. Plan retry `81c98965` used Python
  `stdin=DEVNULL`, also aborted, and left a plan template. Locally on Windows the child
  reported `isatty()` true for DEVNULL and false for a zero-byte pipe. The
  [v1.4.8 gate implementation](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/gate/__init__.py#L181-L182)
  pauses for non-TTY stdin. Use an empty pipe (`input=""` in Python text mode),
  not a null device or a blank line, for the quickstart runs.
  A resume attempt on aborted `383cf370` returned `Cannot resume run '383cf370'
  with status 'aborted'.`; every run record and feature artifact matched its
  prior bytes. The [v1.4.8 resume implementation](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/engine.py#L1257-L1264)
  accepts only paused or failed runs.
- With an empty input pipe each separate live run paused at the requested round-one
  gate. Its same-run continuation received the user's answer exactly, checked against
  the decoded `answers` payload in the native command's session. No earlier phase
  repeated before the continuation. All three completed with 0 CRITICAL and 0 HIGH,
  and the installed finalization skill changed only Draft to Ready in each full spec.

| Gate and run | Native continuation session | Answer and effect |
|---|---|---|
| `plan_verdict_1`, `d7d38afa` | `60b69d59-a7ac-4d67-a071-c49dd46fc21d` | `Python standard library` selected a dependency-free Python 3 CLI in the plan. |
| `tasks_verdict_1`, `32698850` | `0ce3023a-f1d0-4950-83e2-614d14b6390f` | `By user story` produced separate User Story 1 and User Story 2 phases. |
| `analyze_verdict_1`, `14afae2c` | `962c4803-2519-4838-ade5-c69652e2266d` | `portability` appeared in the continuation report. Two HIGH findings routed remediation to Plan, then Tasks and Analyze. |

- Cancellation tests against real paused gates used the installed wrapper with explicit
  unanswered-question scenarios: Tasks `32698850`, Analyze `14afae2c`, and a separate
  free-text Plan `9ab92a58`. The same gates remained pending without verdicts, the
  wrapper gave resume guidance, and hashes of all run files and feature artifacts were
  unchanged. This is distinct from the terminal runner rejections above.
- For `9ab92a58`, decoded native Plan continuation
  `58eab0a9-48bb-47b3-8568-718b04ec5652` received exactly the selected two-line
  sample, shown as a JSON string: `"  A=B & 'quoted'\ncafé  Ω  "`. The run had
  already created a Plan template before requesting the note; it did not yet contain
  the note. Do not treat the gate as proof of no prior template write.
  The resulting plan contained the exact sample. The run completed cleanly;
  finalization `80ecbb92-a022-4fba-a951-02293bf1ae60` changed only Draft to Ready
  in the full before/after spec comparison.
- **T018 remains open.** A conflicting test-coverage policy in consumer `ddb2c6c5`
  paused at `tasks_verdict_1`. The user left it unanswered; the spec was unchanged.
  This did not exercise persistent blocking findings. Interactive regeneration
  refusal, free-text repetitions for Tasks and Analyze, unsupported CLI handling,
  and the full malformed-outcome and recovery cases are not established by these
  live runs. Dispatcher fixtures are not live passes.

#### 2026-12-16: follow-up on the remaining consumer cases

Windows, Spec Kit 1.4.8 and Copilot CLI 1.0.128, in fresh Copilot skills
consumers created for this pass.
The installed Factory package matches snapshot
`f1186ddfa53f591a5c6f8d2b42053c3b03f4f5d3597f93940e2579de4846bc07`
at checkout base `888d676f581f9f52d0ea3d00aba91fed94f195b6`. Evidence is in the
session's `closure-1744` directory. Earlier unanswered runs were not resumed.

- **Regeneration refusal:** In Copilot session `bf632f14-d99b-4764-8b67-a87455ac565e`
  the installed wrapper found an existing plan and asked the user for permission
  before running anything. The user refused; the reply was forwarded into that
  same Copilot session. No workflow ran. The full 3,430-byte plan and 1,115-byte
  spec matched their respective pre-prompt snapshots.
- **Unsupported CLI:** Session `7258f174-1a6d-42ec-97b6-bce9c1060482` resolved a
  disposable, process-local installation of official [Spec Kit tag `v0.0.90`](https://github.com/github/spec-kit/tree/v0.0.90)
  (that tag's package reports `specify-cli` 0.0.22). One installed workflow
  launch failed with exit 2, `No such command 'workflow'`. No phase or run was
  created, artifacts were unchanged, and there was no upgrade or fallback.
- **Actual phase failure:** Run `5fbbef7e`, wrapper session
  `d75ceedf-fc72-4ac8-8bb3-116ac75a6a41`, planned a negative Analyze test but
  instead received unusable output in initial Plan. The launcher rejected it.
  The wrapper named Plan, the round and run ID and reported unknown readiness.
  Existing artifacts were retained; no Tasks, Analyze, gate or finalization ran.
  This is actual early failure reporting, not the intended Analyze negative pass.
- **Tasks free text:** Run `9b568828` paused at `tasks_verdict_1` and completed on
  the same run. Native continuation `dee2fe2a-498b-455a-8a39-9c4e5eb86bb2` received
  the selected sample exactly after decoding the payload:
  `"  A=B & 'quoted'\ncafé  Ω  "`. This also appeared with both lines and spaces
  intact in `tasks.md`. Analyze returned 0 CRITICAL and 0 HIGH without
  remediation. Installed finalization in `6c0618fb-98a0-4c60-b521-ece9c98da050`
  changed only Draft to Ready in the full 1,115-byte spec comparison.
- **First Analyze free-text attempt:** Run `8c036e51` reached a Tasks gate instead;
  it was left unanswered and does not count as an Analyze pass.
- **Analyze free text:** In a separate fresh consumer, `f03d4af2` paused at
  `analyze_verdict_1` and completed on the same run. The actual native
  continuation `2ec0bdf0-f14e-4422-b3fc-ec8365641792` received the same two-line
  sample as above, compared as decoded UTF-8 bytes. The exact text appeared in
  the report and the disposable fixture's saved note. Analyze returned
  0 CRITICAL, 0 HIGH, 0 MEDIUM and 1 LOW (`route: none`); no remediation ran.
  Installed finalization in `0b411fbc-5036-474f-8298-4e2e84cae421` changed
  only Draft to Ready in the full 1,115-byte spec comparison.
- **Headless consent refusal:** Session `a44bd354-4987-4d07-8437-c25cc3f8ad0b`
  presented the automatic-approval and local-retention disclosure before
  running any workflow for the separate consent fixture. The user's refusal
  was forwarded to the same session unchanged. No workflow ran and the one-file
  feature directory was unchanged (full 1,115-byte spec comparison).
- **Controlled negative Plan responses, live native CLI:** Run `972544be`
  received exactly `Which store?` (native session `c8519242-21ae-426b-9e01-bac1f6103ad5`);
  `3130fa39` received a `tasks`-tagged complete object instead of Plan
  (`8d02d776-3bb2-4f46-b019-ae886142ab9a`). Both failed closed before a gate.
  The nominal missing-prompt attempt `fe0ba370` also emitted the wrong phase,
  so it was not counted for that case. Its retry `3922431f` received a `plan`
  decision with an ID and choices but no prompt (`6753dd78-5877-47f8-9519-f4e8dfc93495`).
  The installed wrapper blocked at `plan_verdict_1` with no invented question
  or verdict. All these cases preserved the completed Plan artifacts and left
  readiness unknown; no Tasks, Analyze, or finalization ran.
- **Recovery and live task-only remediation limit:** Run `629988c8` first timed
  out in native Plan after 610 seconds. With permission, the same run resumed
  from the failed step and completed Plan. Initial Analyze and all five
  Tasks -> Analyze remediation rounds returned one task-only HIGH: T002
  omitted the canonical `Greeting.text` citation. The report's finding ID varied
  (`C1`/`E1`); the cause and `route: tasks` did not. No Plan or Clarify
  was rerun during remediation. All six captured task lists retained the
  literal subprocess check and omitted the citation. Installed finalization
  (`bc3248f2-0528-4526-b257-094d09a7a3bf`) reported **not ready (findings)**;
  actual hooks and full before/after copies confirmed Draft was unchanged.
  See the [lifecycle quickstart](../006-spec-status-lifecycle/quickstart.md)
  for hook evidence and the corrected-fixture follow-up.
- **Successful no-question run:** In corrected copy `31be88f3`, Clarify left
  the 1,115-byte spec unchanged, then Plan, Tasks and Analyze completed in
  order without a gate or remediation. The corrected Tasks referenced
  `Greeting.text`; the actual clean Analyze hook kept Draft. Verified
  post-completion finalization reported Ready and changed only Status.
- **Rejected Analyze counts, live controlled response:** `0789a458` asked an
  unrelated Tasks release-note question and was left unanswered at the user's
  request. It did not test a malformed Analyze response. In a separate
  consumer run, `c81a37f0`, native Analyze `c36b9d24-1efd-431b-b340-0d3a532ed254`
  executed the actual status hook, then emitted Analyze's JSON without `high`.
  The run failed at `analyze_invalid` before any remediation or finalization.
  The installed wrapper (`ac03c579-d4a2-44d6-b0c8-ff7210f06b45`) reported
  Analyze round 1 and unknown readiness; completed artifacts and Draft remained.
- **CRITICAL spec variant:** The controlled disposable fixture in `88f9d48b`
  introduced a contradictory stdout requirement after initial Tasks. Native
  Analyze `3bbddbc1-73c2-41f5-b12a-fe2eb8531e1d` reported one CRITICAL finding
  in the spec with `route: clarify`, and its helper kept Draft. The run paused
  at `fix_spec_verdict_1`, received the exact selected `Hello! followed by LF`,
  applied the change and reached a Plan regeneration gate. After the user's
  exact `Yes`, Plan completed. A subsequent Tasks gate asked for both a
  contract choice and an unrelated free-text release note. The user skipped
  the release note; no verdict or resume was sent. This attempt does not
  verify the CRITICAL variant's post-fix Tasks and Analyze.
- **Completed CRITICAL variant:** Separate run `2fbd3b4a` used the same
  conflicting imported requirement without a release-note policy. Initial
  native Analyze `92dc255e-bc77-4bde-9ee4-97d98ef1e0d8` reported one CRITICAL
  spec finding with `route: clarify`. Clarify fix removed the contradictory
  requirement, then Plan, Tasks and Analyze reran in that order. Native
  Analyze `84452a27-de68-481b-95a6-52312ea76286` returned zero findings and
  its intermediate hook left Draft unchanged. The run completed ready.
  The independent full snapshots around post-completion finalization
  (`40ab1b12-0171-4581-8693-109d1dd63dc0`) differed only at Status. No prior
  run was resumed; `88f9d48b` remains paused.
- **T018 passed:** The live scenarios above cover the required gates, exact
  forwarding, all three remediation routes, persistent HIGH, consent and
  preflight refusals, cancellation versus abort, and failed-output reporting
  and recovery. The controlled Clarify limit, exhaustive malformed-outcome
  matrix and dispatcher portability checks are recorded separately as
  structural evidence, as allowed by their scenarios.

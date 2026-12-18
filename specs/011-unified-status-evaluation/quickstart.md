# Quickstart: Validate Unified Status Evaluation

Use Spec Kit v1.4.8, Python 3, Git, and a supported Copilot integration. Run project tests
from this checkout, but install and exercise Factory only in disposable consumer projects.

```text
python -m unittest discover -s tests -p "test_status*.py"
python -m unittest discover -s tests -p "test_graduate*.py"
python -m unittest discover -s tests
```

In an empty directory on both Windows and Linux, run `specify init --here --integration copilot`
and `specify extension add --dev <absolute-path-to-factory-package>` (the checkout's
`src/factory` directory). Run the following scenarios using the
[Status contract](contracts/status.md) and compare the reported reasons and on-disk files.

| Scenario | Expected |
|---|---|
| Specify, Plan, Tasks, then clean Analyze | Draft before Analyze; Ready afterward with a fresh Analyze record. |
| Edit a freshly generated Plan, or run Analyze with a High finding | Draft with the matching rule reason. |
| Run Graduate with successful Analyze | Analyze evidence exists; the captured phase result is one unchanged Analyze object. |
| Converge appends tasks to Ready with checked work or to Completed | Ready afterward in both cases; evidence is unchanged. Check every task to reach Completed. |
| Check tasks on a Ready or Completed implementation fixture; compare with a Draft fixture | Zero transitions to Draft from Ready or Completed while FR-004a or P2 applies. A mixed Draft fixture still goes through R1–R9. |
| Make a prerequisite stale, then repair it | Status reports and corrects affected transitive dependents, regardless of target argument order. |
| Use the former JSON array on an otherwise qualifying spec, then repeat with all tasks checked | The first run reaches R7 and diagnoses the declaration. The second reaches P2, becomes Completed, and does not diagnose the declaration through R7. |
| Add a marker outside versus inside excluded Markdown on a spec that reaches R9 | Only the visible marker fails R9. |
| Re-evaluate the same settled state through a hook and the public command | Equal verdicts and reasons; a repeated run makes zero writes. |

## Focused acceptance fixtures

Use fresh copies of the disposable project for these cases. Record baseline and Analyze
evidence before the run so it is possible to distinguish preserving existing evidence from
publishing no new evidence.

| Case | Setup and action | Expected |
|---|---|---|
| Reported standalone failure | In a disposable Spec Kit v1.4.8 Copilot consumer, start from Ready with verified evidence and unchecked tasks only. Snapshot the evidence files, remove `tasks.md`, and invoke the installed native Analyze skill for that spec. Let the invocation use the configured Factory failure handoff; do not invoke completion separately. | The missing-task prerequisite failure remains visible. Factory evaluates and corrects the stale spec to Draft; all pre-existing records are byte-for-byte unchanged and no evidence record is added. |
| Managed child failure before after-hook | Use the same stale Ready state. Run Graduate with a controlled native child that exits nonzero before invoking its after-hook; use the Graduate phase harness to observe the launcher's result. | The launcher requests evaluation and the spec becomes Draft. The original child failure is preserved, evidence is unchanged, and no success-shaped phase object appears on captured stdout. |
| Promotion followed by immediate rerun | Start with a Draft spec with current Plan, Tasks, and clean Analyze evidence, all tasks unchecked, and all other readiness rules passing. Run `/speckit-factory-status <spec-id>` twice without an intervening edit. | First run changes only Status to Ready. The second reports `unchanged`, leaves Ready and all evidence intact, and records zero writes in the write guard harness. |
| Missing evidence and rule precedence | Prepare three Ready specs with no Plan or Tasks baseline and no Analyze record. Give the first all checked tasks, the second both checked and unchecked tasks, and the third only unchecked tasks. Evaluate all three. | First is Completed under P2, second stays Ready under FR-004a, and third becomes Draft because it reaches R1–R9. |
| A later guarded write fails | Use two independent Ready targets with stale evidence. In the guarded-write harness, allow the first Status correction to finish, then change an input for the second before the guard checks it. Repeat with an unconfirmed second write instead. | First remains Draft and is reported as corrected. Second is inconclusive with the corresponding cause and no claimed correction; on the input-change path no second Status write is attempted. |

## Implementation acceptance

- **Ubuntu (WSL)**: Full suite passed after convergence (204 tests, 10 skipped). The shell release tests
  also did not run because their required Bash/ZIP tool set was unavailable.
- **Windows**: The convergence suite ran 204 tests (13 skipped). Two unchanged Prepare
  workflow cases failed before validation with an invalid Python launcher; both passed on
  rerun with a temporary, invocation-local `python3` launcher that pointed to the working
  interpreter. All other non-skipped cases passed on the first run. No project or system
  configuration was changed. The shell release tests lacked the required Bash/ZIP tool set.
- **Windows and Ubuntu (WSL), Spec Kit v1.4.8**: The disposable consumer harness verified
  Analyze evidence publication with one unchanged captured Analyze object and the managed
  child failure path. The failing child exited with code 7; Graduate preserved the code
  and diagnostic, left the evidence unchanged, and corrected the stale spec to Draft
  without emitting a phase object.
- **Windows and Ubuntu (WSL)**: The Status harness verified a reported failure supplied
  to the completion entry point, Converge without evidence publication, Draft-to-Ready
  promotion with a zero-write rerun, task precedence over missing evidence, dependency
  corrections, and preservation of an earlier correction when a later write fails.
- **Windows, live standalone Copilot with Spec Kit v1.4.8 (T007/T027)**:
  Analyze ran its Factory pre-hook, then the native prerequisite script exited with code
  1 and reported `tasks.md not found`. The same Copilot invocation resolved the feature
  with `-PathsOnly`, then called the installed Status helper's `complete` entry point with
  `outcome: failed` and no receipt. Factory reported Ready to Draft with `artifact_missing`
  and `analysis_unreadable`; the existing Plan, Tasks, and Analyze evidence was byte-for-byte
  unchanged, and the final reply still reported the original prerequisite failure. The
  outer prompt-mode Copilot process exited 0 after reporting the error; this verifies a
  reported native failure, not interception of an unmanaged process exit. Spec Kit v1.4.8's
  [Analyze prerequisite abort](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L65-L74)
  precedes its [ordinary after-hook](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L224-L228).
- The evaluator builds the full discovery index once. Each guarded write rechecks the
  configured scope, relevant paths and their normalized aliases, and the inputs used
  for that verdict without rereading unrelated specs. A settled rerun performs no writes.

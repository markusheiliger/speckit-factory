# Quickstart: Validate Status and Artifact Freshness

These are implementation-phase checks. Run them after implementing the plan; planning does
not install the replacement skill or create records for existing artifacts.

## Set up an isolated consumer

1. Use a disposable project with Git, Python 3.11+, Spec Kit CLI v1.4.8 (also exercise the
   current supported release if different), and Copilot. From that project root, run
   `specify init --here --integration copilot --integration-options="--skills"`.
2. Install the implemented Factory source using `specify extension add --dev` followed by
   the absolute path to the checkout's `src/factory` folder. Use `specify extension list --json`
   and inspect installed skills and `.specify/extensions.yml`: each of the seven existing
   mandatory status hooks points to `speckit.factory.status`. The two observational pre-hooks
   point there too; Timestamp and unrelated hooks are unchanged.
3. In Copilot, use `/speckit-specify` for a disposable feature, then run `/speckit-plan` and
   `/speckit-tasks`. Confirm the command used measured input buffers and successfully saved the
   measured output in each attempt, and that the matching after-hooks published both baselines.
   Before/after snapshots alone, or a run without verified hooks, do not pass.
   `/speckit-factory-status` should report `fresh` for both artifacts.

## Exercise the report

Record SHA-256 values and modification times of `plan.md` and `tasks.md` before each status-only
case; PowerShell provides `Get-FileHash` and `Get-Item` with `-LiteralPath` for the relevant
absolute paths. Compare the exact returned values again afterward. Report mode should also
leave the spec, feature selection, and freshness records unchanged.

| Scenario | Expected result |
|---|---|
| Two fresh artifacts; edit only the canonical Status value by hand | `fresh` for both; downstream bytes and write times unchanged. |
| Two fresh artifacts; use successful standalone Analyze with no critical findings and open tasks to change Draft to Ready | The hook uses `status`; both artifacts stay `fresh`; downstream bytes and write times unchanged. |
| With a fresh plan and stale tasks, change only Status by hand | Before and after, plan is `fresh` and tasks is `stale`. Both files retain the same hashes and write times. |
| In a separate fresh-plan/stale-tasks fixture, start at Draft with open tasks and run `/speckit-analyze` with no critical findings | Verify the actual `after_analyze` hook changes Draft to Ready. Before and after, plan is `fresh` and tasks is `stale`, and both files retain the same hashes and write times. |
| Starting from the same verified artifacts, make an equivalent requirement edit in two runs, with and without a Status change in the same save | The same affected artifacts are `stale` both times. Editing a Status mention in the body is not exempt. |
| In the disposable feature, temporarily move aside only the tasks evidence, then separately test with `tasks.md` absent | The first report shows `unknown` for tasks with a reason; the second shows `missing`. Neither changes the plan's result or recreates anything. |
| Change a tracked input between capture and completion, omit the capture, or cancel generation | No new evidence is published for the affected artifact; no unverifiable artifact is reported fresh. Valid prior evidence for other artifacts is untouched. |

For the mixed-freshness fixtures, change a requirement and regenerate only `plan.md` with
verified evidence. Keep `tasks.md` and its previous evidence, and choose a requirement change
that permits Analyze to complete without critical findings. Verify the starting freshness
report and Status before taking the hashes and write times. Recreate that starting state for
the hook case instead of reusing the spec already changed in the manual case.

## Challenge the generation evidence

Use controlled temporary feature fixtures in the status test suite, so these checks do not
depend on editor timing. Assert baseline contents and report results, not just a success code.

| Scenario | Expected result |
|---|---|
| Start with input A, deliver measured input B to native generation, then restore A before the after-hook | The consumed fingerprint differs from the current input. No new baseline is published even though the endpoints match. |
| Measure final output X, successfully save X, then replace it with Y before the after-hook | The saved artifact no longer matches X's pre-save digest. No new baseline is published. |
| Provide matching current hashes but omit the confirmed final save, supply a template seed, or use another attempt's receipt | The after-hook declines publication with a reason. Native completion and any valid lifecycle transition are not gated. |

In each case retain any prior record. The report returns `unknown` with a reason if no record
can verify the current output.

## Check lifecycle and migration

Repeat the lifecycle cases in [the existing lifecycle quickstart](../006-spec-status-lifecycle/quickstart.md),
using the new skill name for every hook and Graduate finalization. Include standalone high-only
findings, the same findings during Graduate, successful Graduate finalization with open tasks,
complete vs incomplete implementation, convergence with and without appended tasks, and failed
or ambiguous outcomes. Include a Graduate continuation and confirm old receipts cannot be used
and each captured phase still returns exactly one JSON object. Compare the spec bytes before
and after a status hook; only the designated value may change.

In another disposable project with the prior Factory installation, follow the
[verified upgrade procedure](../../README.md#upgrade-an-existing-factory-install) without deleting
untracked skill files as a workaround. Check that the four retired names are gone from registered
Factory surfaces, all new hooks resolve, and existing artifacts without evidence report `unknown`
without file changes. Confirm unrelated files, skills, and hook settings are preserved.

## Repository checks

From the Factory checkout root, with the current development dependencies and tools installed:

```powershell
python -m unittest discover -s tests -p "test_status*.py"
python -m unittest discover -s tests
```

The fixture-driven workflow checks do not replace the consumer project exercise. In the
consumer validation record, distinguish a missing or omitted hook from a passing transition.

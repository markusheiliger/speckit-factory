# Quickstart: Development Status Hooks

Run every step from the repository root. Use `python` on Windows and `python3` elsewhere.

## Prerequisites

- Spec Kit v1.4.8 (`specify --version`).
- Spec 012's `dev-spec-status` skill is present.
- The registrations, the `SKILL.md` update, the `AGENTS.md` update, and the test changes are
  implemented.

## 1. Structural checks (SC-001, SC-005)

```powershell
python -m unittest discover -s tests -p test_dev_status_skill.py
```

**Expected**: All tests pass.

Then, as a negative check, temporarily make each change below to a scratch copy of the parsed
configuration inside the tests. Each must fail: a `factory` entry, a second command, a missing
event, an extra event, a non-empty `condition`, and `installed: [x]`.

## 2. Spec Kit sees the registrations (SC-001)

Using Spec Kit's own Python environment, call `HookExecutor(Path.cwd()).get_hooks_for_event(e)` for
all 18 events. Also run `specify extension list`.

**Expected**:

- `get_hooks_for_event` returns exactly one `dev`/`dev-spec-status` hook for each event.
- `specify extension list` still reports "No extensions installed."

## 3. After-hook completes a spec (SC-002)

At the end of this feature's own `/speckit-implement`, the `after_implement` hook runs for
`specs/013-dev-status-hooks`.

**Expected**: `after_implement: specs/013-dev-status-hooks — corrected: Draft → Completed`. No
separate request is needed.

## 4. Skip without a spec (SC-003)

Run `/speckit-constitution` with no changes requested, or invoke the skill in hook context for
`before_constitution` and `after_constitution`.

**Expected**: Two `skipped (no spec in scope …)` lines. All `specs/*/spec.md` hashes are unchanged
before and after.

## 5. Zero-write repeat (SC-004)

Run a read-only spec command twice on a completed spec, for example `/speckit-analyze
specs/012-dev-status-skill`.

**Expected**: Each pre-hook and after-hook reports `unchanged`, and the `spec.md` hash is
unchanged.

## 6. Explicit target differs from the saved selection

Run `/speckit-analyze specs/012-dev-status-skill` while `.specify/feature.json` points to spec 013.

**Expected**: The hooks evaluate `specs/012-dev-status-skill`, not spec 013.

## 7. Failure isolation (FR-005)

Simulate a failure by invoking the hook with an interpreter that cannot run.

**Expected**: The failure is reported once, and the triggering command still completes.

## 8. After a Spec Kit upgrade (research R6)

**Expected**: The 18 `dev` registrations and `installed: []` are unchanged.

## Acceptance record

### Step 2: registrations (T006, 2026-12-18, specify 1.4.8)

- `HookExecutor(Path.cwd()).get_hooks_for_event(e)` for all 18 events: 18/18 return exactly one
  `dev`/`dev-spec-status` hook. `format_hook_message("after_implement", ...)` renders
  `**Automatic Hook**: dev` with `EXECUTE_COMMAND: dev-spec-status`.
- `specify extension list`: "No extensions installed."

### Step 4: skip without a spec (T009, 2026-12-18)

- Handled `before_constitution`, `after_constitution` and `before_specify` in hook context by
  following the `Hook invocation` rules. Each printed one line,
  `dev-spec-status: skipped (no spec in scope for <event>)`, and the evaluator did not run.
- SHA-256 of all 13 `specs/*/spec.md` files: unchanged before and after.

### Steps 5–7: repeat, explicit target, failure (T014, 2026-12-18)

- **Step 5**: two hook-context evaluations of `specs/012-dev-status-skill` (exit 0 both times):
  `before_analyze: specs/012-dev-status-skill — unchanged: Completed [target]`. The `spec.md`
  SHA-256 was unchanged.
- **Step 6**: during those runs, `.specify/feature.json` pointed to
  `specs/013-dev-status-hooks`. The evaluated target was the explicit `specs/012-dev-status-skill`,
  and spec 013 was not touched.
- **Step 7**: a helper error payload (invalid JSON on stdin) returned exit 1 and
  `{"status": "error", "message": "Expecting value: line 1 column 1 (char 0)"}`. Per the skill it
  is reported once (`dev-spec-status failed: Expecting value …; no correction is claimed`), not
  retried, and control returns to the triggering command.

### Step 8: survival across configuration changes (T015, 2026-12-18, specify 1.4.8)

Run in a disposable copy of the repository (without `.git`), never this checkout:

- `specify extension add <throwaway> --dev` (one optional `after_plan` hook) and then
  `specify extension remove throwaway --force`: all 18 `dev`/`dev-spec-status` entries were
  unchanged after each step. `installed` returned to `[]`, and no Factory text appeared.
- `specify integration upgrade` without `--force` refused to run, because the copied
  `speckit-*` skills differ from the recorded hashes. With `--force`, the Copilot integration
  upgraded successfully, `.specify/extensions.yml` was byte-identical afterwards, and the
  regenerated skills still checked the same 18 lifecycle events.

### Full suite (T016, 2026-12-18)

- `python -m unittest discover -s tests`: 224 tests, 13 skipped. The only failures are the two
  known `test_prepare.WorkflowRunTests` cases (`test_invalid_report_fails_the_run`,
  `test_shell_only_run_installs_and_records_outcome`), caused by the broken Windows `python3`
  alias. Both pass with a temporary `python3.cmd` launcher on `PATH`. No regressions.

### Step 3: after-hook completes the spec (SC-002, 2026-12-18)

- At the end of this feature's `/speckit-implement`, the `after_implement` hook ran
  `dev-spec-status` for `specs/013-dev-status-hooks`:
  `after_implement: specs/013-dev-status-hooks — corrected: Draft → Completed   [target]   reasons: P2/tasks_complete`.

# Quickstart: Development Status Skill

Run every step from the repository root. Use `python` on Windows and `python3` on Linux or macOS.

## Prerequisites

- Python 3 is available. The repository is at the Spec Kit v1.4.8 baseline.
- The skill, the `.specify/extensions.yml` cleanup, and the `AGENTS.md` section are implemented.

## 1. Structural checks

```powershell
python -m unittest discover -s tests -p test_dev_status_skill.py
```

**Expected**: All tests pass. Together they show that:

- the skill uses only `evaluate` with `spec_ids`;
- `.specify/extensions.yml` has no `factory` entry and no hooks;
- `AGENTS.md` documents the skill.

## 2. Evaluate the eleven existing specs (SC-001, SC-003)

Immediately before running, snapshot `git status --porcelain` and SHA-256 hashes of every
`specs/*/spec.md`, `.specify/feature.json`, and `.specify/extensions.yml`. Also record:

- the hash of `.specify/feature.json`;
- whether `.specify/factory/` exists (expected: no).

Invoke the skill with `specs/001-…` through `specs/011-unified-status-evaluation`.

**Expected**:

- Specs 001–010 are `unchanged` at `Completed` (P2).
- Spec 011 is `corrected` from `Draft` to `Completed` (P2: all 34 tasks are checked).
- `git diff` shows only spec 011's Status line changed by this run.
- `.specify/feature.json` is byte-identical.
- No `.specify/factory/` directory exists.

## 3. Zero-write rerun (SC-002)

Invoke the skill again with the same IDs.

**Expected**: Every result is `unchanged`, and `git status` shows no new modifications.

## 4. Targeting and failure paths (FR-003, FR-007, Edge Cases)

- Invoke with no IDs. **Expected**: The skill shows usage, and the evaluator does not run.
- Invoke with `specs/999-missing`. **Expected**: An `inconclusive` result for that ID only. Other
  requested IDs are evaluated normally.
- Invoke with an ambiguous shorthand, for example `0`, together with `011`. **Expected**: An
  `inconclusive` result for `0` and a normal result for spec 011.
- Make the interpreter unavailable, or force the helper to return a non-`ok` result.
  **Expected**: The skill reports the failure, claims no correction, and does not retry.

## 5. No Factory hooks (SC-004)

Search `.specify/extensions.yml` for `factory`; there are zero matches. Then run any native
Spec Kit command, such as `/speckit-analyze` (read-only).

**Expected**: The command reports no Factory pre-hooks or post-hooks.

## 6. After a Spec Kit upgrade (research R6)

After any `specify integration upgrade`, confirm `.github/skills/dev-spec-status/SKILL.md` is
unchanged.

## Acceptance record

Recorded 2026-12-18 on Windows, Python 3.13.17, Spec Kit baseline v1.4.8.

- **Step 2 (SC-001, SC-003)**: The skill was run on `specs/001-…` through `specs/011-…`. Exit
  code 0, top-level `status` was `ok`. Results: 10 `unchanged` (`Completed`, `P2/tasks_complete`)
  and `specs/011-unified-status-evaluation — corrected: Draft → Completed [target]`
  (`P2/tasks_complete`).
  - In the before/after snapshot, only `specs/011-unified-status-evaluation/spec.md` changed, and
    its Status line now reads `**Status**: Completed`.
  - `git status --porcelain` was identical before and after.
  - `.specify/feature.json` was byte-identical, and no `.specify/factory/` directory exists.
- **Step 3 (SC-002)**: Immediate rerun: 11 `unchanged`, all `spec.md` hashes identical, zero
  writes.
- **Step 4**:
  - `specs/999-missing` together with spec 010: `inconclusive` (`P1/spec_not_indexed`) for that ID
    only; spec 010 was `unchanged`.
  - The shorthand `0` matches 12 folders, so it was passed unchanged with spec 011: `0` was
    `inconclusive` (`P1/spec_not_indexed`), and spec 011 was `unchanged`.
  - A helper error (empty `spec_ids` payload) gave exit code 1 with
    `{"status": "error", "message": "Supply a nonempty list of exact project-relative spec IDs."}`.
    The skill reports this message and claims no correction.
  - With no spec IDs, the skill shows its usage and does not run the evaluator (enforced by
    `SkillContractTests`).
- **T009 (US2 scenario 2)**: `test_completion_and_implementation_precede_missing_evidence` in
  `tests/test_status.py` passed. Without recorded evidence, a `Completed` spec with an unchecked
  task becomes `Ready` under FR-004a.
- **Step 1**: `python -m unittest discover -s tests -p test_dev_status_skill.py` ran 8 tests, OK.
- **Step 5 (SC-004)**: `.specify/extensions.yml` contains no `factory` text.
  - `specify extension list` (Spec Kit 1.4.8) reports "No extensions installed."
  - Spec Kit's `HookExecutor.get_project_config()` returns
    `{'installed': [], 'settings': {'auto_execute_hooks': True}, 'hooks': {}}`.
  - `get_hooks_for_event` returns `[]` for `before_specify`, `after_specify`, `after_plan`,
    `after_tasks`, `after_analyze`, `before_implement`, `after_implement`, and `after_converge`.
- **Full suite (T011)**: 215 tests, 13 skipped. Two Prepare workflow tests failed only because of
  the broken Windows `python3` alias:
  - `test_invalid_report_fails_the_run`
  - `test_shell_only_run_installs_and_records_outcome`

  Both pass with a temporary process-local `python3.cmd` launcher. There are no regressions.

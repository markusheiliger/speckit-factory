# Quickstart: validate Graduate flow control and consent

Run these checks after implementation. Automated checks run from this repository; manual checks
run only in a disposable consumer project, never in this repository (constitution, Development
Workflow and Quality Gates).

## Automated checks

Prerequisites: Python 3, `pip install -r requirements-dev.txt`, and Spec Kit CLI 1.4.8 or later on
`PATH` for the end-to-end tests (they skip with a reason otherwise; a skip is not a pass).

```sh
python3 -m unittest discover -s tests -p "test_graduate_*.py"
python3 -m unittest discover -s tests -p test_extension.py
```

Expected: all pass with no skips on a machine that has `specify`. Coverage to confirm in the
output (spec SC-001, SC-002):

| Area | Test module |
|---|---|
| Transition table, both limits, every Analyze route, mixed findings | `test_graduate_controller.py` |
| Answer validation: cancelled, unanswered, malformed, wrong choice | `test_graduate_controller.py` |
| Consent: grant, decline, reuse, other user, other clone, other worktree, stale scope, revoke, opt-out, git status | `test_graduate_controller.py` |
| Lease: concurrent start, stale takeover | `test_graduate_controller.py` |
| Shipped workflow end to end, pause and continuation at every pause point, failure and retry, budget, direct start without consent | `test_graduate_workflow.py` |
| Request and outcome files | `test_graduate_phase.py` |

Run the full suite on **Windows and Linux** and record both results below.

## Manual checks in a disposable consumer project

1. Create an initialized Spec Kit project with the Copilot integration and skills, make it a git
   repository, add a worktree, and install Factory from this checkout:

   ```sh
   specify extension add --dev /absolute/path/to/speckit-factory/src/factory
   ```

2. Write a small `spec.md` with an open question, select the feature, and run
   `/speckit-factory-graduate`. Expected: Graduate asks for consent once, then relays Clarify's
   questions in the chat.
3. Answer; let the flow reach a readiness result. Expected: **ready** or a **not ready** result,
   followed by a Status line.
4. Run `git status`. Expected: no new or changed files from consent; feature artifacts only.
5. Run Graduate in the worktree. Expected: no consent question.
6. Run `/speckit-factory-graduate revoke-consent`, then start the workflow directly:

   ```sh
   specify workflow run .github/skills/speckit-factory-graduate/workflows/graduate.yml --input feature=specs/<feature> --json
   ```

   Expected: the run fails before any phase with the `consent_missing` error naming
   `/speckit-factory-graduate`.

## Recorded results

| Platform | Automated suite | Manual checks | Date | Notes |
|---|---|---|---|---|
| Windows | 274 tests, 12 skipped. All Graduate, Status and extension tests pass; 2 Prepare workflow tests fail (`test_shell_only_run_installs_and_records_outcome`, `test_invalid_report_fails_the_run`) | Pending | 2026-12-18 | The Prepare failures predate this spec: this machine's `python3` is the Microsoft Store alias, which `prepare.yml`'s shell steps call. Prepare files are unchanged. Two failures found by the first run (a harness helper used by `test_status_consumer.py` and a Status finalization phrase) were fixed and those modules rerun green. |
| Linux (or WSL2) | 274 tests OK, 10 skipped | Pending | 2026-12-18 | WSL2 Ubuntu, Python 3.14.4, Spec Kit 1.4.8, run on a copy in the Linux filesystem. Skips include the release script tests (no `zip`/`unzip`). |

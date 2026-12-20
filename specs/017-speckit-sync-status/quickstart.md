# Quickstart: validate the Spec Kit sync workflow

Validation guide for spec 017. Behavior details are in the
[GitHub workflow contract](contracts/sync-github-workflow.md), the
[sync helper contract](contracts/sync-speckit-workflow.md) and the
[data model](data-model.md).

## Prerequisites

- **Spec Kit 1.4.8** CLI on `PATH`: `specify --version` prints `specify 1.4.8`.
- **Python 3.7+**. Use `python` on Windows and `python3` on Linux and WSL.
- **WSL** for the Linux runs: copy the repository to `/tmp` with `tar`, without `.git`, and put
  `~/.local/bin` on `PATH`.
- **For the live run (L1–L10)**:
  - a disposable GitHub repository;
  - a fine-grained personal access token with the **Copilot Requests** permission;
  - the GitHub CLI (`gh`) authenticated for that repository.

## A. Automated tests (no Copilot)

```text
python -m unittest discover -s tests -p test_sync_workflow.py
python -m unittest discover -s tests -p test_sync.py
python -m unittest discover -s tests -p test_extension.py
python -m unittest discover -s tests -p test_prepare.py
python -m unittest discover -s tests -p test_graduate_workflow.py
python -m unittest discover -s tests
```

Expected: all pass on Windows and on Linux (WSL). Each test file covers:
- **`test_sync_workflow.py`**:
  - triggers (`push` and `workflow_dispatch` only; required `spec_ids`);
  - the `env` templates and `vars.*` overrides;
  - `permissions: {}` at the top, and per-job permissions;
  - concurrency without cancelling;
  - no `matrix`, and no reference to `status.py` or its modes;
  - no embedded scripts: every step is a `uses:` action or a single command, and every helper it
    names exists in `src/factory/github/workflows/speckit-sync/` (SC-007);
  - the secret check (`evaluate.py secret`) runs before any install, and its message links the
    absolute help URL;
  - the evaluate job's `timeout-minutes` comes from `detect`'s `timeout_minutes` output;
  - the `apply` job uses only `github.token`.

  It also runs the helpers directly with Python (no shell, same on Windows and Linux):
  - **`affected.py`**: nested files, several specs, deleted specs, files outside specs, additional
    roots, a changed `spec-locations.json`, a first push (zero `before`), a force push with and
    without its previous commit, the last-successful-run base (stubbed `gh`), and an empty result.
    Manual starts: IDs without `specs/`, duplicates, `*`, `;`, `$` and `{{` kept verbatim, empty
    input, and the wrong branch.
  - **`versions.py`**: both Spec Kit files and the fallback, missing files, the registry entry,
    disagreeing records, `0.0.0` with and without committed files, template substitution with
    and without a variable override, and `timeout_minutes` for 1, 24 and 30 batches.
  - **`evaluate.py`**: `secret` with and without the token; `speckit` with a matching and a
    different stub `specify --version`; `factory` with committed files, without them, without
      `sync.yml` after install, and with a version mismatch (stub `specify`); `ids` with unsafe IDs,
      recorded versions, sources and `factory_from`; `report` with and without corrections, with
      `inconclusive` warnings, and for a failed batch (`summary.md` only → summary published,
      `corrections=false`); no `summary.md` → nothing.
  - **`apply.py`**: a clean push that stages only the patch files; a moved branch (retried once,
    then failed); a protected branch (pull request created, then updated), using a local bare
    remote with a rejecting `pre-receive` hook and a stubbed `gh`.
- **`test_sync.py`**: `sync.py` with the real Spec Kit CLI in a temporary project with Factory
  installed `--dev`, and `tests/fake_copilot.py` first on `PATH`. The fake prints plain text:
  progress lines that name IDs, then the report. It covers:
  - one call per batch, and 51 IDs → 2 calls;
  - a corrected spec, a dependent correction, an `unchanged` spec and an `inconclusive` spec;
  - the last matching line decides when an earlier progress line names the same ID;
  - a missing report line → `inconclusive`;
  - an unsafe ID;
  - a failed run, a timed-out step and truncated output → exit 1 with no patch;
  - a patch restricted to spec locations;
  - IDs never reach a shell: the fake Copilot records its exact argument list, including
    `--silent --no-ask-user`.
- **`test_prepare.py`**: workflow units, as listed in the
  [Prepare unit contract](contracts/prepare-workflow-units.md#tests-teststest_preparepy).
- **`test_extension.py`**: manifest resources (Status has none; Prepare lists every bundle file),
  the `sync.yml` declaration (one `command` step, `capture: true`), the companion page (Mermaid
  blocks with `curve: linear`, absolute help links) and docs links.

## B. Consumer check of the helper (Windows and WSL)

In a disposable Spec Kit project (`specify init --integration copilot`, Factory installed with
`specify extension add --dev <repo>/src/factory`), with two specs:

| Step | Command | Expected |
|---|---|---|
| C1 | Check the last open task of a `Draft` spec, then run `python <project>/.specify/extensions/factory/workflows/sync.py --ids-file ids.json --out out` with the real Copilot CLI signed in | `out/results.json` lists the spec as `corrected` `Draft → Completed`; `out/corrections.patch` changes only its `spec.md` |
| C2 | Same, with an unknown ID in `ids.json` | That ID is `inconclusive` with the Status report's diagnostic, and the exit code is 0 |
| C3 | `specify workflow run .specify/extensions/factory/workflows/sync.yml --input spec_ids=<id>` | Completes. `.specify/workflows/runs/<id>/state.json` holds the captured plain-text report, ending with the Status result line |

Record the results for both platforms below.

## C. Live run in a disposable GitHub repository

1. Create a repository with a Spec Kit project (Copilot integration) and Factory installed at a
   release version. Commit everything, including `.specify/extensions/` and `.github/skills/`.
2. Run `/speckit-factory-prepare`, then commit `.github/workflows/speckit-sync.yml`, the folder
   `.github/workflows/speckit-sync/` and the Prepare manifest. Open the folder on GitHub: its
   `README.md` renders with the flowcharts.
3. Add the secret `COPILOT_GITHUB_TOKEN` and enable "Allow GitHub Actions to create and approve
   pull requests".

| Step | Action | Expected |
|---|---|---|
| L1 | Push a change outside specs to the default branch | The run ends after `detect`, and nothing is installed |
| L2 | Push to another branch | The run's jobs are all skipped |
| L3 | Push a change that checks a `Draft` spec's last task | One Copilot session. The summary shows `corrected Draft → Completed` and the versions. A bot commit with only that `spec.md` lands, and it starts no new run |
| L4 | Push two specs where one depends on the other | Both are evaluated in one Status call, and the dependent correction is listed separately |
| L5 | Start it manually from another branch | Fails in `detect` with the branch message |
| L6 | Start it manually on the default branch with `specs/<x> <x> unknown` | One result per distinct ID; `unknown` is `inconclusive` (a warning), and the run succeeds |
| L7 | Remove the secret and push a spec change | Fails at the secret step, and nothing is installed |
| L8 | Protect the default branch (require pull requests) and push a stale Status | A "Status corrections (Spec Kit sync)" pull request is opened; a second run updates it |
| L9 | Set the repository variable `FACTORY_SOURCE` to a custom URL and delete the committed extension | The summary shows the overridden source, and Factory is installed from it |
| L10 | Edit `.github/workflows/speckit-sync/apply.py`, then run Prepare with a newer Factory | Every file of the unit is reported `skipped-modified`, naming `apply.py`; nothing changes |

## Recorded results

| Check | Windows | Linux (WSL) | GitHub |
|---|---|---|---|
| A | Pass: full suite, 399 tests, 15 skipped (release scripts need `bash`, `zip`, `unzip`); `test_sync_workflow.py` re-run after the `gh api --method GET` fix: 50 pass; no `__pycache__` under `src/factory/github/` | Pass: full suite, 395 tests, 10 skipped (no `zip`); Spec Kit 1.4.8, Python 3.14.4; no `__pycache__` under `src/factory/github/` | — |
| C1–C3 | Pass (Copilot CLI 1.0.129-5, Spec Kit 1.4.8; disposable project in `%TEMP%`, Factory `--dev` from `src/factory`, `COPILOT_ALLOW_ALL=true`). C1: `specs/001-alpha` `corrected` Draft → Completed, exit 0 in 38 s, `corrections.patch` changes only its `spec.md` Status line. C2: `specs/002-beta` `unchanged`, `specs/999-unknown` `inconclusive` with "The spec is not indexed…", exit 0. C3: run `completed`, `state.json` `exit_code` 0, not truncated or timed out, stdout ends with "`specs/001-alpha`: **Corrected** from **Draft** to **Completed** …" | Pass (Copilot CLI 1.0.129 installed with npm, Spec Kit 1.4.8, Python 3.14.4; disposable project in `/tmp`, Factory `--dev` from a copy of `src/factory`, `COPILOT_ALLOW_ALL=true`). C1: `specs/001-alpha` `corrected` Draft → Completed, exit 0 in 10 s, patch changes only its `spec.md` Status line. C2: `specs/002-beta` `unchanged`, `specs/999-unknown` `inconclusive` with "Factory has not indexed this spec…", exit 0. C3: run `completed`, `exit_code` 0, not truncated or timed out, stdout ends with the "`specs/001-alpha` — **Corrected** from `Draft` to `Completed` …" line | — |
| L1–L10 | — | — | Partial, 2026-12-20, disposable private repository `markusheiliger/sf017-live-202612201531` (deleted afterwards), Spec Kit 1.4.8 with Copilot, Factory dev build 0.1.26 committed, Prepare run; "Allow GitHub Actions to create and approve pull requests" enabled through the API (`can_approve_pull_request_reviews: true`); no `COPILOT_GITHUB_TOKEN` was provided. **L1** pass: "0 affected spec(s), mode changed", `evaluate` and `apply` skipped. **L2** pass: push to `other`, all three jobs skipped. **L5** pass: dispatch on `other` fails in `detect` with "Manual runs must be started from the default branch (main)." **L7** pass (secret never set): the first push ("4 affected spec(s), mode all") and a dispatch fail at "Check the Copilot secret" with "The repository secret COPILOT_GITHUB_TOKEN is not set" and the help link; nothing installed. **L6** partial: dispatch `specs/002-beta 002-beta unknown` on `main` → "3 affected spec(s), mode requested" (exact-string dedup; identity dedup happens in Status); evaluation stopped at the secret step. **L10** pass (local, byte-exact copy of the project, Factory `--dev` 0.1.27 from `src/factory`): `apply.py` `skipped-modified` "Managed file was changed locally", the other helpers and `README.md` `skipped-modified` "Not written because .github/workflows/speckit-sync/apply.py was changed locally", `speckit-sync.yml` `unchanged` (already matches the bundle), nothing written. **Not run**: L3, L4, L6 results, L9 (need the token); L8 (branch protection is unavailable for private repositories on the Free plan). Found and fixed: `evaluate.py factory` ran `specify extension add factory --from <url>` without input, and Spec Kit 1.4.8 always asks "Continue with installation? [y/N]" for `--from`, so CI aborted for projects without committed Factory files; it now answers `y`, and the test fake rejects an unconfirmed `--from` install. |

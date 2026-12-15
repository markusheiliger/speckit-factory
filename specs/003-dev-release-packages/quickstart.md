# Quickstart: Validate Dev and Release Packages

Contract: [contracts/release-workflow.md](contracts/release-workflow.md).

## Prerequisites

- Python 3 with `requirements-dev.txt` installed; `bash` and `zip` on PATH for the script tests.
  They are skipped otherwise, and a skip does not count as passing.
- Spec Kit CLI 1.4.8+ and a separate, fresh Spec Kit consumer project.
- Maintainer access to `markusheiliger/speckit-factory`.
- **Delivery rule (research R9)**: do not push until the US1 and US2 jobs and their tests are
  complete.

## 1. Local checks

```sh
python3 -m unittest discover -s tests
```

Expected: all tests pass. They cover:

- the `release.yml` structure, including the pinned action and its inputs;
- the `0.0.0` placeholder;
- version validation and `next-minor`;
- package stamping and contents;
- the readback of the packaged version.

## 2. Bootstrap and first dev build (US1)

1. With approval, run `git tag v0.0.0 origin/main` and then `git push origin v0.0.0`. Expected: no
   workflow run.
2. Push `main`, which contains `n` feature commits after `v0.0.0`. Note the time.
3. Expected:
   - A dev-build run publishes `dev` as a pre-release, not *Latest*, with one
     `speckit-factory.zip`.
   - The notes name `0.0.n` and the pushed commit.
   - No new commit appears on `main`.
4. This first build also confirms research R1 (the `0.0.n` arithmetic) and R7's risk (moving or
   creating `dev` across commits that change `.github/workflows/release.yml`). If either fails,
   stop and amend the plan.
5. In the consumer project, run:

   ```sh
   specify extension add speckit-factory --from https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip
   specify extension list
   ```

   Expected: version `0.0.n` is listed within 5 minutes of the run (SC-002).
6. Push two commits at once. Expected: `0.0.(n+2)`.
7. Push to another branch. Expected: no run.

## 3. Retry and tagged-commit skip

- Re-run a failed or finished dev-build run with *Re-run jobs*. Expected: it rebuilds the same
  commit with the same version.
- The *Actions* page offers no *Run workflow* button for this workflow (FR-002).
- After the promotion in §4, re-run the last dev-build run of the released commit `C`. Expected:
  the run succeeds with a notice that `C` is already released as `v0.1.0`, and `dev` is unchanged
  (FR-003).
- After pushing a newer commit, re-run an older dev-build run. Expected: the run succeeds with a
  notice that a newer commit exists, and `dev` still holds the newest build (FR-003).
- Push three commits in quick succession. Expected: GitHub cancels the superseded pending runs, and
  `dev` ends at the newest commit (SC-001).

## 4. Release by promotion (US2)

1. Edit `dev` (`0.0.x`, commit `C`), untick *Set as a pre-release*, and save. Note the time.
2. Expected, within 10 minutes (SC-004):
   - Tag `v0.1.0` points to `C`.
   - Release `v0.1.0` is *Latest*, and its package installs as `0.1.0`.
   - `dev` is a pre-release again.
   - `main` is unchanged.
3. Push a commit. Expected: dev build `0.1.1`.
4. Duplicate check (FR-009):
   1. Create a scratch branch `dup-test` from the release commit `C` and add one commit to it.
   2. Tag that commit `v0.2.0` and push only the tag. It isn't reachable from `main`'s later
      commits, so it doesn't change any dev version.
   3. Push one commit to `main` (dev build `0.1.x`), then promote `dev`.

   Expected: the run fails with "release or tag `v0.2.0` already exists", nothing is created, and
   `dev` is restored. If the dev build in step 3 reports `0.2.x` instead of `0.1.x`, the action
   is ignoring reachability (research R1); stop and amend the plan. Delete the tag and the branch
   afterwards.

## 5. Ignored releases and failures

- Publish a release with any other tag. Expected: a notice only and no package. Delete it
  afterwards.
- A manifest version other than `0.0.0` is caught locally by the placeholder test and the
  `package.sh` tests (§1). Because the workflow runs the test suite before packaging, such a push
  would also fail before publishing. No live check is needed.

## Results

Record the date, run URLs and outcome of each live check above here.

### 2026-12-16

Bootstrap tag `v0.0.0` was created on `a978a73`, followed by commits `b3ec8da`, `b7e52e6` and `cb59c3c`.

| Check | Outcome | Evidence |
|---|---|---|
| First dev builds (§2) | Two delivery defects found and fixed, both covered by regression tests. In `b7e52e6`, `runner.temp` isn't allowed in job-level `env`, so the run failed at startup. In `cb59c3c`, Info-ZIP read the job variable `ZIP` as options, which the test step caught before publishing. | Runs 49675150101 and 49675443896 |
| Dev build `0.0.3` (§2, R1, R7) | ✅ 3 commits after `v0.0.0` gave `0.0.3`. `dev` was created as a pre-release (not latest) with one `speckit-factory.zip` stamped `0.0.3` that includes `LICENSE`, and its notes carry both markers. | [Run 49675742303](https://github.com/markusheiliger/speckit-factory/actions/runs/49675742303) |
| Consumer install (SC-002) | ✅ In a fresh Spec Kit 1.4.8 project, `specify extension list` shows "Spec Kit Factory (v0.0.3)" installed from the stable `dev` URL. | Local |
| Re-run of an older run (§3, FR-003) | ✅ Re-running the `b7e52e6` run succeeded with the "newer commit" notice, and `dev` was unchanged. | Run 49675443896, attempt 2 |
| Promotion (§4, SC-003, SC-004) | ✅ Release `v0.1.0` is latest, its tag points to `cb59c3c`, its package is stamped and installs as `0.1.0`, and `dev` was restored as a pre-release. The release job took 14 s. | [v0.1.0](https://github.com/markusheiliger/speckit-factory/releases/tag/v0.1.0), run 49676102432 |
| Re-run of a tagged commit (§3, FR-003) | ✅ Re-running the `cb59c3c` dev build succeeded with "already released as v0.1.0", and `dev` was unchanged. | Run 49675742303, attempt 2 |
| Next push builds `0.1.1` (§4 step 3) | ✅ Pushing `92ee806` after the release produced `dev` "Development build 0.1.1", still a pre-release with one package; `v0.1.0` stayed latest. | [Run 49676473637](https://github.com/markusheiliger/speckit-factory/actions/runs/49676473637) |
| Duplicate release (§4 step 4), ignored release (§5), rapid pushes (§3) | Not run (the maintainer did not approve them in this session). | — |
| Tag move across workflow changes (R7) | ✅ The workflow token force-moved `dev` from `cb59c3c` to `92ee806`. No GitHub App token fallback is needed. | Run 49676473637 |

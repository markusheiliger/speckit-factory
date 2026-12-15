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

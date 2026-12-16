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

### 2026-12-16: T031 read-only reconciliation

- Confirmed both retry guard notices in the attempt logs: the
  [superseded commit](https://github.com/markusheiliger/speckit-factory/actions/runs/49675443896/attempts/2)
  kept `dev` unchanged, as did the
  [already-released commit](https://github.com/markusheiliger/speckit-factory/actions/runs/49675742303/attempts/2).
  These are not evidence of a same-version rebuild of a current, untagged commit.
- The [published workflow definition](https://github.com/markusheiliger/speckit-factory/blob/888d676f581f9f52d0ea3d00aba91fed94f195b6/.github/workflows/release.yml#L6-L10)
  has only `push` to `main` and `release: released` triggers; there is no `workflow_dispatch`.
  The only recorded release-triggered run is the
  [`dev` promotion](https://github.com/markusheiliger/speckit-factory/actions/runs/49676102432)
  that produced `v0.1.0`, which is still latest. The
  [current dev build](https://github.com/markusheiliger/speckit-factory/actions/runs/49757228165)
  published `0.1.3` at `888d676` with one ZIP. It does not show a rapid-push cancellation
  or a single push containing two commits.
- No historical run verifies rapid-push cancellation, duplicate-target rejection, or the
  ignored-release job. The earlier consumer install is recorded, but has no timestamp to
  independently verify SC-002's five-minute window. There is also no recorded off-main push
  with a corresponding absence of a run.

T031 remains open. To finish on Factory, obtain maintainer approval for:

1. A scratch-branch push (and cleanup) to check the off-main filter; a single two-commit
   push to `main`; then three separate rapid pushes to `main`. Record the version deltas,
   cancelled pending runs, and the final `dev` commit. Time a fresh consumer installation
   from one of the approved dev builds.
2. A re-run of the current untagged `main` build while its commit is still current, to verify
   the same version is rebuilt without promotion.
3. A scratch tag at the next promotion target (currently `v0.2.0`) on a commit outside
   `main`'s ancestry, followed by promotion of `dev`. Verify the duplicate rejection, no new
   release, and restoration of the pre-release; then remove the scratch tag and branch.
4. Publication and cleanup of a throwaway non-`dev` release and tag. Verify the ignored-job
   notice and that neither that release nor `dev` receives a new package.

No pushes, tags, release writes, or re-runs were performed during this reconciliation.

### 2026-12-16: T031 follow-up

Read-only recheck: remote `main` and `dev` both resolved to
`888d676f581f9f52d0ea3d00aba91fed94f195b6`. The published snapshot is still the
`0.1.3` pre-release from [49757228165](https://github.com/markusheiliger/speckit-factory/actions/runs/49757228165),
not the local uncommitted dev installation. `v0.1.0` remains latest; the published
workflow computes `v0.2.0` next and no such tag exists. Seven workflow runs, one
release event, no cancellation or ignored-release evidence. The four live groups
above remain unapproved. The duplicate test also requires a new main build after
pushing the scratch tag, before promotion. No new releases, installs from a timed
build, pushes, tags or reruns were performed. T031 stays open.

### 2026-12-16: approval boundary rechecked

- Read-only checks still show `main` and `dev` at
  `888d676f581f9f52d0ea3d00aba91fed94f195b6`, dev release `484039718`
  with one `speckit-factory.zip`, and latest stable `v0.1.0` at
  `cb59c3c8c0fca0737868a03aa72f46be90c47407`. No `v0.2.0` tag or new
  Actions run was found. The four live groups above remain pending.
- Proposed scratch refs are `refs/heads/validation/t031-off-main-20261216` and
  `refs/heads/validation/t031-duplicate-20261216`, plus
  `refs/tags/validation-ignored-20261216` for the ignored release. All were
  absent at the recheck. Recheck before use and specify the test commit SHAs
  before pushing. Use an isolated staging checkout, not the current workspace.
  Push and delete the off-main test branch; keep the duplicate-test branch
  local and push only `refs/tags/v0.2.0` from it.
- The two-commit push and the three rapid pushes would add commits to `main`
  and move the rolling `dev` package; cleanup must not rewind `main`.
  Record the two-commit version increment, the cancellation of superseded
  runs during the three fast pushes, and the final tag and ZIP version. For
  the timed consumer check, measure from the approved run's completion
  through successful installation from the stable `dev` URL and version
  verification in a fresh project (SC-002: less than five minutes).
  The current-build rerun is `49757228165` only while its head is still current
  and untagged; after any new push, use the new eligible run instead. The duplicate
  test would temporarily publish `dev` as a full release and rely on the workflow
  to restore its pre-release flag after rejecting the occupied target. Confirm
  `v0.2.0` stays on the scratch commit until cleanup and no stable release is
  created. Approve the scratch tag, the additional `main` commit to build a
  new dev package, promotion attempt, and scratch tag/branch cleanup together.
  The ignored-release test briefly publishes a non-`dev` release before deleting
  both the release and its tag.
- No writes were performed. None of these checks counts as live evidence.

### 2026-12-16: approved T031 closeout

The maintainer approved all four groups separately. The isolated release checkout
started at `888d676f581f9f52d0ea3d00aba91fed94f195b6`. All six commits pushed to
`main` were empty validation commits; the published workflow and source tree were
unchanged. The existing bootstrap, promotion and guarded-rerun results above still apply.

| Check | Live result |
|---|---|
| Current untagged build rerun | [49757228165, attempt 2](https://github.com/markusheiliger/speckit-factory/actions/runs/49757228165/attempts/2) rebuilt `0.1.3` from the same commit before `main` advanced. The promotion job did not run. |
| Off-main filtering | Pushed `refs/heads/validation/t031-off-main-20261216` at `7adeee0768ed18c3dbcc628d6e83458cbc9e7e4a`. No Actions run was recorded before or after verified branch cleanup. |
| Two commits and timed installation | One push from `888d676` to `7e9f940` produced `0.1.5` in [49910982967](https://github.com/markusheiliger/speckit-factory/actions/runs/49910982967). A fresh Spec Kit 1.4.8 Copilot skills consumer installed `0.1.5` from the stable `dev` ZIP URL at `21:37:45.770Z`, **24.77 seconds** after the run completed at `21:37:21Z`. |
| Rapid pushes | Three pushes at `21:37:57Z`, `21:38:06Z`, and `21:38:13Z` started [49911172323](https://github.com/markusheiliger/speckit-factory/actions/runs/49911172323), cancelled superseded pending run [49911203937](https://github.com/markusheiliger/speckit-factory/actions/runs/49911203937), and ended with [49911230392](https://github.com/markusheiliger/speckit-factory/actions/runs/49911230392) publishing `0.1.8` at `490471c`. |
| Occupied promotion target | Pushed `v0.2.0` at `03cc693806137af0f7a2de8e0bd85cf6b6c03d3d`, outside `main`. [49911436851](https://github.com/markusheiliger/speckit-factory/actions/runs/49911436851) still built `0.1.9`. [49911520859](https://github.com/markusheiliger/speckit-factory/actions/runs/49911520859) rejected the duplicate with `Release or tag v0.2.0 already exists; nothing was tagged or published.` The workflow restored the `dev` prerelease with the same ZIP ID and digest. Deleted the scratch tag and local branch. |
| Ignored release | Published the asset-free `validation-ignored-20261216` release at `cb59c3c`. [49911670664](https://github.com/markusheiliger/speckit-factory/actions/runs/49911670664) emitted the `was not packaged` notice. Both package jobs were skipped, the run produced zero artifacts, and the `dev` ZIP was unchanged. Deleted the scratch release and tag. |

Final readback: `main` and rolling `dev` both point to
`fa0d22875c66a28226b2dfc7a0911175c8b14723`. `dev` is prerelease `0.1.9`
with one ZIP; `v0.1.0` remains latest stable. All scratch refs and the temporary
release are absent. `main` was not rewound, and the local validation edits were
not committed or pushed.

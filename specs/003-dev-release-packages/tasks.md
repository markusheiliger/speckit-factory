---

description: "Task list for Dev and Release Packages (tag-based versioning)"
---

# Tasks: Dev and Release Packages

**Input**: Design documents from `specs/003-dev-release-packages/`

**Prerequisites**:

- [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md) (R1–R13) and
  [data-model.md](data-model.md);
- [contracts/release-workflow.md](contracts/release-workflow.md) and [quickstart.md](quickstart.md);
- constitution 1.1.0.

**Tests**: Included. Constitution VI and the plan's Testing section require script tests,
structural workflow tests and a test step inside the workflow. Live checks follow
[quickstart.md](quickstart.md).

**Organization**: Tasks are grouped by user story: US1, a dev package for every push to `main`;
US2, release by promoting `dev`. There is no manual trigger (FR-002).

**Delivery rule (research R9)**: nothing is pushed, and no tag is created, until Phases 3 and 4 and
their tests are complete. Commits, tags and pushes happen only with explicit maintainer approval.

**Script invocation (research R3)**: the workflow and the tests always run
`bash .github/scripts/<name>.sh`. No executable bit or git index change is needed.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: The user story the task belongs to (US1, US2)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish the baseline and the file locations.

- [X] T001 Run `python -m unittest discover -s tests` from the repository root and record the
  baseline pass/skip counts, so later regressions in `tests/test_extension.py` are attributable.
- [X] T002 Create the `.github/scripts/` directory for `version.sh` and `package.sh`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The scripts, the manifest placeholder and the workflow skeleton that both stories use.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

### Tests for the foundation

> Write these tests first and confirm they fail before implementing T006–T009.

- [X] T003 [P] Create `tests/test_release_scripts.py`. Skip the whole module, with the reason
  printed, unless `bash`, `zip` and `unzip` are on PATH. Invoke the script as
  `bash .github/scripts/version.sh`, and test:
  - `validate` accepts `0.0.1` and `12.0.7`, and rejects `0.1`, `v0.1.0`, `0.1.0-dev.1` and empty
    input;
  - `next-minor 0.0.7` prints `0.1.0`, and `next-minor 1.9.3` prints `1.10.0`;
  - `packaged <zip>` prints `extension.version` read from a fixture zip.
- [X] T004 [P] Add `package.sh` tests to `tests/test_release_scripts.py`. Run
  `bash .github/scripts/package.sh` against a temporary copy of the repository, and check:
  - `package.sh 0.0.4 out.zip` produces a zip containing exactly the `src/speckit-factory/`
    contents plus `LICENSE`;
  - `version.sh packaged out.zip` prints `0.0.4`;
  - the working-tree `extension.yml` is unchanged afterwards;
  - packaging fails when the manifest has no `  version: "0.0.0"` line;
  - packaging fails for an invalid version argument.
- [X] T005 [P] In `tests/test_extension.py`, change the manifest version assertion near line 179
  from `"0.3.0"` to the placeholder `"0.0.0"`.

### Implementation for the foundation

- [X] T006 [P] Implement `.github/scripts/version.sh` per the contract's `version.sh` section:
  - `validate` enforces data-model.md `Computed version.Validation`;
  - `next-minor` computes data-model.md `Release vT.T`;
  - `packaged` reads `extension.version` from the `extension.yml` inside the zip with `unzip -p`.

  Use `set -euo pipefail`, print errors to stderr, and exit non-zero on misuse.
- [X] T007 [P] Implement `.github/scripts/package.sh <version> <output-zip>` per the contract's
  `package.sh` section and research R3:
  1. Run `bash .github/scripts/version.sh validate`.
  2. Stage `src/speckit-factory/.` plus `LICENSE` in a temporary directory. This is data-model.md
     `Package.Content`.
  3. Require exactly one placeholder line, per data-model.md `Repository manifest.extension.version`,
     and replace it with the version.
  4. Zip the result to the output path, named per data-model.md `Package.File name`.

  Never modify the working tree.
- [X] T008 Change `version: "0.3.0"` to `version: "0.0.0"` in `src/speckit-factory/extension.yml`
  (data-model.md `Repository manifest.extension.version`; FR-005). Do this together with T005.
- [X] T009 Rewrite the skeleton of `.github/workflows/release.yml` per the contract's
  *Triggers and jobs* and *Concurrency* sections:
  - only two triggers, `push: branches: [main]` and `release: types: [released]`. There is no
    `workflow_dispatch` (FR-002), and the old `published` type is removed;
  - workflow-level `permissions: contents: read`;
  - empty job shells `dev-build`, `release` and `ignored-release`, with their `if:` conditions,
    `contents: write` on `dev-build` and `release` only, and concurrency groups
    `speckit-factory-dev` and `speckit-factory-release` with `cancel-in-progress: false`.
- [X] T010 Replace the old release workflow test in `tests/test_extension.py` (near line 34) with
  structural tests. Load `release.yml` with PyYAML, treating the parsed `True` key as `on`, and
  assert:
  - exactly the two triggers, with no `workflow_dispatch` and no `published` type;
  - the three job names and their `if:` conditions;
  - workflow-level `contents: read`, with write access only on `dev-build` and `release`;
  - both concurrency groups, each with `cancel-in-progress: false`;
  - no step runs `git commit` or `git push` (FR-003, SC-006);
  - every script call uses `bash .github/scripts/`.
- [X] T011 Run `python -m unittest discover -s tests` and confirm that T003–T005 and T010 pass,
  with only the expected skips.

**Checkpoint**: The scripts are tested, the placeholder is in place, and the workflow skeleton is
valid.

---

## Phase 3: User Story 1 - Get a dev package for every push to main (Priority: P1) 🎯 MVP

**Goal**: Every push to `main` of an untagged commit passes the test suite and publishes a package
stamped `major.minor.(build+n)` to the rolling `dev` pre-release. A commit that already carries a
`v` tag is skipped with a notice. No commits or `v` tags are created.

**Independent Test** (quickstart §2–§3): push `n` commits after `v0.0.0`.
- `dev` holds one `speckit-factory.zip` whose packaged version is `0.0.n`.
- Its notes name the pushed commit.
- It installs from the stable URL into a fresh project.
- Re-running a push run whose commit is tagged succeeds without changing `dev`.
- A push to another branch produces no run.

### Tests for User Story 1

- [X] T012 [P] [US1] Add structural tests for the `dev-build` job to `tests/test_extension.py`. The
  job must contain, in this order:
  1. checkout pinned to `11bd71901bbe5b1630ceea73d27597364c9af683` with `fetch-depth: 0`;
  2. the tagged-commit check `git tag --points-at`, then the head check
     `git ls-remote origin refs/heads/main`, with every later step conditioned on both passing;
  3. `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`, then
     `pip install -r requirements-dev.txt`, then `python -m unittest discover -s tests`, all before
     any `package.sh` step;
  4. the reachable-tag check `git describe --tags --abbrev=0 --match`;
  5. `paulhatch/semantic-version@5ae1354e589c5a67345fb2c6e65b025ff676d7c7` with the research R1
     inputs;
  6. `package.sh` and `version.sh packaged`;
  7. the `dev-commit` and `dev-version` note markers and a `speckit-factory.zip.next` upload.

### Implementation for User Story 1

- [X] T013 [US1] In the `dev-build` job of `.github/workflows/release.yml`, add the pinned
  checkout with `fetch-depth: 0`, then the tagged-commit check from research R12. If
  `git tag --points-at "$C" --list 'v[0-9]*.[0-9]*.[0-9]*'` prints a tag:
  - write a notice and a summary that `C` is already released as that tag;
  - set an output that skips every later step;
  - end successfully without touching `dev`.

  Then add the head check from research R12. If `git ls-remote origin refs/heads/main` differs
  from `C`, write a notice that a newer commit exists and skip the rest the same way.

  This covers FR-003, the second condition in data-model.md `Computed version.Precondition`, and
  data-model.md's *Skipped dev build* run kind.
- [X] T014 [US1] In the `dev-build` job of `.github/workflows/release.yml`, add the test gate from
  research R10, before any packaging, so that a failure stops the run before publishing
  (constitution VI):
  1. `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` with `python-version: "3.x"`;
  2. `pip install -r requirements-dev.txt`;
  3. `python -m unittest discover -s tests`.
- [X] T015 [US1] In the `dev-build` job of `.github/workflows/release.yml`, add the version steps
  per the contract's *Shared steps*:
  1. The reachable-tag check from research R2. On failure it names the bootstrap tag `v0.0.0`, per
     the first condition in data-model.md `Computed version.Precondition`.
  2. `paulhatch/semantic-version` with the research R1 inputs. This produces data-model.md
     `Computed version.Value`, and its disabled patterns enforce data-model.md
     `Computed version.Source`.
  3. `bash .github/scripts/version.sh validate` on its `version` output.
- [X] T016 [US1] In the `dev-build` job of `.github/workflows/release.yml`, add the packaging steps:
  1. `bash .github/scripts/package.sh "$V" speckit-factory.zip`;
  2. a check that `version.sh packaged` equals `V` before any publish. This is data-model.md
     `Package.Packaged extension.version`; `dev` is a channel, not a version tag (research R13).
- [X] T017 [US1] In the `dev-build` job of `.github/workflows/release.yml`, add the `dev` publish
  step per research R7, using `gh` and the workflow token.
  - **First build:** `gh release create dev --prerelease --latest=false --target "$C"`.
  - **Later builds:**
    1. Upload `speckit-factory.zip.next`.
    2. Delete the old asset.
    3. Rename the new asset with `PATCH releases/assets/{id}`.
    4. Force-move `refs/tags/dev` to `C`.
    5. Run `gh release edit dev --prerelease --latest=false` with the title and notes.

  This implements these data-model.md fields:
  - `dev pre-release.Tag`, `dev pre-release.Flags` and `dev pre-release.Title`;
  - `dev pre-release.Notes`, including the `<!-- dev-commit: C -->` and `<!-- dev-version: V -->`
    markers;
  - `dev pre-release.Asset`.

  It creates no `v` tag, release or commit (FR-003).
- [X] T018 [US1] In the `dev-build` job of `.github/workflows/release.yml`, add a final
  `if: always()` summary step per FR-012. It writes one of:
  - kind `dev`, `V`, `C`, and the stable URL from data-model.md `dev pre-release.Stable URL`;
  - the skip reason from T013: already tagged, or a newer commit exists;
  - the failure reason.
- [X] T019 [US1] Run `python -m unittest discover -s tests` and confirm that the T012 tests pass.

**Checkpoint**: US1 is complete locally. Do not push yet (research R9).

---

## Phase 4: User Story 2 - Release by promoting the dev pre-release (Priority: P1)

**Goal**: Promoting `dev` releases the tested commit as `vT`, where `T = major.(minor+1).0`, after
the test suite passes and the packaged manifest matches `T`. `dev` is always restored.

**Independent Test** (quickstart §4): promote `dev` holding `0.0.x` of commit `C`.
- Tag and release `v0.1.0` point to `C`, are *Latest*, and install as `0.1.0`.
- `dev` is a pre-release again, and the next push builds `0.1.1`.
- The run fails with no writes if `v0.2.0` already exists on a scratch branch and the next
  promotion targets it, or if `C` is already tagged.

### Tests for User Story 2

- [X] T020 [P] [US2] Add structural tests for the `release` and `ignored-release` jobs to
  `tests/test_extension.py`. `release` must:
  - be gated on `github.event.release.tag_name == 'dev'` and check out `github.sha`;
  - contain the same test gate before `package.sh`;
  - contain the same tagged-commit and version steps as `dev-build`;
  - reference the `dev-commit` and `dev-version` markers and `next-minor` in its check steps;
  - run `gh release create` exactly once, after every check step;
  - restore `dev` in an `if: always()` step with `gh release edit dev --prerelease --latest=false`.

  `ignored-release` must contain no `gh release create`, no `upload` and no `package.sh`.

### Implementation for User Story 2

- [X] T021 [US2] In the `release` job of `.github/workflows/release.yml`, add the steps shared with
  `dev-build` (contract *Shared steps*):
  1. check out `github.sha` (`C`) with `fetch-depth: 0`;
  2. the test gate from T014;
  3. the reachable-tag check and the pinned semantic-version step from T015;
  4. `version.sh validate` on the computed `V`.
- [X] T022 [US2] In the `release` job of `.github/workflows/release.yml`, add the promotion checks
  from research R5, R6 and R12. Each failure stops the run with an actionable message and writes
  nothing. The checks:
  - the event's assets include `speckit-factory.zip`;
  - the `dev-commit` marker in the release body equals `C`;
  - the `dev-version` marker equals `V`;
  - `T = bash .github/scripts/version.sh next-minor V`, per data-model.md `Release vT.T`;
  - `git tag --points-at "$C"` finds no `v` tag, and neither `gh release view "v$T"` nor
    `git ls-remote --tags origin "refs/tags/v$T"` finds anything. Together these enforce
    data-model.md `Version tag.Uniqueness` (FR-009);
  - `package.sh "$T"` succeeds and `version.sh packaged` equals `T`, per data-model.md
    `Package.Packaged extension.version` and constitution 1.1.0.
- [X] T023 [US2] In the `release` job of `.github/workflows/release.yml`, add the single write step,
  run only after every T022 check passes:

  ```sh
  gh release create "v$T" speckit-factory.zip --target "$C" --latest --title "v$T"
  ```

  The notes name `V` and `C`. The step implements these data-model.md fields:
  - `Release vT.Tag`, `Release vT.Flags`, `Release vT.Asset` and `Release vT.Notes`;
  - `Version tag.Name`;
  - `Version tag.Target`: `C` is a `main` commit built by `dev-build`;
  - `Version tag.Creators`: release runs are the only automated creator.
- [X] T024 [US2] In the `release` job of `.github/workflows/release.yml`, add `if: always()` steps:
  - restore `dev` with `gh release edit dev --prerelease --latest=false`, per FR-013 and
    data-model.md `dev pre-release.Flags`;
  - write the FR-012 summary: kind `release`, `T`, `V`, `C`, and the release URL or the failure
    reason.
- [X] T025 [US2] Implement the `ignored-release` job in `.github/workflows/release.yml`. It writes a
  notice and a summary that only promoting `dev` produces a release package, and makes no writes
  (FR-014).
- [X] T026 [US2] Run `python -m unittest discover -s tests` and confirm that the T020 tests pass.

**Checkpoint**: US1 and US2 are complete locally. The R9 delivery gate is open, but pushing still
needs approval (Phase 5).

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T027 [P] Rewrite the Release section of `docs/README.md` per FR-015. Cover:
  - tag-based versioning, with the build number counting commits;
  - the bootstrap tag `v0.0.0` and the `0.0.0` manifest placeholder;
  - that checkout installs reporting the former `0.3.0` need a reinstall (research R11);
  - the dev package URL and install command;
  - releasing by promoting `dev`, and what happens to `dev` afterwards;
  - starting a new major version by tagging `vX.0.0`;
  - that there is no manual trigger, so retries use *Re-run jobs*;
  - the skip notices for tagged commits and for commits superseded by a newer one;
  - that GitHub cancels superseded pending runs, and the newest run publishes (SC-001);
  - failure messages and how to recover.
- [X] T028 [P] Update the install section of `README.md`: add the dev package URL
  `https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip`
  alongside the release download (FR-015).
- [X] T029 Run the full local check from quickstart §1:
  - `python -m unittest discover -s tests`, confirming that the script tests ran rather than being
    skipped;
  - load `.github/workflows/release.yml` with PyYAML;
  - read it against `contracts/release-workflow.md` to check consistency.
- [X] T030 **Approval gate** (research R9). Ask the maintainer for explicit approval. Then:
  1. commit the feature changes;
  2. create and push the bootstrap tag with `git tag v0.0.0 origin/main` and
     `git push origin v0.0.0`, per data-model.md `Version tag.Name` and `Version tag.Creators`
     (the maintainer creates the bootstrap tag);
  3. push `main`.

  Never do this automatically.
- [ ] T031 Run the live validation in quickstart §2–§5 against `markusheiliger/speckit-factory`:
  1. The first dev build is `0.0.n`. This confirms the research R1 arithmetic and the R7 tag move;
     stop and amend the plan if either fails.
  2. The package installs in a consumer project within 5 minutes (SC-002).
  3. A re-run skips a tagged commit, a re-run of an older run skips with a newer-commit notice,
     rapid pushes end with `dev` at the newest commit, and there is no *Run workflow* button.
  4. Promotion to `v0.1.0` within 10 minutes (SC-004), then the next build is `0.1.1`.
  5. The duplicate `v0.2.0` on a scratch branch causes a failure (SC-005).
  6. Other releases are ignored.

  Record the results in the `## Results` section of
  `specs/003-dev-release-packages/quickstart.md`.

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (Phase 1)**: none.
- **Foundational (Phase 2)**: depends on Setup; blocks both stories.
- **US1 (Phase 3)**: depends on Phase 2.
- **US2 (Phase 4)**: depends on Phase 2. It reuses the shared steps from T013–T015 and the `dev`
  notes markers that US1 writes, so implement it after US1.
- **Polish (Phase 5)**:
  - T027–T029 run after both stories;
  - T030 runs only after T029, and only with approval;
  - T031 runs after T030.

### Story completion order

```mermaid
flowchart LR
  S[Phase 1 Setup] --> F[Phase 2 Foundational]
  F --> U1[US1 dev-build]
  U1 --> U2[US2 release]
  U2 --> P[Polish T027-T029]
  P --> G{T030 approval}
  G --> L[T031 live validation]
```

### Within each story

1. Write the tests first and confirm that they fail.
2. Implement in task order. All of the work is in the same workflow file, so it is sequential.
3. Run the test task.

## Parallel Opportunities

- **Phase 2**:
  - T003, T004 and T005 (test files and sections) can run together;
  - T006 and T007 (separate scripts) can run together after the tests.
- **US1**: T012 can be written while T013 is being implemented. T013–T018 are sequential, because
  they all edit the same file.
- **US2**: T020 can run in parallel with the end of US1. T021–T025 are sequential.
- **Polish**: T027 and T028 (separate docs) can run together.

### Parallel example: Phase 2

```text
Task: "T003 version.sh tests in tests/test_release_scripts.py"
Task: "T005 placeholder assertion in tests/test_extension.py"
Then:
Task: "T006 implement .github/scripts/version.sh"
Task: "T007 implement .github/scripts/package.sh"
```

### Parallel example: User Story 1

```text
Task: "T012 dev-build structural tests in tests/test_extension.py"
(while T013 drafts the checkout and tagged-commit skip in .github/workflows/release.yml)
```

### Parallel example: User Story 2

```text
Task: "T020 release/ignored-release structural tests in tests/test_extension.py"
(while T018 finishes the dev-build summary step)
```

## Implementation Strategy

### MVP (US1 locally, then US1 and US2 delivered together)

1. Phases 1 and 2.
2. Phase 3 (US1), validated locally.
3. **Stop.** Do not push. Research R9 requires US2 to be complete first, so the first `dev` can
   never be promoted under the old `published` workflow.
4. Phase 4 (US2), validated locally.
5. T029, then T030 with approval, then T031.

### Incremental delivery

- **First push (T030)**: dev builds plus promotion, the minimum safe release pipeline, together with
  the documentation.

## Notes

- Never commit, tag or push without explicit maintainer approval.
- Pinned SHAs:
  - checkout `11bd71901bbe5b1630ceea73d27597364c9af683` (v4.2.2);
  - setup-python `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (v7.1.0);
  - semantic-version `5ae1354e589c5a67345fb2c6e65b025ff676d7c7` (v6.0.7).
- If T031 shows that the workflow token cannot move `dev` across commits that change workflow
  files (research R7), or that the action counts unreachable tags (quickstart §4), stop and amend
  the plan.

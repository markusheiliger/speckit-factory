# Research: Dev and Release Packages (tag-based model)

This replaces the earlier `VERSION`-file design. Facts marked **verified** were checked against the
GitHub Actions documentation, the GitHub API, the action's README or the local Spec Kit CLI 1.4.8 on
2026-12-15.

## R1. Version calculation with `PaulHatch/semantic-version`

- **Decision**: Run `paulhatch/semantic-version@5ae1354e589c5a67345fb2c6e65b025ff676d7c7` (v6.0.7,
  pinned by SHA) with these inputs:

  | Input | Value |
  |-------|-------|
  | `tag_prefix` | `"v"` |
  | `version_format` | `"${major}.${minor}.${patch}"` |
  | `bump_each_commit` | `true` |
  | `major_pattern` | `"/(?!)/"` |
  | `minor_pattern` | `"/(?!)/"` |
  | `search_commit_body` | `false` |

  Use its `version` output. Check out with `fetch-depth: 0` so tags and history are present.
- **Rationale**: This is the user's decision in clarification. **Verified** (README):
  - The action derives the version from the most recent `tag_prefix` tag and the commit history.
  - `bump_each_commit: true` treats every commit as a new version.
  - Patterns accept regular expressions wrapped in `/`. `(?!)` never matches, so commit messages
    can never raise major or minor (FR-004).
  - `enable_prerelease_mode` only changes how major and minor matches are treated, so it is inert
    once both patterns are disabled.
  - Outputs include `version`, `is_tagged`, `previous_version` and `current_commit`.
- **To confirm in the first live run (quickstart §2)**: a commit `n` commits after `v0.0.0` yields
  `0.0.n`, and a commit carrying a `v` tag yields that tag's version. The structural tests can't run
  the action locally.
- **Alternatives considered**: The local `VERSION` script (superseded). The other tag-based actions
  (`anothrNick/github-tag-action`, `mathieudutour/github-tag-action`) create a tag for each run,
  which the `dev` model doesn't want.

## R2. Detecting a missing bootstrap tag

- **Decision**: Before running the action, run
  `git describe --tags --abbrev=0 --match 'v[0-9]*.[0-9]*.[0-9]*'`. If it fails, stop with
  "No v tag is reachable; create the bootstrap tag v0.0.0 on main" (FR-010).
- **Rationale**: Without a tag the action would silently start from `0.0.x`. The explicit check
  turns that into an actionable failure.

## R3. Placeholder manifest and stamping

- **Decision**: The repository manifest `src/speckit-factory/extension.yml` gets
  `version: "0.0.0"`, and `tests/test_extension.py` asserts the placeholder.
  `.github/scripts/package.sh <version> <output-zip>`:
  1. stages `src/speckit-factory/.` plus `LICENSE`;
  2. requires exactly one `  version: "0.0.0"` line in the staged manifest and fails otherwise;
  3. replaces it with `<version>` and zips.

  The workflow and the tests always run the scripts as `bash .github/scripts/<name>.sh`, so no
  executable bit or git index change is needed (analyze finding I1).

  `.github/scripts/version.sh` provides:
  - `validate <v>`: requires `^[0-9]+\.[0-9]+\.[0-9]+$`;
  - `next-minor <v>`: prints `major.(minor+1).0`;
  - `packaged <zip>`: prints the `extension.version` read from inside a built zip.
- **Rationale**: This implements the clarified placeholder rule (FR-005, FR-010) and keeps a
  single authoritative implementation (constitution VIII). `version.sh packaged` is how both jobs
  verify the package they are about to publish, which is constitution 1.1.0, principle VII and
  Architecture item 4. **Verified**: Spec Kit validates `extension.version` with PEP 440, which
  accepts both `0.0.0` and computed `X.Y.Z` values, so `specify extension add --dev` still works
  from a checkout.
- **Alternatives considered**: `sed` inline in each job (duplicated); writing the version into the
  repository manifest (requires commits, which the spec excludes).

## R4. Triggers and branch scope

- **Decision**: Only two triggers, `push: branches: [main]` and `release: types: [released]`.
  There is no `workflow_dispatch` (FR-002):
  - `dev-build` runs for `push` events;
  - `release` runs for tag `dev`;
  - `ignored-release` runs for any other release.

  A failed dev build is retried with GitHub's *Re-run jobs*, which reruns the same event at the
  same commit, or by pushing a new commit.
- **Rationale**: This is the user's decision. With tag-derived versions, a manual rebuild of the
  same commit adds nothing a re-run can't do. **Verified**:
  - `released` fires when "a pre-release was changed to a release".
  - Branch filters exclude tag pushes, including the bootstrap and release tags.
  - Events caused by the workflow token do not create runs, so the workflow's own tag and release
    operations never trigger it.

## R5. Commit captured at promotion and the tested-build check

- **Decision**: The release job checks out `${{ github.sha }}` (commit `C`) with `fetch-depth: 0`.
  It requires:
  - `speckit-factory.zip` in `github.event.release.assets`;
  - the marker `<!-- dev-commit: <sha> -->` in `github.event.release.body` to equal `github.sha`.

  It then reruns the version action at `C` to obtain the dev version `V`. If the notes'
  `<!-- dev-version: V -->` marker differs, the run fails.
- **Rationale**: **Verified**: `GITHUB_SHA` for `release` events is the commit of the tagged release
  when the event is raised. The commit check closes the asset-swap window (analyze finding I3).
  Recomputing `V` at `C` makes the release version independent of the notes text, and the
  comparison catches tampering or a tag added after the build.

## R6. Release creation

- **Decision**:
  1. Compute `T = version.sh next-minor V`.
  2. Fail if `gh release view "v$T"` or `git ls-remote --tags origin "refs/tags/v$T"` finds an
     existing release or tag, or if the tagged-commit check (R12) finds a `v` tag on `C`, meaning
     `C` is already released (FR-009).
  3. Run `package.sh "$T"`, then require `version.sh packaged` to equal `T`. This is the
     constitution 1.1.0 check.
  4. Run `gh release create "v$T" <zip> --target "$GITHUB_SHA" --latest --title "v$T"`, with
     notes naming `V` and `C`. The release API creates tag `v$T` on `C`.
- **Rationale**: The tag lands on the tested commit, which is on `main`, so later commits count
  from it automatically (FR-008) and nothing is committed (FR-003, SC-006). Every check precedes
  the only write.
- **Alternatives considered**:
  - A separate release commit (no longer needed, because the packaged manifest carries the
    version).
  - `git push` of the tag before the release (two writes instead of one).

## R7. Updating the rolling `dev` pre-release

- **Decision**:
  - **First build:** `gh release create dev <zip> --prerelease --latest=false --target <C>`.
  - **Later builds, in order:**
    1. Upload the zip under the temporary file name `speckit-factory.zip.next`.
    2. Delete the old `speckit-factory.zip` and rename the `.next` asset through
       `PATCH /repos/{owner}/{repo}/releases/assets/{id}`.
    3. Force-move tag `dev` to `C` through `PATCH /repos/{owner}/{repo}/git/refs/tags/dev` with
       `force=true`.
    4. Run `gh release edit dev --prerelease --latest=false --title "Development build <V>"`, with
       notes containing `V`, `C`, the run URL, `<!-- dev-commit: C -->` and
       `<!-- dev-version: V -->`.
- **Rationale**: A failed upload leaves the old package intact, and R5 makes a promotion during the
  swap fail safely.
- **Risk (analyze finding A1)**: It is unverified whether the workflow token may move `dev` across
  commits that change `.github/workflows/*`. The first dev build after the merge exercises it
  (quickstart §2). Fallback: a GitHub App token with `contents` and `workflows` write access,
  recorded as a plan amendment.

## R8. Concurrency

- **Decision**:
  - `dev-build` uses group `speckit-factory-dev` with `cancel-in-progress: false`.
  - `release` uses group `speckit-factory-release` with `cancel-in-progress: false`.
- **Rationale**: Serialized dev builds always build the newest `main`. Superseded pending runs show
  as cancelled, which SC-001 counts as explained. A separate release group means a queued
  promotion is never cancelled by a push, and with no commits to `main` there are no write races
  between the groups.

## R9. Bootstrap and delivery order (analyze finding O1)

- **Decision**: Implementation happens on `main` locally, and nothing is pushed until the US1 and
  US2 jobs and their tests are complete. Then, with the maintainer's approval:
  1. Create and push the plain tag `v0.0.0` on the current `origin/main` head. This doesn't trigger
     a run.
  2. Push `main`. The first dev build is `0.0.n`, where `n` is the number of feature commits.
- **Rationale**: Pushing a half-finished workflow would leave no release path. The tag must exist
  before the first build (FR-010).

## R10. Validation

- **Decision**:
  - Both `dev-build` and `release` run the full test suite before packaging, and a failure stops
    the run before anything is published (constitution VI; analyze finding Q1). The steps:
    1. `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (v7.1.0, **verified**
       latest) with `python-version: "3.x"`;
    2. `pip install -r requirements-dev.txt` (PyYAML);
    3. `python -m unittest discover -s tests`.

    `setup-python` is needed because the runner's system Python refuses `pip install`
    (externally managed).
  - Structural YAML tests of `release.yml` in `tests/test_extension.py`, including the pinned
    action SHAs and inputs, the absence of `workflow_dispatch`, and the test step preceding
    `package.sh`.
  - The placeholder test in `tests/test_extension.py`.
  - A new `tests/test_release_scripts.py` that runs `version.sh` and `package.sh`, skipped without
    `bash` or `zip`.
  - Live checks in `quickstart.md`, including the R1 confirmations.
- **Rationale**: Script behavior is deterministic and testable locally; the action and GitHub
  events are only testable live.

## R11. Versioning impact

- **Decision**: The version history restarts at the bootstrap tag `v0.0.0` (user decision). The
  first dev builds are `0.0.n`, the first release is `0.1.0`, and the repository manifest becomes
  `0.0.0` by design.
- **Rationale and impact**:
  - The repository has no tags or releases, so no published package is superseded.
  - Checkout installs that report the former manifest version `0.3.0` see lower versions until
    `0.3.0` is passed again. A reinstall is needed; the docs (FR-015) mention it.
  - The bootstrap tag equals the placeholder value. This is harmless: the bootstrap commit
    carries a `v` tag, so it is never packaged (R12), and every packaged version is at least
    `0.0.1`.
- **Rationale**: Consumers only see packaged manifests, which always carry real versions
  (constitution 1.1.0).

## R12. Dev builds of already-tagged or superseded commits

- **Decision**: `dev-build` runs `git tag --points-at "$C" --list 'v[0-9]*.[0-9]*.[0-9]*'` right
  after checkout. If it prints a tag, the job:
  1. writes a notice and summary that `C` is already released as that tag;
  2. skips the test, version, package and publish steps;
  3. succeeds, leaving `dev` untouched (FR-003).

  Next, it compares `C` with the current head of `main`, read with
  `git ls-remote origin refs/heads/main`. If they differ, it writes a notice that a newer commit
  exists and skips the same steps in the same way, so `dev` never moves to an older build (FR-003).
  The newest run is the head, so re-running it remains a valid retry.

  The `release` job uses the tagged-commit command as one of its checks (R6). It does not use the
  head check, because a promoted commit may be older than the head.
- **Rationale**:
  - A plain git query is deterministic and locally testable, and it doesn't depend on how the
    action reports tagged commits.
  - On a tagged commit the action would report the tag's own version, so without the skip `dev`
    could claim a release version.
  - Cases that reach it: re-running a push run after its commit was released, or pushing a commit
    the maintainer already tagged, such as `v1.0.0`.
- **Alternatives considered**:
  - The action's `is_tagged` output (couples the decision to action internals).
  - Publishing with the tag's version (rejected in clarification).
  - Failing the run (it would look like an error when nothing is wrong).

## R13. Scope of the tag–manifest rule (analyze finding D1)

- **Decision**: The rolling `dev` pre-release is not a version tag. Its tag `dev` is outside
  constitution VII's "release tag matches packaged version" rule and Architecture item 4. Before
  every publish, its package is verified against the computed version `V` instead
  (`version.sh packaged == V`). Only `v` tags fall under the rule, and the release job verifies
  them against `T`.
- **Rationale**: The rule's purpose is that a published version tag names the version consumers
  install. `dev` names a channel, and its notes and title carry `V`. No constitution change is
  needed.

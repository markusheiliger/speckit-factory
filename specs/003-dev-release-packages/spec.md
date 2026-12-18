# Feature Specification: Dev and Release Packages

**Feature Branch**: `main`

**Created**: 2026-12-15

**Status**: Completed

**Input**: User description: "ensure the existing release workflow supports building a dev package each time we push to the repo. if the the same workflow is started manually the user can provide a release flag, that marks the package as release."

## Clarifications

### Session 2026-12-15

- Q: Where should dev packages be published? → A: As a single rolling `dev` pre-release on the repository's releases page that each successful dev build replaces.
- Q: How is a release triggered? → A: By promoting the rolling `dev` pre-release to a full release on the releases page; the workflow then releases the commit behind `dev` as `vX.Y.Z` and restores `dev` as a pre-release. This replaces the manual release flag from the original request, and publishing any other release by hand no longer triggers packaging.
- Q: When `dev` is promoted, which version does the release get? → A: The next minor version, `X.(Y+1).0`; the next dev build is `X.(Y+1).1`.
- Q: Which file holds the `major.minor.build` version? → A: *(Superseded by the tag-based answer below.)* A dedicated `VERSION` file mirrored into the manifest, preferring a widely used GitHub Marketplace action for incrementing.
- Q: Which branches produce dev builds? → A: Only the default branch (`main`); other branches produce no dev builds.
- Q: How is the version managed instead of a `VERSION` file? → A: By `v` tags (user decision). The widely used Marketplace action `PaulHatch/semantic-version` computes each dev version from the newest `v` tag reachable from the built commit plus the number of commits since it (`major.minor.build`, every commit counts, commit messages never change major or minor). No `VERSION` file exists and the workflow never commits to `main`. A promotion tags the tested commit itself as `major.(minor+1).0` and releases it. The repository is bootstrapped with tag `v0.0.0` on `main`, and each package's manifest carries its computed version.
- Q: What does the `version` field in the repository's extension manifest contain? → A: A permanent placeholder, `0.0.0`; every package build replaces it with the computed version.
- Q: Should dev builds stay limited to `main` now that the workflow no longer commits? → A: Yes, `main` only.
- Q: What should a dev build do when the built commit already carries a `v` tag (for example, a re-run of a push run whose commit was released in the meantime)? → A: Skip publishing. The run succeeds with a notice that the commit is already released as that tag, and `dev` keeps its current package. (The question was skipped, so the recommended option was applied.)
- Q: Should the workflow still support manual starts now that versions come from tags? → A: No (user decision). The workflow has no manual trigger; a failed dev build is retried with GitHub's re-run of that run or by pushing a new commit. This removes the former user story "Build a dev package on demand".
- Q: Which tag bootstraps the version history? → A: `v0.0.0` (user decision), so the first dev builds are `0.0.n` and the first release is `0.1.0`.
- Q: What should a dev build do when its commit is no longer the latest commit on `main` (for example, a re-run of an older push run)? → A: Skip publishing. The run succeeds with a notice that a newer commit exists, and `dev` keeps its current package, so `dev` never moves to an older build.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get a dev package for every push to main (Priority: P1)

As a maintainer, I want every push to `main` to produce an installable dev package whose version counts the commits since the last release so that I can try unreleased changes in a separate Spec Kit consumer project without cutting a release.

**Why this priority**: Constitution principle VI requires validating installation and runtime changes in a representative consumer project; a dev package for every push to `main` makes that possible before release.

**Independent Test**: With `main` three commits ahead of tag `v0.0.0`, push to `main`, wait for the workflow run to finish, and install the dev package from the `dev` pre-release into a fresh Spec Kit project; it reports version `0.0.3`, and no commit was added to `main`.

**Acceptance Scenarios**:

1. **Given** the newest `v` tag reachable from `main` is `v0.0.0` and `main` is three commits ahead of it, **When** a maintainer pushes, **Then** the workflow publishes a dev package of the pushed commit whose manifest reports version `0.0.3`, and adds no commit to `main`.
2. **Given** a completed dev build, **When** a maintainer obtains the dev package from the rolling `dev` pre-release, **Then** it can be installed directly from its stable download address into a Spec Kit project and contains the same runtime resources and license as a release package.
3. **Given** a dev build of `0.0.3`, **When** a maintainer pushes two more commits at once, **Then** the next dev build is `0.0.5`; the build number counts commits, not builds.
4. **Given** a push to a branch other than `main`, **When** the push is processed, **Then** no dev package is built.

---

### User Story 2 - Release by promoting the dev pre-release (Priority: P1)

As a maintainer, I want to promote the `dev` pre-release I tested to a full release on the releases page so that the tested commit is tagged and published as the next minor release.

**Why this priority**: Releasing is the workflow's existing purpose; promotion keeps it on the releases page while releasing exactly the commit that was tested.

**Independent Test**: With `dev` holding dev build `0.0.7` of commit `C`, promote `dev` and confirm that tag `v0.1.0` points to `C`, that release `v0.1.0` offers a package reporting `0.1.0`, that `dev` is a pre-release again, and that the next commit pushed to `main` produces dev build `0.1.1`.

**Acceptance Scenarios**:

1. **Given** the `dev` pre-release holds dev build `0.0.7` of commit `C` and no `v0.1.0` release or tag exists, **When** a maintainer promotes `dev` to a full release, **Then** tag `v0.1.0` is created on `C`, and release `v0.1.0` is published, marked as the latest release, with a package of `C` whose manifest reports `0.1.0`.
2. **Given** the same promotion succeeded, **When** the next commit is pushed to `main`, **Then** its dev build is `0.1.1`, without any version change committed to `main`.
3. **Given** the same promotion, **When** the release run finishes, successfully or not, **Then** `dev` is a pre-release again, still holds its dev package, and is not marked as the latest release.
4. **Given** a release or tag `v0.1.0` already exists, **When** a maintainer promotes a `dev` build `0.0.x`, **Then** the run fails with a message that the version is already released, nothing is tagged or published, and `dev` is restored as a pre-release.
5. **Given** a maintainer publishes any release other than `dev` by hand on the releases page, **When** the release is published, **Then** the workflow does not package it, and its run, if any, states that releases are created by promoting `dev`.

---

### Edge Cases

- No `v` tag is reachable from the built commit (for example, before the bootstrap tag exists): dev builds and release runs fail with an actionable message to create the bootstrap tag, and publish nothing.
- The repository manifest's `version` line is missing or no longer `0.0.0`: the build fails before publishing, so a package can never carry a stale or unreplaced version.
- Commit messages such as `feat:` or `BREAKING CHANGE` do not change the major or minor version; only `v` tags do.
- A maintainer starts a new major version by pushing a tag such as `v1.0.0` on `main` by hand: following dev builds are `1.0.n`, and the next promotion releases `1.1.0`.
- Commits pushed to `main` after the tested commit but before its promotion were built as `0.0.x`; once the release tags the tested commit `v0.1.0`, any later build of them is numbered `0.1.x`.
- A push lands between testing `dev` and promoting it: the release uses the commit behind `dev` at the moment of promotion, and the run summary names that commit and both versions so the maintainer can confirm it is the tested build.
- A push lands while a release run is in progress: the release still uses the commit captured at promotion, and the later dev build does not alter the release.
- `dev` does not exist yet or holds no package when it is promoted: the run fails with an actionable message and publishes nothing.
- A dev build runs on a commit that already carries a `v` tag (for example, a re-run of a push run after its commit was released, or a push of a commit that the maintainer has already tagged by hand, such as `v1.0.0`): it publishes nothing, succeeds with a notice naming the tag, and `dev` keeps its current package.
- `dev` holds a build of a commit that has since received a `v` tag: promoting it fails with a message that the commit is already released, and nothing is tagged or published.
- `dev` is promoted while a dev build is between replacing its package and moving its tag: the commit recorded on `dev` differs from the promoted commit, so the run fails without publishing, and the maintainer promotes again once the dev build has finished.
- Pushes that only create or delete tags, and branch deletions, do not produce dev packages; the workflow's own tag pushes do not start runs.
- A dev build fails: no partial package is published, and earlier dev or release packages are unaffected.
- A push touches only documentation or specifications: a dev package is still produced.
- Several pushes to `main` arrive close together: `dev` ends up holding the package of the most recent commit, is never left with a partial or mismatched package (a new package replaces the old one only after it has fully uploaded), and no dev build touches a release package. Re-running an older push run later publishes nothing and leaves `dev` on the newest commit.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The existing release workflow MUST produce a dev build whenever commits are pushed to the default branch (`main`); pushes to other branches MUST NOT produce dev builds.
- **FR-002**: The workflow MUST NOT offer a manual start; dev builds are started only by pushes to `main`, and a failed dev build is retried by re-running its run or pushing a new commit.
- **FR-003**: Dev builds MUST NOT create a release, a `v` tag or any commit. A dev build of a commit that already carries a `v` tag MUST NOT publish to `dev`; it MUST succeed with a summary stating that the commit is already released as that tag, so dev package versions never equal a release version. A dev build of a commit that is no longer the head of `main` MUST NOT publish to `dev`; it MUST succeed with a summary stating that a newer commit exists, so `dev` never moves to an older build.
- **FR-004**: Versions MUST be managed by `v` tags in the format `vmajor.minor.build`. A dev build's version MUST be `major.minor.(build+n)`, where `vmajor.minor.build` is the newest `v` tag reachable from the built commit and `n` is the number of commits since that tag; commit messages MUST NOT influence the version.
- **FR-005**: The version MUST be written only into the packaged copy of the extension manifest; the repository manifest's `version` MUST stay the placeholder `0.0.0`. Because each commit on `main` has its own version, a dev package's version identifies the commit it was built from.
- **FR-006**: Each successful dev build MUST replace the package of a single rolling `dev` pre-release on the repository's releases page, keeping one stable download address; outside a promotion, `dev` MUST NOT be presented as the repository's latest release.
- **FR-007**: Promoting the `dev` pre-release to a full release MUST start a release run that takes the commit behind `dev` at the moment of promotion, tags that commit `v` followed by the next minor version (`major.(minor+1).0` of its dev version), and publishes that tag as a release with a package of the commit whose manifest reports the release version, under the existing package name `speckit-factory.zip`, marked as the latest release.
- **FR-008**: After a successful release, the next dev build of any later commit on `main` MUST be numbered from the new tag (`major.(minor+1).1` onward) without any change committed to `main`.
- **FR-009**: A release run MUST fail without creating or changing any release or tag if a release or tag for the target version already exists, or if the promoted commit already carries a `v` tag.
- **FR-010**: Dev builds and release runs MUST fail before publishing if no `v` tag is reachable from the built commit, if the computed version is not a valid `major.minor.build` version, or if the repository manifest does not contain the `0.0.0` placeholder.
- **FR-011**: Dev and release packages MUST contain the same content: the extension source and the root license, and no development-only files; they differ only in the version their manifest reports.
- **FR-012**: Each run's summary MUST state whether it built a dev or release package, its version (and for releases, the promoted dev version), its source commit, and where to obtain it.
- **FR-013**: Every release run MUST restore `dev` as a pre-release that is not the latest release, keeping its dev package, regardless of whether the release succeeded.
- **FR-014**: Publishing any release other than `dev` on the releases page MUST NOT produce a package; promotion of `dev` MUST be the only release path.
- **FR-015**: The development and release documentation MUST describe tag-based versioning, the `0.0.0` manifest placeholder, how to obtain and install dev packages, how to release by promoting `dev`, and how to start a new major version.

### Key Entities

- **Version tag**: A `vmajor.minor.build` tag on a commit of `main`; created by the bootstrap (`v0.0.0`), by each release, or by a maintainer starting a new major. The newest reachable one is the base of every computed version.
- **Computed version**: `major.minor.(build+n)` of the newest reachable version tag plus the number of commits since it; exists only in packages and run output.
- **Dev package**: An installable package of a `main` commit whose manifest reports the commit's computed version; published only through the `dev` pre-release.
- **`dev` pre-release**: The single rolling pre-release on the releases page that always offers the most recent successful dev package; promoting it requests a release.
- **Release package**: An installable package of the promoted commit whose manifest reports `major.(minor+1).0`; published under the version tag on that commit.
- **Promotion**: A maintainer changing `dev` from a pre-release to a full release on the releases page; the signal that starts a release run.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of pushes to `main` produce a dev package published to the rolling `dev` pre-release, or a run explaining why none was produced.
- **SC-002**: A maintainer can install the latest dev package into a fresh Spec Kit project, using its stable download address, in under 5 minutes after its run finishes.
- **SC-003**: A maintainer can publish a release with a single promotion on the releases page, without creating a tag, commit, release or package by hand.
- **SC-004**: Within 10 minutes of a promotion, `dev` is a pre-release again in 100% of cases, and the new release, if successful, is the latest release.
- **SC-005**: 100% of release attempts for an already released version fail without changing the existing release or tag.
- **SC-006**: 0 different commits on `main` share a dev version, and the workflow adds 0 commits to `main`.

## Assumptions

- "Each time we push to the repo" is narrowed to pushes to `main` by clarification; tag-only pushes and pull requests are out of scope.
- Before the first dev build, a maintainer creates the plain tag `v0.0.0` (no release) on `main` and sets the repository manifest's `version` to `0.0.0`.
- The build number counts commits, not builds: pushing several commits at once skips numbers, and rebuilding the same commit yields the same version, unless that commit has since been tagged or is no longer the head of `main`, in which case the build is skipped.
- To start a new major version, a maintainer pushes a tag such as `v1.0.0` on `main` by hand; following the rules above, the first release of that major is `1.1.0`.
- Release tags point at the tested commit, whose repository manifest says `0.0.0`; only the release package's manifest reports the tag's version. This follows constitution 1.1.0 (principle VII), which ties release tags to the packaged manifest and requires verifying that match before publishing.
- The workflow may push tags with its built-in credentials.
- Planning constraint (user decision): version calculation uses the widely used Marketplace action `PaulHatch/semantic-version` with `bump_each_commit: true`, version format `${major}.${minor}.${patch}`, and its major/minor commit-message patterns disabled.
- The existing package name, package content and tag format (`v` plus the version) remain unchanged for releases, so existing install instructions keep working.
- Only maintainers who can edit releases can promote `dev`; no additional approval step is added.
- Because `dev` is shared, it always holds the package from the most recently completed successful dev build; older dev packages are not retained, and maintainers check the commit and version named on `dev` before promoting.
- During a promotion, `dev` is briefly shown as a full release until the release run restores it.
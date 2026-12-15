# Implementation Plan: Dev and Release Packages

**Branch**: `003-dev-release-packages` (work happens on `main`) | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-dev-release-packages/spec.md`, redesigned for the
tag-based model and constitution 1.1.0; updated for the removed manual trigger, the tagged-commit skip and analyze remediations D1, C1, Q1, I1 and I2.

## Summary

Versions come from `v` tags. On every push to `main` (there is no manual trigger),
`PaulHatch/semantic-version` computes `major.minor.build` from the newest reachable `v` tag plus the
commit count. A commit that already carries a `v` tag is skipped with a notice. Otherwise the workflow runs the test suite, stamps that version into the packaged manifest (the repository manifest
stays `0.0.0`) and swaps the package into the rolling `dev` pre-release.

Promoting `dev` triggers a release run, which:

1. verifies the promoted commit and dev version against the `dev` notes;
2. packages the same commit as `major.(minor+1).0` and verifies the packaged version;
3. creates release and tag `vT` on that commit, the only write;
4. always restores `dev`.

The workflow never commits to `main`. A notice-only job covers hand-published releases. A bootstrap tag `v0.0.0` starts the count.

## Technical Context

**Language/Version**: GitHub Actions YAML; Bash on `ubuntu-latest`; Python 3 `unittest`.

**Primary Dependencies**:

- `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` (v4.2.2, verified);
- `paulhatch/semantic-version@5ae1354e589c5a67345fb2c6e65b025ff676d7c7` (v6.0.7, verified latest);
- `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (v7.1.0, verified latest) for the test gate;
- the preinstalled `gh`, `git`, `zip` and `unzip`;
- the GitHub REST API (releases, assets, refs) using the workflow token.

**Storage**: `v` tags and the `dev` tag; GitHub releases with `speckit-factory.zip` assets. There is
no version file.

**Testing**:

- Structural checks of `release.yml` and the manifest placeholder in `tests/test_extension.py`.
- A new `tests/test_release_scripts.py` for `version.sh` and `package.sh`, invoked as
  `bash <script>` and skipped without `bash` or `zip`.
- The same suite runs inside both jobs before packaging (research R10).
- Live checks per [quickstart.md](quickstart.md).

**Target Platform**: GitHub-hosted `ubuntu-latest` runners for `markusheiliger/speckit-factory`.

**Project Type**: Release automation for an independently distributable Spec Kit extension.

**Performance Goals**: Dev package installable within 5 minutes of its run (SC-002); `dev`
restored within 10 minutes of a promotion (SC-004).

**Constraints**:

- There are no workflow commits and no manual trigger (FR-002).
- Both jobs run the test suite before packaging (constitution VI).
- Packaged manifest versions are verified against the expected version before every publish
  (constitution 1.1.0, VII and Architecture item 4).
- All checks precede the single release write.
- Only the workflow token is used, and third-party actions are pinned by SHA.
- Nothing is pushed before US2 is complete (research R9).

**Scale/Scope**:

- One workflow rewrite, two scripts, and one manifest line changed to `0.0.0`.
- Two test files, one of them new.
- Docs in `docs/README.md` and `README.md`.
- A one-time bootstrap tag.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.* Checked against
constitution **1.1.0**.

| Principle | Assessment | Status |
|-----------|------------|--------|
| I. Spec-Driven Development | Follows the clarified spec; the spec's constitution assumption has been updated to 1.1.0. | Pass |
| II. Extension Over Modification | No Spec Kit core changes. The manifest `version` uses its supported field with a valid placeholder. | Pass |
| III. Reuse Before Reinvention | Uses a widely used Marketplace action for versioning, native release events and the `gh` CLI. | Pass |
| IV. Deterministic and Recoverable Execution | Version derivation is deterministic per commit. Every check precedes writes, there is a single release write, `dev` is always restored, and failures are actionable. | Pass |
| V. Portability and Isolation | Packages contain only `src/speckit-factory/` plus `LICENSE`. Automation stays in `.github/`. | Pass |
| VI. Quality by Design | Script tests cover stamping and package contents, and structural tests cover the workflow and placeholder. Both jobs run the full suite before packaging (R10), and live and consumer validation are in the quickstart. | Pass |
| VII. Compatibility and Versioning | SemVer-ordered versions. The release tag matches the packaged manifest, which is verified before publishing. The placeholder `0.0.0` is explicitly allowed by 1.1.0. The rolling `dev` pre-release is a channel, not a version tag. Its tag is outside the tag-matches-version rule, and its package is verified against the computed `V` before every publish (R13). The release package name and URL scheme are unchanged. | Pass |
| VIII. Simplicity and Maintainability | No commits, retries or extra branches. Two single-purpose scripts. The third-party dependency is justified by the user's decision and pinned. | Pass |

**Post-design re-check (after Phase 1)**: All pass; no Complexity Tracking entries.

## Project Structure

### Documentation (this feature)

```text
specs/003-dev-release-packages/
├── plan.md                       # This file
├── research.md                   # Phase 0: decisions R1–R13
├── data-model.md                 # Phase 1: tags, computed version, manifest, package, dev, release
├── quickstart.md                 # Phase 1: local and live validation
├── contracts/
│   └── release-workflow.md       # Phase 1: workflow and script interfaces
├── checklists/requirements.md    # Spec quality checklist
└── tasks.md                      # Phase 2: task list (/speckit-tasks)
```

### Source Code (repository root)

```text
.github/
├── workflows/
│   └── release.yml               # Rewritten: dev-build, release, ignored-release
└── scripts/
    ├── version.sh                # New: validate / next-minor / packaged
    └── package.sh                # New: stage, stamp placeholder, zip

src/speckit-factory/extension.yml # version: "0.0.0" placeholder

tests/
├── test_extension.py             # Updated: placeholder assertion; structural release.yml checks
└── test_release_scripts.py       # New: script behavior tests

docs/README.md                    # Release section rewritten
README.md                         # Install section: dev package URL
```

**Structure Decision**: Automation stays in `.github/`. The only extension-source change is the
manifest placeholder, which constitution 1.1.0 explicitly allows. Git tags, not files, carry
versions.

## Complexity Tracking

No constitution violations to justify.

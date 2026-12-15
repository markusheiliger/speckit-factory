# Data Model: Dev and Release Packages (tag-based model)

No database is involved. The data is git tags, the repository manifest, and GitHub releases and
assets.

## Version tag

| Field | Rule |
|-------|------|
| Name | `v` + `major.minor.build`, matching `^v[0-9]+\.[0-9]+\.[0-9]+$` |
| Target | A commit on `main` |
| Creators | Maintainer (bootstrap `v0.0.0`, or a new major such as `v1.0.0`); release runs (`vT` on the promoted commit) |
| Uniqueness | A `vT` tag or release must not exist before a release run creates it, and a commit carries at most one Version tag (FR-009) |

## Computed version

| Field | Rule |
|-------|------|
| Value | `major.minor.(build+n)`: the newest reachable Version tag plus the commit count since it (FR-004) |
| Source | `PaulHatch/semantic-version` at the built commit (research R1); commit messages never influence it |
| Precondition | At least one Version tag is reachable, otherwise the run fails (research R2). The built commit carries no Version tag, otherwise the dev build is skipped (research R12) |
| Validation | `^[0-9]+\.[0-9]+\.[0-9]+$` (`version.sh validate`) |

## Repository manifest

| Field | Rule |
|-------|------|
| `extension.version` | Always the placeholder `0.0.0` (FR-005); packaging fails if the `  version: "0.0.0"` line is missing (FR-010) |

## Package

| Field | Rule |
|-------|------|
| File name | Always `speckit-factory.zip` |
| Content | `src/speckit-factory/` plus root `LICENSE` from the packaged commit; nothing else (FR-011) |
| Packaged `extension.version` | Dev: the Computed version `V`. Release: `T`. Must be read back from the zip and match before publishing (constitution 1.1.0) |

## `dev` pre-release

| Field | Value |
|-------|-------|
| Tag | `dev`, force-moved to the built commit `C` |
| Flags | Pre-release, not latest (outside a promotion) |
| Title | `Development build <V>` |
| Notes | `V`, `C`, run URL, `<!-- dev-commit: C -->`, `<!-- dev-version: V -->` |
| Asset | Exactly one `speckit-factory.zip`; `speckit-factory.zip.next` exists only during a swap |
| Stable URL | `https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip` |

States: absent, then pre-release (each dev build updates it), then promoted (maintainer action),
then pre-release again (the release run always restores it).

## Release `vT`

| Field | Value |
|-------|-------|
| `T` | `major.(minor+1).0` of the Computed version `V` at the promoted commit `C` |
| Tag | `vT` on `C` itself, created by the release API |
| Flags | Full release, latest |
| Asset | `speckit-factory.zip` of `C`, packaged manifest version `T` |
| Notes | Promoted dev version `V` and commit `C` |

### Version flow

```mermaid
gitGraph
  commit id: "A" tag: "v0.0.0"
  commit id: "B 0.0.1"
  commit id: "C 0.0.2" tag: "v0.1.0"
  commit id: "D 0.1.1"
```

## Workflow run kinds

| Kind | Trigger | Writes |
|------|---------|--------|
| Dev build | `push` to `main` of an untagged commit | `dev` asset, tag and notes |
| Skipped dev build | `push` to `main`, or a re-run, of a commit that already carries a Version tag or is no longer the head of `main` (FR-003) | None |
| Release | `release` `released` with tag `dev` | Tag and release `vT`; restores `dev` flags |
| Ignored release | `release` `released` with any other tag | None |

There is no manual trigger (FR-002). No run kind commits to any branch. The `dev` tag is a channel,
not a Version tag (research R13).

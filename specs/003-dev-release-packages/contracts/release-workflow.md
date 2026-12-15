# Contract: Release Workflow and Scripts

Data shapes are in [data-model.md](../data-model.md), and decisions are in
[research.md](../research.md).

## `.github/workflows/release.yml`

### Triggers and jobs

| Event | Condition | Job |
|-------|-----------|-----|
| `push` | `branches: [main]` | `dev-build` |
| `release` | `types: [released]`; `tag_name == 'dev'` | `release` |
| `release` | `types: [released]`; `tag_name != 'dev'` | `ignored-release` (notice only) |

- There is no `workflow_dispatch` trigger (FR-002). Retries use GitHub's *Re-run jobs*.
- The workflow-level permission is `contents: read`. Only `dev-build` and `release` get
  `contents: write`.
- No job runs `git commit` or `git push` to a branch.
- Scripts are always invoked as `bash .github/scripts/<name>.sh`.

### Concurrency

| Job | Group | `cancel-in-progress` |
|-----|-------|----------------------|
| `dev-build` | `speckit-factory-dev` | `false` |
| `release` | `speckit-factory-release` | `false` |

### Shared steps (used by `dev-build` and `release`)

1. **Checkout**: pinned checkout with `fetch-depth: 0`.
2. **Tagged-commit check** (research R12): `git tag --points-at "$C" --list 'v[0-9]*.[0-9]*.[0-9]*'`.
3. **Test gate** (research R10): pinned `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`,
   then `pip install -r requirements-dev.txt`, then `python -m unittest discover -s tests`. This
   runs before any packaging.
4. **Version**:
   1. the reachable-tag check (research R2);
   2. `paulhatch/semantic-version@5ae1354e589c5a67345fb2c6e65b025ff676d7c7` with the inputs listed
      in research R1;
   3. `version.sh validate` on its `version` output.

### `dev-build` guarantees

1. If the tagged-commit check finds a tag, or `C` is no longer the head of `main` (research R12),
   the job:
   - writes a notice and summary naming the reason (already released as that tag, or a newer
     commit exists);
   - skips every later step;
   - succeeds without touching `dev` (FR-003).
2. Otherwise, it runs the test gate, then builds the commit `C = github.sha` of `main` at
   version `V`.
3. Runs `package.sh V`, and requires `version.sh packaged` to equal `V`. `dev` is not a version
   tag (research R13).
4. Updates `dev`:
   - swaps the asset only after the full upload;
   - moves the tag to `C`;
   - writes notes with the `dev-commit` and `dev-version` markers.
5. Creates no `v` tag, release or commit. Leaves `dev` as a pre-release that is not latest.
6. The summary states `dev`, `V`, `C` and the stable URL, the skip reason, or the failure reason.

### `release` guarantees

1. Checks out `github.sha` (`C`) and runs the test gate.
2. Fails without writing anything unless all of these hold:
   - the event's assets include `speckit-factory.zip`;
   - the `dev-commit` marker equals `C`;
   - the recomputed `V` equals the `dev-version` marker;
   - `T = next-minor V` is valid;
   - `C` carries no `v` tag (the tagged-commit check finds nothing);
   - no release or tag `vT` exists;
   - `package.sh T` succeeds and `version.sh packaged` equals `T`.
3. Runs `gh release create vT --target C --latest` with the package, as the only write.
4. Always restores `dev` to a pre-release that is not latest, and writes the summary: `release`,
   `T`, `V`, `C`, and the URL or failure reason.

## `.github/scripts/version.sh`

```text
version.sh validate <v>      # exit≠0 unless <v> matches major.minor.build
version.sh next-minor <v>    # prints major.(minor+1).0
version.sh packaged <zip>    # prints extension.version from extension.yml inside <zip>
```

## `.github/scripts/package.sh`

```text
package.sh <version> <output-zip>
```

Validates `<version>` and stages `src/speckit-factory/.` plus `LICENSE`. Requires exactly one
`  version: "0.0.0"` line in the staged manifest, replaces it with `<version>`, and zips the result
to `<output-zip>`. It never modifies the working tree.

# Contract: Prepare workflow units

Extends `src/factory/workflows/prepare.py` (FR-033, FR-034, SC-008). Decisions and evidence are in
[R16](../research.md#r16-prepare-installs-a-workflow-and-its-folder-as-one-unit). Everything not
listed here keeps its current behavior: outcomes, reasons, force handling, locking, atomic
publication, recovery and the `validate` mode.

## Bundle layout

Bundle root: `github/workflows/` next to Prepare's skill copy of `workflows/prepare.py`.

| Entry | Rule |
|---|---|
| `<stem>.yml` / `<stem>.yaml` | A workflow, as today. |
| `<stem>/` | Optional folder of the workflow `<stem>.yml` or `<stem>.yaml`. Holds only regular files with portable names (`[A-Za-z0-9][A-Za-z0-9._-]*`, no reserved Windows device names). |
| anything else | The package is invalid. |

`load_bundle` fails with "the extension package is invalid" for: a link or non-regular entry, a
nested folder, a folder without a matching workflow, an empty folder, or an invalid name.

Bundle keys are relative names: `speckit-sync.yml`, `speckit-sync/apply.py`.

## Paths

- Destination: `.github/workflows/<key>`; manifest and report paths are
  `.github/workflows/<key>` with `/` separators.
- `name_of` accepts `.github/workflows/<workflow>` and `.github/workflows/<stem>/<file>` only.
- The destination folder `.github/workflows/<stem>/` is created on demand with the same
  real-directory checks as `.github/workflows/`; a file, link or junction there stops Prepare with
  an error naming the path.
- The case-insensitive collision check covers bundle keys and manifest paths, including folder
  files.

## Unit decisions

A unit is one workflow plus every bundle file in its folder plus every manifest path in that
folder. For each unit, in sorted path order:

1. **Decide** each file with today's per-file rules, without writing:
   `installed` (missing), `upgraded`, `unchanged`, `overwritten` (force), `skipped-modified`
   (changed locally or not a regular file), `skipped-untracked`, or `retired` (in the manifest
   but no longer bundled).
2. **Block**: if any file decides `skipped-modified` or `skipped-untracked`, no file of the unit
   is written. Each file that would have been written (`installed`, `upgraded`, `overwritten`)
   is reported with the blocking file's action and the reason
   `Not written because <blocking path> <was changed locally | is not a regular file | exists but was not installed by Prepare>; left unchanged.`
   The blocking file keeps its own reason. `unchanged` and `retired` files keep theirs.
3. **Write**: otherwise each file is published with today's atomic per-file publication. A file
   that changes or appears during the run is reported as today (`changed-during-run`,
   `appeared-during-run`); files already published stay published (see Recovery).

A workflow without a folder is a unit of one file and behaves exactly as today.

## Recovery

Publication stays one file at a time with one `pending.json`. An interrupted run, or a run in which
a file of the unit is changed by something else after Prepare decided it (`changed-during-run`,
`appeared-during-run`), can leave a unit partly written. This is the only case SC-008 excludes.
The next run recovers the pending file and then decides the unit again: published files come out
`unchanged`, missing ones `installed`, unmodified old ones `upgraded`.

## Report

- Unchanged shape: `{"force": bool, "files": [{"path", "action", "reason"}]}`, one entry per
  file, paths unique and sorted.
- `validate_report` accepts folder paths (`name_of`).
- Actions are unchanged; no new action is introduced.

## Manifest

- Unchanged version and shape (`{"version": 1, "files": {path: sha256}}`); folder files are new
  keys. Existing manifests stay valid.

## Prepare skill resources

`extension.yml` lists every bundle file of a unit by explicit path under
`speckit.factory.prepare` `resources`, for example:

```yaml
resources:
  - "workflows/prepare.yml"
  - "workflows/prepare.py"
  - "github/workflows/speckit-sync.yml"
  - "github/workflows/speckit-sync/README.md"
  - "github/workflows/speckit-sync/affected.py"
  - "github/workflows/speckit-sync/apply.py"
  - "github/workflows/speckit-sync/evaluate.py"
  - "github/workflows/speckit-sync/versions.py"
```

A test checks that the resources list equals the files under `src/factory/github/workflows/`.

## Tests (`tests/test_prepare.py`)

- Placeholder unmodified → workflow `upgraded`, folder files `installed`.
- Placeholder modified → workflow `skipped-modified`; folder files `skipped-modified` naming it;
  nothing written.
- Unit installed, one helper changed → every other file `skipped-modified` naming the helper;
  force → helper `overwritten`, others `upgraded`/`unchanged`.
- Hand-written `speckit-sync/README.md` → `skipped-untracked` for the unit, also with force.
- Deleted folder file → `installed` (reinstalled) with the rest unchanged.
- Folder file no longer bundled → `retired`, does not block.
- Invalid bundles: nested folder, link, orphan folder, empty folder, bad name.
- Folder path is a file or link in the project → error.
- Interrupted publication inside a unit → the next run completes it.

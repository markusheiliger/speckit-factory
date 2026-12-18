# Data Model: Prepare force overwrite

## Force mode

| Field | Source | Values | Rules |
|---|---|---|---|
| `Force mode.value` | Command argument `force`, or workflow input `force` (exactly `true` or `false`, default `false`), passed to the helper as `PREPARE_FORCE` | `true` / `false` | Per run; never stored. Any other input value is rejected by Spec Kit before the run starts ([research R1](research.md#r1-input-type-and-validation)). An unset `PREPARE_FORCE` means `false`; any other value makes the helper fail before it takes the lock. |

## Ownership record (unchanged schema)

`.specify/factory/prepare/manifest.json`: `{"version": 1, "files": {"<.github/workflows/name>": "<sha256>"}}`.

- `Ownership record.files[path]`: in force mode it is updated after each `overwritten` publication
  and for each `realigned` file. No entry is ever added for a file Prepare did not write (FR-008).

## Decision table

Evaluated in this order for each bundled or recorded path. Columns: force off / force on.

| # | Condition | Force off | Force on |
|---|---|---|---|
| 1 | Not bundled any more | `retired` / `retired` | same |
| 2 | Destination missing | `installed` (`installed` or `reinstalled`) | same |
| 3 | Exists, not recorded | `skipped-untracked` / `untracked` | same |
| 4 | Recorded, not a regular file | `skipped-modified` / `not-regular` | same |
| 5 | Recorded, hash ≠ recorded, content = bundle | `skipped-modified` / `modified` | `unchanged` / `realigned` (record updated, no write) |
| 6 | Recorded, hash ≠ recorded, content ≠ bundle | `skipped-modified` / `modified` | `overwritten` / `overwritten` (published with `expected` = current hash) |
| 7 | Recorded, hash = recorded = bundle | `unchanged` / `unchanged` | same |
| 8 | Recorded, hash = recorded ≠ bundle | `upgraded` / `upgraded` | same |

Publication outcomes that override rows 2, 6 and 8 (both modes):

| Race | Result |
|---|---|
| Destination appeared before an install | `skipped-untracked` / `appeared-during-run` |
| Destination changed or became non-regular before a replacement | `skipped-modified` / `changed-during-run` |

## Report

```json
{"force": false, "files": [{"path": ".github/workflows/a.yml", "action": "installed", "reason": "Destination did not exist."}]}
```

- `Report.force`: JSON boolean; MUST equal the run's force mode.
- `Report.files`: non-empty, sorted, unique paths. Each entry has exactly `path`, `action` and
  `reason`.
- `Report.files[].action`: one of `installed`, `upgraded`, `unchanged`, `overwritten`,
  `skipped-modified`, `skipped-untracked`, `retired`. `overwritten` is valid only when
  `Report.force` is `true`.
- `Report.files[].reason`: non-empty text from the helper's reason table ([research R3](research.md#r3-classification-in-force-mode)).

## Pending publication (unchanged schema)

`pending.json`: `{version, path, expected, intended, stage, swap}`. For a forced publication,
`expected` is the hash of the user's changed file observed at decision time.

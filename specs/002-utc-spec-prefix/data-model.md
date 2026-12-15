# Data Model: UTC Spec Directory Prefixes

No data is stored. These are the values the hook reads and produces during one run.

## Numbering settings (read)

Source: `.specify/init-options.json`.

| Field | Values | Notes |
|---|---|---|
| `feature_numbering` | `timestamp`, `sequential`, absent | Current setting |
| `branch_numbering` | `timestamp`, `sequential`, absent | Deprecated; precedence is decided by the native skill |

## Helper result (produced)

Emitted once as JSON; see [contracts/timestamp-helper.md](contracts/timestamp-helper.md).

| Field | Type | Rule |
|---|---|---|
| `status` | `ok` or `error` | `error` when facts needed for a decision are unavailable |
| `utc_timestamp` | string | `YYYYMMDD-HHMMSS`, UTC, same instant for the whole run |
| `feature_numbering` | string or null | Raw value |
| `branch_numbering` | string or null | Raw value |
| `explicit_feature_directory` | string or null | `SPECIFY_FEATURE_DIRECTORY` from the environment, unchanged |
| `specify_skill_path` | string or null | Repo-relative path of the file supplying `speckit.specify` |
| `specify_skill_source` | `artifact`, `integration-manifest` or null | Which resolution step found it |
| `error` | string or null | Actionable message when `status` is `error` |

## Hook outcome (reported to the native command)

| Outcome | When | Output |
|---|---|---|
| `set` | Effective mode is timestamp and no explicit directory | `SPECIFY_FEATURE_DIRECTORY=<path with UTC prefix>` |
| `skip` | Explicit directory, sequential or no numbering preference | No value; native behavior applies |
| `error` | Timestamp mode needs an override but the skill file cannot be resolved | Actionable message; no value |

Validation: a `set` path starts with the native specs location and a directory name of the form
`<utc_timestamp>-<short-name>`, as defined by the resolved skill.

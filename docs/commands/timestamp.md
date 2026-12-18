# `/speckit-factory-timestamp`

Back to the [help overview](../README.md). Used in the scenario
[Name spec directories with UTC timestamps](../scenarios/utc-spec-directories.md).

Timestamp makes timestamp-numbered spec directories use UTC for their `YYYYMMDD-HHMMSS` prefix.
The format is unchanged.

## Invocation

Native `/speckit-specify` runs Timestamp automatically through Factory's mandatory
`before_specify` hook (`speckit.factory.timestamp`). You can also invoke it directly:

```text
/speckit-factory-timestamp
```

It takes no parameters.

## Prerequisites

- Spec Kit 1.4.8 or later, with `specify` on `PATH`.
- A Python 3 interpreter available to the agent's shell. Spec Kit fixes the interpreter when the
  extension is installed: the project's `.venv`, then `python3` or `python` on `PATH`, otherwise
  the interpreter running Spec Kit.

## When it acts

- It supplies `SPECIFY_FEATURE_DIRECTORY` only when the project's effective numbering mode is
  timestamp and no directory was given explicitly.
- Explicit directories, sequential numbering and projects without a numbering setting are left
  to native Spec Kit.
- It never creates the spec directory or files, writes `.specify/feature.json` or touches
  branches. Branch names created by other hooks, such as the git extension's, keep their own
  timestamps.

## How it builds the directory

The bundled helper `scripts/timestamp.py` reports the UTC timestamp, the numbering settings and
the file that currently supplies `speckit.specify`. It finds that file with
`specify artifact info speckit.specify`, which reflects presets and overrides, and falls back to
the default integration's manifest under `.specify/integrations/`. Timestamp then follows that
file's own rules for the directory name and replaces only the timestamp.

## Results and failures

On success, the spec directory that `/speckit-specify` creates uses a UTC prefix. If the project
uses timestamp numbering but the specify skill file cannot be found, Timestamp reports
`TIMESTAMP_OUTCOME=error` with the reason and supplies no directory, instead of guessing or
falling back to local time.

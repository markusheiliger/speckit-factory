# Name spec directories with UTC timestamps

Back to the [help overview](../README.md).

If your project numbers spec directories with timestamps, Factory makes the `YYYYMMDD-HHMMSS`
prefix use UTC, so directories created by people in different time zones sort in the order they
were created.

## Steps

1. Use timestamp numbering in the project: `.specify/init-options.json` must select timestamp
   numbering. With sequential numbering or no numbering setting, Factory leaves naming to Spec Kit.
2. Run `/speckit-specify` as usual, without an explicit directory. Factory's
   [`/speckit-factory-timestamp`](../commands/timestamp.md) hook runs first and supplies the
   UTC-prefixed directory name.
3. If the hook reports `TIMESTAMP_OUTCOME=error`, follow its reason; it supplies no directory
   rather than falling back to local time.

An explicitly given directory is always used as is. Branch names created by other hooks keep their
own timestamps.

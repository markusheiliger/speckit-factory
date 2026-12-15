# Quickstart: Validate UTC Spec Directory Prefixes

## Prerequisites

- Spec Kit CLI 1.4.8 or later and an agent supported by Spec Kit.
- A separate consumer project created with `specify init`, not this repository.

## Setup

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/speckit-factory
```

Confirm `.specify/extensions.yml` lists `speckit.speckit-factory.timestamp` under
`hooks.before_specify` with `optional: false`.

## Automated checks (this repository)

```sh
python -m unittest discover -s tests
```

Expect all tests to pass, including the helper cases in `tests/test_timestamp.py`.

## Scenarios

1. **UTC prefix with differing local date** — Set `feature_numbering` to `timestamp` in
   `.specify/init-options.json`. Set the machine or shell time zone to a positive offset (for
   example UTC+14) shortly after local midnight, run `/speckit-specify` with any description.
   Expect the hook to report `TIMESTAMP_OUTCOME=set`, and the created directory and
   `.specify/feature.json` to use the UTC date and time. Repeat with a negative offset (for
   example UTC−10). (US1, SC-001, SC-003)
2. **Explicit directory** — Provide `SPECIFY_FEATURE_DIRECTORY=specs/custom-dir`. Expect `skip` and
   `specs/custom-dir` used unchanged. (US2, SC-002)
3. **Sequential and default numbering** — Set `feature_numbering` to `sequential`, then remove it.
   Expect `skip` and native `NNN-` directories. (US2, SC-002)
4. **Unresolvable skill** — Temporarily rename the default integration's manifest under
   `.specify/integrations/` in timestamp mode. Expect `error` with an actionable message and no
   directory supplied by the hook. Restore the file afterwards. (FR-006)
5. **Preset override** — With a preset that overrides `speckit.specify`, expect the helper to report
   `specify_skill_source: artifact` and the preset's installed file. (Clarification 1)

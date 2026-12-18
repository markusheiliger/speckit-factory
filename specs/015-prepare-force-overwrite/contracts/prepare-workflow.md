# Contract: Prepare workflow and helper

## `workflows/prepare.yml` (version 0.2.0)

```yaml
inputs:
  force:
    type: string
    enum: ["true", "false"]
    default: "false"
steps:
- id: apply      # unchanged run line
  env:
    PREPARE_FORCE: '{{ inputs.force }}'
- id: validate   # unchanged run line
  env:
    PREPARE_REPORT: '{{ steps.apply.output.stdout }}'
    PREPARE_FORCE: '{{ inputs.force }}'
```

- Input values reach the helper only through `env`, never through the `run` line.
- An invalid value fails `specify workflow run` with exit 1 and
  `Input 'force' value '<v>' not in allowed values: ['true', 'false'].` before a run is created
  ([research R1](../research.md#r1-input-type-and-validation)).

## `workflows/prepare.py`

| Mode | Environment | Behavior |
|---|---|---|
| `apply` | `PREPARE_FORCE` optional: `true`, `false` or unset (= `false`) | Any other value: exit 1 with `prepare: error: PREPARE_FORCE must be 'true' or 'false'` before taking the lock or reading any state. Otherwise classify per the [decision table](../data-model.md#decision-table) and print `{"force": <bool>, "files": [...]}`. |
| `validate` | `PREPARE_REPORT`, `PREPARE_FORCE` | Same `PREPARE_FORCE` check. Fails (exit 1) unless the report keys are exactly `force` and `files`, `force` equals `PREPARE_FORCE`, every entry passes the existing checks, and `overwritten` appears only when `force` is `true`. On success prints `{"valid": true, "files": <n>}`. |

Test-only fault points (`PREPARE_TEST_FAULT=<point>:<name>`): `before-publish`, `after-publish` and
`link-error` as today, plus `race`. `race` changes or creates the destination at the
`before-publish` location and continues ([research R6](../research.md#r6-race-case-test-hooks)).

## Compatibility

- Without the input, the workflow behaves as before. The only report difference is
  `"force": false` (SC-004).
- The report shape is internal to Prepare (produced by `apply`, consumed by `validate` and the
  command), so adding `force` changes no external consumer.

# `/speckit-factory-status`

Back to the [help overview](../README.md). Used in the scenario
[Track spec Status through the lifecycle](../scenarios/track-spec-status.md).

Status checks the recorded `**Status**` of specs and corrects it when it is wrong. Factory's
lifecycle hooks run the same evaluation automatically; run the command yourself to check a spec on
demand or a batch of specs. The bundled [sync workflow](../scenarios/sync-status-in-ci.md) also runs
it in CI on your default branch.

## Invocation

Check the selected feature:

```text
/speckit-factory-status
```

Or name the exact project-relative feature directories to check instead:

```text
/speckit-factory-status specs/012-billing product/features/tax
```

There is no implicit scan of all specs.

## Prerequisites

Factory installed, and specs whose `spec.md` has a `**Status**` field.

## Results

Status returns one result per distinct target, in the order requested:

| Result | Meaning |
|---|---|
| `unchanged` | The recorded Status matches the verdict. |
| `corrected` | Factory confirmed a write in either direction and reports the previous and resulting Status. |
| `inconclusive` | Factory could not verify the target, its readiness or the write. Fix the reported problem before retrying. |

Factory checks unnamed [dependencies](../scenarios/spec-dependencies.md) without writing them and
re-evaluates specs that depend on a corrected spec. Corrected dependents are reported separately.
For how the verdict is reached, see [how Status is decided](../scenarios/track-spec-status.md#how-status-is-decided).

## What it changes

Only the `Status` value in an evaluated `spec.md`. Status does not record
[readiness evidence](../scenarios/readiness-evidence.md), analyze or regenerate artifacts, prompt,
or perform Git or remote operations. A failed write does not undo a confirmed correction to
another spec.

## Migrate from the former Status modes

- Remove the `revalidate` argument and name the specs you want to check.
- A bare `/speckit-factory-status` now validates and can correct the selected feature; it no
  longer produces a read-only freshness report.
- The direct `status.py revalidate` runner and its versioned JSON output and exit codes are no
  longer supported, and there is no replacement machine-readable contract.
- The skills `/speckit-factory-status-draft`, `/speckit-factory-status-analyze`,
  `/speckit-factory-status-implement` and `/speckit-factory-status-converge` were removed without
  aliases. Lifecycle updates now run through the native commands' hooks.
- Custom callers should pass the actual command context to `speckit.factory.status`, not a
  requested target value.

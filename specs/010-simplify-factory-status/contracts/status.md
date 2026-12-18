# Contract: Factory Status

```text
/speckit-factory-status [spec-id ...]
```

- Without IDs, check the selected feature. If it cannot be resolved, explain how to
  select or name a feature and do not write anything. If it resolves to an in-project
  feature outside Factory's discovery scope, report that target as `inconclusive`
  and explain how to configure its location; do not broaden discovery implicitly.
- With IDs, use exact project-relative feature directories, e.g.
  `/speckit-factory-status specs/012-billing product/features/tax`.
  The second location must be within Factory's configured discovery scope. Apply
  [009 discovery and dependency rules](../../009-portable-readiness-revalidation/contracts/status-revalidation.md#discovery-and-dependency-declaration);
  do not infer an ID from its number, basename, case variant or local absolute path.
  Do not switch or persist the selected feature.
- Return one result per distinct requested target, in first occurrence order.
  Independent targets still receive results when a target is missing, ambiguous or unreadable.
  If a run-wide discovery failure prevents evaluation, report each distinct requested target
  as `inconclusive` with the shared cause; do not claim any correction.

| Outcome | Meaning |
|---|---|
| `unchanged` | No correction needed: Ready passed the checks, or Status is verified Draft or Completed. |
| `corrected` | Confirmed invalid Ready was written as Draft; include the confirmed reason or reasons. |
| `inconclusive` | Target, readiness or write could not be verified; include an actionable diagnostic and do not claim a correction. |

Only a targeted spec's Status field may change. Inspect prerequisites as needed without
writing or listing unnamed ones; a confirmed readiness failure in an unnamed Ready
prerequisite may block a named dependent. A named prerequisite's failed write is not
a confirmed correction. Do not run analysis, regenerate artifacts, publish or migrate
evidence, prompt, or perform Git or remote operations.

## Compatibility

The legacy `revalidate` argument is not an alias. Bare Status validates the selected
feature; it no longer returns standalone artifact freshness. Name the intended specs to
replace a former project-wide request. Direct uses of old and internal mode names are
not accepted as modes; explain the supported usage without dispatching them.

The Spec Kit command is the only supported public entry point. The 009 direct runner
and versioned result/exit-code contract are retired without replacement. Internal
evidence and lifecycle operations remain available to their existing hook and workflow
callers, not to users as service modes. The rendered per-target outcomes are a
user-facing contract, not a structured-output API.

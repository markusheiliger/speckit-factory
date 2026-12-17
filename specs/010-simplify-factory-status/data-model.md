# Data Model: Targeted Factory Status

This design adds no persistent schema. It uses 009's
[spec index, evidence and task inventory](../009-portable-readiness-revalidation/data-model.md)
and distinguishes the following run-local entities.

| Entity | Fields and invariants |
|---|---|
| Target request | Explicit ordered IDs or one native feature selection, never both. Canonical project-relative IDs use `/` separators. Exact repeated inputs have one result; invalid inputs are not normalized into another valid ID. |
| Spec observation | Indexed identity, current Status and expected spec bytes, dependency declarations, and (when needed) freshness/task observations. Preserve unknown separately from missing or stale. |
| Dependency observation | Relationship to a named or unnamed prerequisite; confirmed valid, definite blocker, or unverified. Keep evidence for blockers and transitive paths needed to verify the decision. |
| Target result | Target ID (or the unresolved explicit ID), outcome, and human-readable reasons or remedy. No entry for an unnamed prerequisite. With no resolvable selection there is a selection diagnostic, not a fabricated target. |

## Decision states

| Starting condition | Outcome / transition |
|---|---|
| Verified Draft or Completed | `unchanged`; do not check for promotion or reopen. |
| Ready, requirements verified, no blocker | `unchanged`; no write. |
| Ready, definite blocker and guarded replacement succeeds | `corrected`; Ready to Draft. |
| Ready, unverified and no independent definite blocker | `inconclusive`; no write. |
| Invalid ID, unverified Status, unsafe or failed replacement | `inconclusive`; no claimed write; include remedy. |

For a named dependency that starts Ready, propagate its correction only after its Draft
write succeeds. If the write fails, that unresolved dependency alone cannot demote another
target. In contrast, a confirmed readiness failure in an unnamed Ready prerequisite can
block a named dependent without writing the prerequisite. Uncertainty alone cannot demote
a dependent. A separately confirmed blocker may still warrant a correction. The order of
results reflects the request; it never drives the readiness decision.

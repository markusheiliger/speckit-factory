# Contract: Unified Status Evaluation

`/speckit-factory-status [spec-id ...]` keeps
[010's targeting contract](../../010-simplify-factory-status/contracts/status.md).
It emits one result per distinct target in first occurrence order, followed by dependents
with confirmed corrections or inconclusive writes that were not already reported as targets.
A correction includes the previous and new Status. Every result explains the verdict with rule IDs.
Public Status does not produce evidence, run analysis, regenerate files, prompt, or
perform Git or remote operations.

## Evaluation order

Apply P1, P2, and FR-004a in order as defined in the [data model](../data-model.md#state-transitions).
Otherwise apply R1–R9 in [the specification](../spec.md#functional-requirements).
Only specs that reach this pass are subject to FR-015. R2, R4, and R6 use the same
Status-excluding `spec.md` fingerprint; a Status correction alone cannot stale those records.
Within R1–R9, a definite failure outranks an inconclusive readiness rule. P1 and guarded
writes are separate inconclusive paths. Check the write guard per spec: an input change
prevents that spec's write, and an unconfirmed write is not reported as a correction. Keep
and report earlier confirmed corrections to other specs.

An unnamed prerequisite that is read but not targeted or reached by a confirmed
correction is not written. After any confirmed correction, re-evaluate all transitive
dependents in the same run.

## Dependency declaration

Use the case-insensitive bold `**Depends on**:` label in the spec header and an ordinary
Markdown bullet list. Each item must be exactly one relative link to a spec folder or
its `spec.md`, for example `- [Prerequisite](../010-simplify-factory-status/spec.md)`.
Link text is not an identifier. No declaration or an empty list means no dependencies.
Repeat labels, near-miss labels, JSON arrays, non-links, absolute or external links, and
out-of-scope targets are malformed. Diagnose malformed declarations only when evaluation
reaches R7; P2 and FR-004a do not run that rule. Missing or ambiguous dependencies,
cycles and Draft prerequisites fail R8; unverifiable prerequisites are inconclusive.

## Command completion

| Command or phase | On verified success |
|---|---|
| Plan or Tasks | Publish the applicable generation baseline, then evaluate. |
| Standalone Analyze | Publish the Analyze record, then evaluate. |
| Graduate Analyze | Publish the same record and evaluate without adding output to the captured phase result. |
| Specify, Clarify, Implement, Converge or Graduate finalization | Evaluate only; no evidence published. |

| Failure path | Factory action |
|---|---|
| Standalone native command reports a failure to Factory | Evaluate on observed completion; publish no evidence, leave existing evidence unchanged, and preserve the original failure. |
| Factory-owned launcher observes a failed child before its after-hook | Launcher requests evaluation with the same evidence and failure guarantees. Emit no success-shaped phase result. |
| Unmanaged exit Factory cannot observe | No evaluation guarantee. |

The [Spec Kit v1.4.8 Analyze template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L224-L228)
places its after-hook after reporting, not in a process-level `finally`. Factory does
not pass the outcome, Graduate phase, or an append flag as an input to the verdict.
Converge's appended tasks are evaluated under FR-004a when applicable: Ready remains
Ready and Completed returns to Ready until all tasks are checked.

## Compatibility

Document the rejected JSON-array form, the replacement link syntax, bidirectional
Status corrections, and the treatment of Ready specs missing evidence when they reach R1–R9.
Migrate this repository's legacy declarations without running Factory or changing author-set Status.

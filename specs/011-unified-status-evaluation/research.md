# Research: Unified Spec Status Evaluation

## One evaluator and guarded corrections

**Decision**: Reuse `discover_specs`, `_freshness`, `_task_inventory`, and `_guarded_status`
in `src/factory/scripts/status.py`. Apply P1, P2, and FR-004a before R1–R9. Build reverse
dependency edges from the index. Read prerequisites without writing them unless independently
eligible; after each confirmed correction re-evaluate affected dependents against the new
state. Invalidate affected memoized verdicts and validate each decision's inputs before
writing. Order results by requested targets, then dependents with confirmed corrections
or inconclusive writes.

**Rationale**: This preserves one verdict, handles named targets in any order, and avoids
claiming a correction after an unconfirmed write. A concurrent input change or unconfirmed
write is inconclusive only for the affected spec; earlier confirmed corrections remain and
are reported. P2 and FR-004a bypass the whole readiness pass, including FR-015's missing
evidence rule and R7's malformed-dependency diagnostic. Converge needs no evidence.

**Alternative rejected**: Extending the event-specific verdicts would preserve two sources
of truth and let the caller influence Status.

## Evidence and command completion

**Decision**: Reuse Factory's attempt and consumed-input receipts. Retain Plan and Tasks
records; register `before_analyze` to start an Analyze attempt, measure the artifacts when
consumed, and publish an Analyze record only after successful completion with verified
non-negative integer critical and high counts. A failed or unverifiable run publishes
nothing new. Once failure is observed, request evaluation without passing the failure
as a rule input. Preserve the native failure and existing evidence; surface recording
and evaluation failures separately. For standalone commands, use the completion path
that receives a reported failure. For Factory-managed children, the launcher handles
an observed failure before the child's after-hook can run. Neither path promises
evaluation for an unmanaged exit Factory cannot observe.

**Rationale**: Spec Kit **v1.4.8** documents the
[Analyze hook events](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L686-L687).
The Analyze template can [abort during prerequisite resolution](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L65-L74)
before it reaches the [after-hook section following reporting](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L224-L228).
That ordering is upstream implementation evidence, not a process-level `finally` contract.
Validate the reported-failure path independently of the managed-child fallback.

**Alternative rejected**: Hashing files after Analyze alone does not establish which
inputs were used. Using a hook as a subprocess-exit callback is not an upstream contract.

## Shared freshness fingerprints

**Decision**: For R2, R4, and R6, use the existing Factory fingerprint helper with its
spec-specific Status exclusion for both measurement and comparison. Retain the existing
compatibility readers for Plan and Tasks records. Keep the write guard separate: it must
still detect a concurrent change to the recorded Status.

**Rationale**: A successful Draft-to-Ready correction does not change readiness evidence,
so an immediate rerun leaves Ready in place with zero writes. Other spec edits still
affect freshness; the write guard prevents replacing someone else's concurrent correction.

**Alternative rejected**: Hashing the entire spec for Tasks or Analyze would make a
Status-only correction invalidate its own evidence.

## Graduate capture

**Decision**: Keep evidence publication and evaluation as side effects outside the
terminal phase response. Send hook diagnostics to stderr; leave the single captured
Analyze object and its schema intact. On the managed failure path, evaluate without
publishing or emitting a success-shaped phase result.

**Rationale**: Factory's `workflows/phase.py` validates a single terminal phase object.
Separately, Spec Kit v1.4.8's
[captured command implementation](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/command/__init__.py#L356-L361)
sets `output_json` to false for captured command steps. Neither path requires embedding
Factory evidence or verdicts in the captured Analyze object.

**Alternative rejected**: Printing a second object or adding status fields couples
Graduate's phase parser to evidence and status internals.

## Dependency links and visible Markdown

**Decision**: Use the existing bounded header region and 009 discovery identities for
single relative Markdown links. Reject the old JSON array and malformed links. Share
Markdown exclusion handling between task counting and R9; inline code remains visible.

**Rationale**: A common parser for excluded regions avoids conflicting results. Dependency
targets remain portable and constrained to the configured scope.

**Alternative rejected**: Retaining the JSON array as an alias contradicts FR-014.

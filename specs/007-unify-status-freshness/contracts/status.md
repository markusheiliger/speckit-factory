# Contract: Factory Status

## Public skill

- **Manifest ID**: `speckit.factory.status`.
- **Copilot invocation**: `/speckit-factory-status` with no arguments requests a report for the
  selected feature. Resolve the feature without persisting any selection changes. If there is no
  selected feature, report an actionable error instead of choosing one by name or recency.
- **Output**: Two separately identified results, one for `plan.md` and one for `tasks.md`, each
  with `fresh`, `stale`, `missing`, or `unknown`. Give an explicit reason for `unknown`, and
  identify changed inputs for known stale results. A failure to evaluate one artifact must not
  affect the other result. Do not change files or block a native command.

Example report:

```text
plan.md: fresh
tasks.md: stale (spec.md changed)
```

The former `status-draft`, `status-analyze`, `status-implement`, and `status-converge`
names are retired. Users should invoke the native lifecycle command for updates or use the
bare `status` skill for a report; arbitrary user-supplied target states are not supported.

## Hook and workflow caller contract

Hook names below are caller context, not flags supplied by the Spec Kit CLI.

| Caller | Required context | Effect |
|---|---|---|
| `before_plan`, `before_tasks` | Matching native operation, before its setup | Open an evidence attempt and pass its ID to the current native command. No feature selection, Draft update, state write, or new confirmation. |
| `after_plan`, `after_tasks` | Confirmed successful completion, resolved feature; fully verified same-attempt generation receipt for baseline publication | Apply the existing Draft rule. Independently save only the relevant verifiable baseline, or explain why it was not saved. |
| `after_specify`, `after_clarify` | Confirmed successful command and resolved feature | Apply existing Draft rule; no baseline refresh. |
| `after_analyze` | Successful result, resolved feature, explicit standalone or intermediate Graduate mode, relevant finding counts | Apply existing analysis rule; no baseline refresh. |
| `after_implement`, `after_converge` | Successful result and resolved feature, with actual task completion or appended-task evidence | Apply existing Completed or Ready rule when eligible; no baseline refresh. |
| Graduate finalization | Resolved feature and explicit completed workflow verdict from Graduate, not an intermediate Analyze result | Apply existing final ready/not-ready rule; no baseline refresh. |

Each of the seven existing status-updating hooks remains mandatory. The caller must pass the
actual event and intended feature from the current command context; failed, cancelled,
unverified or mismatched context authorizes no lifecycle mutation. Baseline publication is
allowed only for verified generation. Missing evidence is reported independently of any valid
Status update. Keep Graduate's captured command stdout to its existing single JSON object.

### Private Plan/Tasks authoring evidence

This is a convention within the existing skill and its Python helper, not a new public command,
hook, or native template modification.

1. Bind the pre-hook's attempt ID to the feature directory returned by the normal native setup.
   Use the helper for native context loads: it delivers the complete tracked input buffers,
   fingerprints from the same reads, and measured optional input availability. Use that
   context for generation, including any delegates. If setup disagrees with the measured
   availability and generation relied on setup's list, or if any measured input is incomplete
   or replaced by an unmeasured read, continue without publishing freshness.
2. Before the native save, submit the complete intended output buffer to the helper for a
   digest, bound to the attempt and its expected artifact path. Save that same buffer through
   the normal authoring tool. Retain the successful tool result for that exact save in the
   current invocation, tied to the measured digest and target used for the call; a completion
   message or tool result for a different write does not suffice. The helper measures the
   buffer; it does not save, touch, or regenerate the artifact.
3. Give the after-hook the [complete receipt](../data-model.md#generation-receipt). Compare the
   live input fingerprints to the consumed fingerprints and compare the live artifact's digest
   to the pre-save output digest. Require explicit matching save confirmation. A mismatch or
   missing measurement skips baseline publication with a reason. Do not reconstruct a receipt
   from disk after the fact, reuse it across continuations, save again to get evidence, or block
   native completion on a skipped baseline.

Gate, transition, and data-state details are defined in the [spec](../spec.md) and
[data model](../data-model.md).

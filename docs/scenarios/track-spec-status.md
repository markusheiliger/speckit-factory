# Track spec Status through the lifecycle

Back to the [help overview](../README.md).

Factory keeps the existing `**Status**` field in each feature's `spec.md` accurate as you move
through the Spec Kit lifecycle. It is part of the Factory extension, not a separate preset, and
does not modify Spec Kit core.

## What happens at each step

| After you run | Resulting Status |
|---|---|
| `/speckit-specify`, `/speckit-clarify`, `/speckit-plan`, `/speckit-tasks` | `Draft` |
| `/speckit-analyze` with no CRITICAL or HIGH findings and at least one open task | `Ready` |
| [`/speckit-factory-graduate`](../commands/graduate.md) with a **ready** result and open tasks | `Ready` (intermediate findings keep it `Draft`) |
| `/speckit-implement` with every task checked | `Completed` |
| `/speckit-converge` that appends tasks | `Ready` |

Factory registers mandatory hooks after Specify, Clarify, Plan, Tasks, Analyze, Implement and
Converge, and before Plan, Tasks and Analyze. The before-hooks start measuring the inputs for
[readiness evidence](readiness-evidence.md); they don't edit the feature. Each hook reports
`updated`, `already_matching` or `skipped` with a reason.

## How Status is decided

The hooks, the [Status command](../commands/status.md), Converge and Graduate use the same
evaluator:

1. A nonempty task list with every task checked yields `Completed`.
2. A spec recorded as `Ready` or `Completed` with both checked and unchecked tasks is `Ready`.
3. Otherwise, `Ready` requires current Plan, Tasks and clean Analyze evidence, unchecked tasks,
   verified [dependencies](spec-dependencies.md) and no unresolved clarification markers.
4. Definite failures, including missing evidence, yield `Draft`. Evidence that cannot be verified
   makes the decision inconclusive, unless a definite failure also exists.

## Limits

Spec Kit v1.4.8 [surfaces hooks for the agent to execute](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L743-L755);
the CLI doesn't run them itself. If the agent skips a mandatory hook, or a command
[exits before its after-hook](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L65-L74),
the command can still succeed while Status stays stale. Factory evaluates failures reported by
the native command or observed by Graduate without recording evidence or hiding the original
failure, but it cannot observe other early exits. Converge only evaluates; it records no evidence.

To check or repair Status at any time, run [`/speckit-factory-status`](../commands/status.md). To keep
the Status on your default branch current without relying on local hooks, add the
[sync workflow](sync-status-in-ci.md), which runs the same command in CI after every push.

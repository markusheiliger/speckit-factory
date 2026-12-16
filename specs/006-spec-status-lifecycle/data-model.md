# Data Model: Spec Status Lifecycle

No separate database or persisted status history is introduced.

| Entity | Field | Meaning and constraints |
|--------|-------|-------------------------|
| Feature specification | `Status` | Exactly one canonical `**Status**: <value>` line. Recognized values are `Draft`, `Ready`, and `Completed`. Missing, duplicate, or unrecognized values are not rewritten. |
| Feature specification | Path | The existing `spec.md` path supplied by the after-hook instruction from the successful native command's resolved feature directory. Do not infer it from a branch name. |
| Task list | Open task count | Number of unchecked task-list entries used by analyze/implement lifecycle decisions. Only a successful command result and a readable current task file may authorize a transition. |
| Lifecycle result | Command outcome | Prior successful Spec Kit command and its result, available in the invoking agent conversation rather than a new persistent store. If unavailable or ambiguous, do not update. |
| Lifecycle result | Invocation mode | `standalone` or `graduate`; establishes which analysis readiness threshold applies. The agent must identify it from command context, not infer from a branch or feature name. If unclear, do not update. |
| Graduate result | Readiness outcome | Graduate's final `ready`, `not ready (findings)`, `not ready (clarification)`, or `unknown` result. Only a successfully completed `ready` outcome with at least one open task may set Ready. A successful not-ready outcome sets Draft; failed or unknown runs do not update. |

## State transitions

| Successful command event | Decision | Target |
|--------------------------|----------|--------|
| `after_specify` | Specification created | Draft |
| `after_clarify`, `after_plan`, `after_tasks` | Artifacts may have changed; re-analysis is required | Draft |
| `after_analyze` standalone | Report has a critical issue requiring resolution | Draft |
| `after_analyze` standalone | Report has no critical issue and `tasks.md` has at least one open task | Ready, even if high findings remain |
| `after_analyze` in Graduate | Analysis reports high or critical findings | Draft |
| `after_analyze` in Graduate | Analysis has no high or critical findings | Unchanged until Graduate completes successfully |
| Graduate completion | Final result is `ready` and `tasks.md` has at least one open task | Ready |
| Graduate completion | Final result is a successful not-ready outcome | Draft |
| `after_analyze` or Graduate completion | Invocation mode, final readiness or task state cannot support a decision | Unchanged |
| `after_implement` | Successful result and every task is checked | Completed |
| `after_implement` | Any task remains open, or completion cannot be verified | Unchanged |
| `after_converge` | Report confirms one or more tasks were appended | Ready |
| `after_converge` | No tasks were appended or outcome is unclear | Unchanged |

Failure or cancellation does not trigger a transition. A successful command event alone is not
sufficient for a state requiring semantic outcome checks; those decisions come from its visible
result. The `after_analyze` hook inside Graduate never promotes to Ready; Graduate's command
finalizes status from its completed run outcome using the same analysis status command and helper.
See [the hook contract](contracts/hook-contract.md).

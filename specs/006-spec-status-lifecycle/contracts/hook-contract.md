# Spec Status Lifecycle Hook Contract

## Integration boundary

Factory contributes mandatory `after_*` extension hooks through `src/factory/extension.yml`.
Each hook names a command registered in `provides.commands`; each command invokes the shared
status helper in `src/factory/scripts/`. The public integration surface is the documented Spec
Kit extension manifest. No Spec Kit core files or native command templates are modified.

The development checkout and consumers install this same extension source. Development uses
`specify extension add --dev <repo-root>\src\factory`; it creates a managed copy, so validation
must use a refreshed install after source changes. Do not copy lifecycle rules into `.specify/` or
maintain a separate preset. Ignore generated Factory skill copies in this checkout rather than
committing them as a second source of truth.

Hooks run after a successful lifecycle command, in the same agent session. A mandatory hook is
surfaced for execution by the agent; the Spec Kit CLI does not execute the hook command itself
or pass it a structured event result. Therefore hook instructions MUST establish the preceding
command's successful outcome and feature path from conversation context before calling the
helper. Analyze instructions must also determine whether the command is standalone or running
inside Graduate. If the result, path or mode is unclear, they MUST leave the spec unchanged and
explain why.

## Event mapping

| Manifest event | Registered command | Required decision |
|----------------|--------------------|-------------------|
| `after_specify` | Factory status Draft command | Set Draft |
| `after_clarify` | Factory status Draft command | Set Draft |
| `after_plan` | Factory status Draft command | Set Draft |
| `after_tasks` | Factory status Draft command | Set Draft |
| `after_analyze` standalone | Factory status analysis command | Set Draft for critical issues; set Ready when none are reported and at least one task remains open, even if high findings remain |
| `after_analyze` in Graduate | Factory status analysis command | Set Draft for high or critical findings; otherwise leave unchanged. Never promote on an intermediate Analyze result. |
| `after_implement` | Factory status implementation command | Set Completed only when every task is checked; otherwise unchanged |
| `after_converge` | Factory status convergence command | Set Ready only when the successful report confirms tasks were appended; otherwise unchanged |

These are mandatory hooks (`optional: false`). They are idempotent. No hook is registered for
`before_*` events because an unsuccessful or cancelled command must not change status. Standalone
analysis and Graduate use the same analysis command and writer but supply different contextual
readiness decisions. When context cannot distinguish them, leave the status unchanged.

## Graduate completion

Spec Kit v1.4.8 has no `after_graduate` lifecycle event. After its workflow completes successfully,
Factory's `/speckit-factory-graduate` command MUST pass Graduate's final readiness outcome and
resolved feature path to the same status-analysis command used by `after_analyze`. A final
`ready` result with open tasks sets Ready; a successful not-ready result sets Draft; `unknown`,
failed or cancelled runs leave the status unchanged. This completion step reuses the same helper
and transition rules; it is not a second status writer. If the workflow fails, skip finalization.

## Agent output compatibility

Graduate's workflow captures each native command output as one JSON object. A hook invoked within
a Graduate command MUST preserve that exact response contract and add no output that could break
JSON parsing. Report the final status result from Graduate's completion step, after the workflow
has finished, rather than appending prose to captured command output. Verify this with a compatible
real agent; fixture tests that replace command execution do not establish hook execution or
output compatibility. If the contract cannot be preserved, report Graduate validation as
incomplete rather than weakening the workflow's JSON checks.

## Shared status helper

The shared helper accepts the resolved spec file path and one target value from `Draft`, `Ready`,
or `Completed`. It updates exactly one canonical `**Status**: <recognized value>` line. It MUST:

- Leave all bytes outside the recognized value unchanged, including newline format and final
  newline.
- Leave the file unchanged when it already has the target value.
- Leave the file unchanged and return an actionable non-success result if the path does not
  identify a readable spec, the Status line is missing or duplicated, or its value is
  unrecognized.
- Report the outcome so the calling hook can tell the contributor whether it changed, already
  matched, or was left untouched.

The calling instructions MUST NOT invoke the helper on a failed or cancelled prior command, or
guess the target state when the result is ambiguous.

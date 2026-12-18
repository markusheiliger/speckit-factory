# Share readiness evidence with your team

Back to the [help overview](../README.md).

To set a spec to `Ready`, Factory needs evidence that its plan, tasks and Analyze result are
current. Factory records that evidence in your project so that fresh checkouts and teammates can
reuse it.

## Commit the evidence

Evidence is stored under `.specify/factory/freshness-v2/`. Commit these records with the project.
Don't commit the legacy, machine-local `.specify/factory/freshness/` directory.

The records use project-relative feature paths and line-ending-normalized fingerprints of UTF-8
text, so they stay valid across Windows and Linux checkouts.

## When evidence is recorded

- `/speckit-plan` and `/speckit-tasks` record evidence for the inputs they measured and the text
  they saved. If the saved text differs from what was measured in more than CRLF/LF line endings,
  no evidence is recorded.
- `/speckit-analyze` records the fingerprints of `spec.md`, `plan.md` and `tasks.md` and the
  verified CRITICAL and HIGH finding counts.
- Editing only the Status field doesn't affect evidence; a substantive edit can invalidate it.
  Rerun `/speckit-plan` or `/speckit-tasks` to record new evidence.

See [Track spec Status through the lifecycle](track-spec-status.md) for how evidence feeds into
Status.

## Migrate v1 evidence

Older v1 records are kept and converted only by Factory's
[upgrade helper](../install.md#upgrade-an-existing-factory-install), and only when their original
checkout and complete evidence can be verified. The upgrade reports each v1 record as `migrated`,
`already_migrated`, `unverifiable` or `error`, and counts record groups bound to another checkout
as unbound.

Absent, malformed, foreign-checkout or since-edited records are never converted; those artifacts
report `unknown` until a normal Plan or Tasks run records new evidence. For each record it doesn't
convert, the upgrade tells you whether to rerun it in the original checkout or rerun
`/speckit-plan` or `/speckit-tasks`. Review and commit migrated records yourself.

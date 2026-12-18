# Data Model: Development Status Hooks

| Entity.field | Constraint |
|---|---|
| `Lifecycle event.name` | `before_<cmd>` or `after_<cmd>` for each `<cmd>` whose generated `.github/skills/speckit-<cmd>/SKILL.md` checks `hooks.<event>`. Today there are 18: constitution, specify, clarify, plan, tasks, checklist, analyze, implement, converge. |
| `Hook registration.extension` | `dev`, a repository-local, non-Factory ID. The same value is used for every entry. |
| `Hook registration.command` | `dev-spec-status`, the repository-local skill. No other command is allowed. |
| `Hook registration.enabled` | `true`. |
| `Hook registration.optional` | `false` (mandatory). |
| `Hook registration.condition` | Absent or null. A non-empty value is forbidden. |
| `Hook registration.priority` | `10` (`DEFAULT_HOOK_PRIORITY`). |
| `Hook registration.prompt` | Informational text naming Status evaluation of the targeted spec. Not shown to the agent for mandatory hooks (research R3). |
| `Hook registration.description` | Informational text naming the repository-local Status evaluation and constitution v2.4.0. Not shown to the agent for mandatory hooks. |
| `Spec Kit configuration.installed` | `[]`. |
| `Spec Kit configuration.settings` | Unchanged: `auto_execute_hooks: true`. |
| `Spec Kit configuration.hooks` | Exactly one `Hook registration` per `Lifecycle event.name` and no other keys. |
| `Target spec.id` | The project-relative ID of the single spec that the triggering command resolved, or none. Never derived by the skill from `.specify/feature.json`, the branch, or the open file. |
| `Hook outcome.kind` | `evaluated`, which presents the spec 012 result lines, or `skipped` (no target spec). A failure is reported as in spec 012 and never stops the triggering command. |

## Event → target mapping

| Event | Target spec |
|---|---|
| `before_specify` | none → `skipped` |
| `before_constitution`, `after_constitution` | none → `skipped` |
| `after_specify` | the newly created spec |
| `before_`/`after_` clarify, plan, tasks, checklist, analyze, implement, converge | the spec the command resolved (its `FEATURE_DIR`) |

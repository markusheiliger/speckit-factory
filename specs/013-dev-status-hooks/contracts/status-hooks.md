# Contract: Status Hook Registration and Hook Invocation

## 1. Configuration (`.specify/extensions.yml`)

- `installed: []`.
- `settings` is unchanged.
- `hooks` contains exactly the events defined by `Lifecycle event.name` in
  [data-model.md](../data-model.md). Each event lists exactly one entry, with the field values
  defined for `Hook registration` there.
- No `factory` text appears anywhere in the file (FR-006).

## 2. Hook invocation (`.github/skills/dev-spec-status/SKILL.md`, new "Hook invocation" section)

The skill is in hook context when a native Spec Kit command emits
`EXECUTE_COMMAND: dev-spec-status` for one of its pre- or post-hooks.

| Situation | Behavior |
|---|---|
| Hook context, explicit IDs given | Evaluate those IDs, as in spec 012. |
| Hook context, no IDs, and the triggering command resolved one spec (`Target spec.id`) | Evaluate exactly that ID. |
| Hook context, no resolved spec (`before_specify`, constitution events, or none resolved) | Print `dev-spec-status: skipped (no spec in scope for <event>)` and evaluate nothing. |
| Not hook context, no IDs | Unchanged: show usage and stop (spec 012). |

- **Never** derive the target from `.specify/feature.json`, the branch, or the open file. The
  triggering command's own resolution (its `FEATURE_DIR` or explicit target) is the only source
  (FR-003, FR-004).
- **Results** use the spec 012 presentation, prefixed with the event, for example
  `after_implement: specs/013-dev-status-hooks — corrected: Draft → Completed [target] …`.
- **Failures** are reported once and not retried. Control always returns to the triggering
  command. A pre-hook failure never stops the command, and an after-hook failure never changes its
  outcome (FR-005).
- **Boundaries**: the skill stays evaluate-only. It registers no hooks and has no logic that
  depends on hooks being registered (FR-009).

## 3. Guidance

- **`AGENTS.md`**, "Spec Status evaluation" section, must state:
  - every native command evaluates its targeted spec through this hook;
  - events with no spec skip;
  - Status moves `Draft` → `Completed`, with `Ready` only through FR-004a;
  - an author-set pre-implementation `Ready` is demoted;
  - on-demand use continues;
  - the scope is constitution v2.4.0.
- **`SKILL.md`**, "Status without evidence" section: replace "Evaluate such a spec before
  implementation only when that demotion is intended" with the v2.4.0 wording ("Status hooks run
  on pre-implementation events, so an author-set Ready is demoted").

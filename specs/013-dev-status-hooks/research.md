# Research: Development Status Hooks

Spec Kit claims were checked at release **v1.4.8**, the repository baseline in
`.specify/init-options.json`.

## R1. Lifecycle events to register

**Decision**: Register the 18 events checked by the command skills generated in this
repository: `before_`/`after_` × `constitution`, `specify`, `clarify`, `plan`, `tasks`,
`checklist`, `analyze`, `implement`, `converge`.

**Rationale**: Each generated `.github/skills/speckit-*/SKILL.md` reads `hooks.before_<cmd>` and
`hooks.after_<cmd>` from `.specify/extensions.yml`. No other events are checked here. The
structural test derives the expected set from those skills, so a future Spec Kit upgrade that adds
a command surfaces as a missing registration instead of a silent gap.

**Alternatives considered**: A hard-coded list (drifts on upgrade); `after_*` only (rejected by
the user and constitution v2.4.0's on-all decision).

## R2. Registration shape and invocation rendering

**Decision**: One entry per event:

```yaml
- extension: dev
  command: dev-spec-status
  enabled: true
  optional: false
  priority: 10
  prompt: Evaluate the Status of the spec this command targets.
  description: Repository-local Status evaluation (constitution v2.4.0)
```

with `installed: []` and the `settings` block unchanged.

**Rationale**:
- `HookExecutor.get_hooks_for_event` filters only on `enabled` and does not check `installed` or
  the extension registry
  ([`__init__.py#L6273`](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L6273)).
- A command not starting with `speckit.` renders as `/{command_id}` in `_render_hook_invocation`
  ([#L5928](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L5928)),
  so `dev-spec-status` invokes the existing skill. The generated skills' dot-to-hyphen rule leaves
  it unchanged.
- `priority: 10` equals `DEFAULT_HOOK_PRIORITY`.
- `condition` is omitted, because the generated skills skip hooks with a non-empty condition.

**Alternatives considered**: `optional: true` (only printed as a suggestion, never executed,
failing FR-002); a `condition` (skipped by the generated skills).

## R3. Where target resolution and skip logic live

**Decision**: Add a "Hook invocation" section to `.github/skills/dev-spec-status/SKILL.md`. When
the skill is invoked as a hook (via `EXECUTE_COMMAND: dev-spec-status` from a native command) and
has no explicit IDs, it evaluates the single spec that the triggering command resolved as its
subject. If the command has no resolved spec, the skill reports `skipped` and evaluates nothing.
The `prompt` and `description` fields stay for readers of the configuration.

**Rationale**: For mandatory hooks, the generated command skills emit only `Executing:
/{command}` and `EXECUTE_COMMAND: {command}` (see the "Mandatory Post-Execution Hooks" sections
in `.github/skills/speckit-*/SKILL.md`, generated from Spec Kit v1.4.8 templates). The hook's
`prompt` and `description` are not shown, so instructions placed there never reach the agent.

- The triggering command's subject is its own resolved `FEATURE_DIR`, from its prerequisite or
  setup script, or from an explicit target the user passed. That is the command's resolution, not
  a guess by the skill (spec FR-003, FR-004).
- Outside a hook, the spec 012 behavior is unchanged: no IDs means usage and stop.

**Alternatives considered**: Encoding the target in `prompt` (not displayed for mandatory hooks);
having the skill read `.specify/feature.json` (forbidden by spec 012 FR-006 and spec 013 FR-004,
and wrong when a command explicitly targets another spec).

## R4. Events with no spec in scope

**Decision**: Skip on `before_specify` (the spec does not exist yet), on `before_constitution` and
`after_constitution` (not about a spec), and on any event where the triggering command resolved no
single spec. `after_specify` evaluates the newly created spec.

**Rationale**: This matches spec US2 and constitution v2.4.0. A skip is reported in one line, so
it stays visible without being noisy.

## R5. Failure isolation

**Decision**: In hook context the skill reports failures and returns control. It never asks the
triggering command to stop or retry.

**Rationale**:
- Mandatory pre-hooks say "Wait for the result of the hook command before proceeding", so the
  command continues once the skill returns.
- After-hooks run after the command's own work, so a reported evaluation failure does not change
  that outcome (FR-005).
- The evaluator's guarded writes leave a spec untouched on failure (spec 011).

## R6. Survival across Spec Kit operations

**Decision**: Keep the entries under their own extension ID, `dev`.

**Rationale**: Spec Kit's writes to `extensions.yml` purge or restore only entries for the
extension being changed:
- `register_hooks` (around #L6146–6228) and `unregister_hooks`
  ([#L6234](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L6234))
  filter on `extension == manifest.id` or the given ID.
- A failed install rollback filters on `extension_id`
  ([`_command_update_transaction.py#L857`](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/_command_update_transaction.py#L857)).

**Unverified**: Whether `specify integration upgrade` rewrites `extensions.yml`. The quickstart
includes a re-check after any upgrade.

## R7. Structural test changes

**Decision**: Replace the `hooks: {}` assertions in `ExtensionsConfigTests` with exact-match
checks:
- the hook keys equal the event set derived from the generated skills (R1);
- each event has exactly one entry with `extension: dev`, `command: dev-spec-status`,
  `enabled: true`, `optional: false`, and no non-empty `condition`;
- `installed == []`;
- `settings` is unchanged;
- the configuration contains no `factory` text.

Also update `SkillContractTests` and `AgentGuidanceTests` for the new hook and guidance wording.

**Rationale**: FR-007 requires each violation class to fail. Deriving the event set keeps the test
honest across upgrades.

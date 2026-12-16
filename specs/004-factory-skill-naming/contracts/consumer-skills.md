# Contract: Factory Skills in Consumer Projects

**Status**: The new skill names were verified in a disposable project. Native install and upgrade
have documented preconditions; Spec Kit does not automatically enforce them. See
[research.md](../research.md).

## Invocation

| Registered command ID | Only public chat invocation | Preserved behavior |
|---|---|---|
| `speckit.factory.graduate` | `/speckit-factory-graduate` | Existing confirmations and graduation workflow. The workflow is bundled with its generated skill, not separately installed. |
| `speckit.factory.timestamp` | `/speckit-factory-timestamp` | UTC prefix for automatic timestamp-based paths. Native `/speckit-specify` still invokes Timestamp through `before_specify`. Explicit, sequential and default directory choices are unchanged. |

The installed extension has ID `factory` and display name `Spec Kit Factory`. Every Factory
command appears once as `speckit-factory-<command>` in the supported Copilot skills layout.
No alternate Factory invocation is registered under the doubled-prefix names.

## One-time development reinstall

- Check both target names before removing the old `speckit-factory` copy. If either is occupied,
  identify the conflicting name and stop with the old skills, hook and unrelated content intact.
- If both are clear and removal will preserve user-owned content, remove the old ID using Spec Kit
  and add `factory` from `src/factory/` with `--dev`. After success only the new Factory names
  invoke Factory. The guide maps existing saved references to the new names.
- This is a documented dev-only operation, not an automatic migration.

## Install and upgrade

- Factory uses native Spec Kit URL add for fresh install and URL force-add for same-ID upgrade
  of `factory`. Use a trusted versioned package and verify its ID before invoking either operation.
- Before installation, check both skill names. Before upgrade, also verify that the affected
  output and extension files belong to Factory and contain no user edits, additions, or custom
  settings that the operation would erase or reset. Record and back up the previous package,
  configuration, and outputs before an upgrade. If the check finds a conflict or cannot establish
  ownership or preservation, do not invoke the native command.
- Installation and cleanup leave built-in, third-party and user-owned content intact, including
  user-added files in old generated skill directories. No new integrations or layouts are supported.
- Native add can report success after skipping a skill, and force-add is not transactional.
  Verify the intended ID and version, both skills and their resources, and the Timestamp hook.
  Stop and use the backup to recover if an upgrade is incomplete. Do not treat exit status alone
  as proof of success.

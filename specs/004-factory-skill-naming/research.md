# Research: Spec Kit Factory Skill Naming

**Date**: 2026-12-16 | **Feature**: [spec.md](spec.md)

## Public skill name and hook dispatch

**Decision**: Rename the extension to `factory` under constitution v2.0.0. Keep the display name
`Spec Kit Factory`. Register `speckit.factory.graduate` and `speckit.factory.timestamp` and let
Spec Kit derive the public names. Do not register doubled-prefix aliases.

**Rationale**: The old namespace produced `speckit-speckit-factory-*` because the
[registrar derives names from command IDs](https://github.com/github/spec-kit/blob/v1.5.1/src/specify_cli/extensions/__init__.py#L1405-L1411).
With the renamed manifest and Graduate path in a disposable package, native add on Spec Kit
1.4.8 installed exactly `speckit-factory-graduate` and `speckit-factory-timestamp`, copied
`workflows/graduate.yml` into the Graduate skill folder, and registered `before_specify` for
`speckit.factory.timestamp`. No live Copilot invocation was exercised. The
[Specify template](https://github.com/github/spec-kit/blob/v1.5.1/templates/commands/specify.md#L27-L57)
also derives hook invocation from the command ID, so no separate naming mechanism is needed.

**Alternatives considered**:

- Keep extension ID `speckit-factory` and change only the command namespace: native
  [namespace validation](https://github.com/github/spec-kit/blob/v1.5.1/src/specify_cli/extensions/__init__.py#L1177-L1191)
  rejects that mismatch.
- Use an alias or source frontmatter: Copilot's
  [supplemental skills do not render aliases](https://github.com/github/spec-kit/blob/v1.5.1/tests/test_extension_skills.py#L1985-L1997)
  and source frontmatter does not control the generated name.
- Rename generated folders after install: not a supported registration mechanism, and it would
  leave hook dispatch, resource lookup and ownership-aware upgrade behavior unproven.

## Legacy development reinstall

**Decision**: Document one remove-and-add operation for the only old-ID deployment, a local
`--dev` copy. Before removing it, check both names and confirm old generated paths contain
no user-owned content that native removal would delete. If either name is taken or cleanup
cannot be confirmed safe, stop before invoking removal. Verify the old ID was actually removed
before adding the new source; do not rely on exit status alone.

**Rationale**: The ID change is a different extension to Spec Kit and does not require automatic
cross-ID migration. On cleanup, an extension-level ownership marker can authorize removal of a
[whole skill directory](https://github.com/github/spec-kit/blob/v1.5.1/src/specify_cli/extensions/__init__.py#L2273-L2336);
it does not establish that all files inside are extension-owned.

**Alternatives considered**: Do not add a migration workflow or install the two IDs side by
side. Neither is needed for the single dev copy, and both risk duplicate skills or hooks.

## Supported native release operations

**Decision**: Keep native Spec Kit commands. Use direct URL add for fresh installs and checked
URL add with `--force` for same-ID upgrades. The maintainer removed automatic rejection as a
release dependency; retain documented checks, file protection and post-operation verification.

**Rationale**: With the renamed package, two separate Spec Kit 1.4.8 probes occupied the
Graduate or Timestamp destination before native `extension add --dev`. Both commands exited
successfully, kept the occupying file unchanged, installed the other Factory skill, and
registered the Timestamp hook, even when the Timestamp skill was skipped. The
[registrar skips existing destinations](https://github.com/github/spec-kit/blob/v1.5.1/src/specify_cli/extensions/__init__.py#L1671-L1703),
and [command preflight](https://github.com/github/spec-kit/blob/v1.5.1/src/specify_cli/extensions/__init__.py#L1252-L1284)
does not check arbitrary skill directories. Native
[transactional update](https://github.com/github/spec-kit/blob/v1.5.1/src/specify_cli/extensions/_command_update_transaction.py#L578-L587)
can restore state on install errors, but a skipped skill is not an error. Factory's direct
release-URL installation is not a catalog update. Native
[force-add removes the previous version first](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L2665-L2684)
and [recreates extension state](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3261-L3316);
it must not run against user-edited generated output or customized state that it would reset.
The [add confirmation can be cancelled with a successful exit code](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/command_add.py#L98-L120).
The probes did not exercise a same-ID URL upgrade; the quickstart includes it as a release check.

**Alternatives considered**:

- Treat native success as Factory success: rejected. Check both skills, the active version and
  the Timestamp hook after installation. Stop on missing outputs and recover from the backup
  rather than assuming a rollback.
- Use catalog update: Factory publishes direct ZIPs, not an update catalog. This would add a
  distribution path and would not make native skipped destinations into an error.
- Require a Factory preflight wrapper: would change the supported install interface and require
  tracking ownership of generated and user-edited files. It could not enforce the same policy
  for callers using native commands directly. The maintainer chose to keep native commands.

**Preconditions**: Inspect both target names and all Factory output that will be replaced; an
ownership marker alone is not proof that its contents are unmodified. Use a trusted versioned ZIP
and record and back up the prior package, files, hook and settings before same-ID upgrade. Stop
if a name is taken, ownership is uncertain, or an upgrade would reset a custom hook or overwrite
user-owned content. Do not make concurrent project changes during the operation.

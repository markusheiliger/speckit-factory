# Contract: Factory Upgrade and Evidence Migration

## Supported entry point

Use the upgrade script from the verified **target** Factory package (extract a copy from
the versioned release ZIP, or use the target development source). Existing installations
may predate the script. From the consumer project root, after the Factory upgrade guide's
ownership, configuration, and backup checks, run one command:

```text
python <target-package>/scripts/upgrade.py --from <verified-release-url> --expected-version <version> --priority <existing-priority>
```

For development, use `--dev <target-factory-source-directory>` in place of `--from`.
Use an explicit expected version (including the manifest's `0.0.0` placeholder for a source
install). For a same-version development refresh, compare the installed migration-capable files
with the intended source, not just the version. This is Factory's supported upgrade
procedure, not a new native Spec Kit update hook. Direct use of `specify extension add`
or `specify extension update` alone does not run Factory migration on the checked v1.4.8
baseline. A fresh install with no prior Factory evidence needs no migration.

The script delegates the install to Spec Kit's native force-add with the supplied priority.
It must not invoke a shell with interpolated arguments or implement its own downloader,
archive extraction, or target installer. Before conversion, require all of:

1. Verify the installed extension identity, version, enabled state, Status declaration,
   and migration-capable helper against the intended package.
2. Read the default integration with `specify integration status --json`. Require a
   consistent, unambiguous selection and a validated readback for its layout. Cover Copilot
   skills (`.github/skills/speckit-factory-status/SKILL.md`) and the generic integration
   using its configured command directory and command or skills layout. Inspect the actual
   invocation and compare its effective content with the verified target rendering for
   that layout, including the installed helper route. A path, owner marker, or declaration
   alone does not establish that the invocation is current.
3. Parse the actual `.specify/extensions.yml` and verify all nine expected Status routes
   (Plan and Tasks pre-hooks plus seven lifecycle after-hooks) are enabled, mandatory,
   unconditional and target `speckit.factory.status`, with no conflicting Factory routes.
   Verify that the corresponding active core commands carry the hook handoff for those
   events. Preserve supported user configuration rather than silently accepting a reset.

This is a read-only check of the installed project, not proof that an agent will discover
or execute the invocation. Other integrations are eligible only if their layout has a
validated readback. For an unsupported or unverifiable layout, report what could not be
verified and preserve all evidence; neither manual confirmation nor a successful native
exit substitutes for readback. See [R8](../research.md#r8-verify-effective-registration-before-conversion-analysis-u1)
for the Spec Kit v1.4.8 evidence and limitations.

A zero exit code, manifest declaration, or existing helper file alone is insufficient.
Treat cancellation, failure, missing or stale registrations, or an unverified result as
an unsuccessful upgrade; stop before writing any v2 evidence and do not replay force-add
blindly. The same readback is required when the target package already appears installed.

## Conversion and recovery

- The upgrade uses the same configured discovery scope as revalidation. It never writes
  specs, selected-feature state, or plan/tasks outputs. It does not stage, commit, or push.
- It verifies candidate legacy records against their original feature binding and complete
  evidence before publishing trackable v2 records. Keep legacy records intact. A valid v2
  record is never replaced by migration; a damaged destination is an explicit conflict.
- Report each affected artifact as `migrated`, `already_migrated`, `unverifiable`, or `error`.
  A feature without legacy evidence needs no recovery unless the user expects a verified
  baseline. Report legacy entries that cannot be bound to this checkout without guessing
  their feature identity. Unverifiable evidence is not an install failure; explain whether
  to upgrade in the original checkout or rerun verified authoring. An operational failure
  makes the upgrade incomplete, even if the package is installed and some records were written.
- To retry an incomplete conversion, use the same upgrade procedure. When the exact intended
  package and effective registrations are verifiable, resume conversion without reinstalling.
  If native install is incomplete or cannot be verified, stop and follow the existing
  backup/recovery instructions before retrying. Do not remove legacy or working v2 records
  to force a retry.
- The maintainer reviews and commits the converted v2 evidence separately. The command
  does not add project ignore exceptions or modify user configuration.

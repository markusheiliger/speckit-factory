# Install, upgrade and remove Factory

Back to the [help overview](README.md). Check the [prerequisites](README.md#prerequisites) first.
Install Factory directly from a release ZIP, not from a catalog.

## Fresh install

1. Run `specify extension list --json`. If `factory` is already installed,
   [upgrade](#upgrade-an-existing-factory-install) instead. For an old `speckit-factory` dev copy,
   use the [one-time dev reinstall](#replace-an-old-dev-install).
2. In Copilot, check the visible skill names and project destinations:
   `.github/skills/speckit-factory-graduate`, `.github/skills/speckit-factory-timestamp`,
   `.github/skills/speckit-factory-status` and `.github/skills/speckit-factory-prepare`. Check for
   files as well as directories, including hidden entries. Look for leftovers under
   `.specify/extensions/factory/` and Factory hook entries in `.specify/extensions.yml`. If a name
   is taken, a destination is occupied, or you cannot verify that the install would preserve
   existing content, stop. Resolve the conflict with its owner or use another project. Do not
   remove or overwrite another skill.
3. Use a trusted, versioned `speckit-factory.zip`. Inspect its `extension.yml` for ID `factory`
   and a version that matches the release tag. Keep the project unchanged while installing.
   Replace `vX.Y.Z` with the chosen tag:

```sh
release_url="https://github.com/markusheiliger/speckit-factory/releases/download/vX.Y.Z/speckit-factory.zip"
specify extension add --from "$release_url"
specify extension list --json
```

Then [verify the result](#verify-the-result).

## Upgrade an existing `factory` install

Inspect the same names and destinations as for a fresh install, plus the four retired
`speckit-factory-status-*` skills. Compare the affected Factory outputs and extension
configuration to a known-clean installation of the prior package; a Factory ownership marker
does not establish that the files inside are unmodified. Stop if the upgrade would overwrite a
separate skill, user-added or edited files, or customized configuration or hook state, or if you
cannot establish what it will replace.

Record the prior version, priority and settings from `specify extension list --json` and the
extension configuration. Back up the prior package, affected files, registry, configuration and
hooks. Extract a verified, versioned target package and run its upgrade helper from the project
root. The helper uses native force-add, verifies the resulting package and Status routes before
migrating [readiness evidence](scenarios/readiness-evidence.md), and keeps v1 records:

```sh
python /path/to/target-package/scripts/upgrade.py \
  --from "$release_url" --expected-version "X.Y.Z" --priority "$prior_priority"
```

For a development refresh from a checkout, pass `--dev /absolute/path/to/target-package/src/factory`
instead of `--from`, with the exact target manifest version (`0.0.0` for an unbuilt source
package). Native
`specify extension add` does not run Factory's migration by itself; this procedure follows the
[Spec Kit v1.4.8 extension CLI contract](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/cli.md#install-an-extension).

Spec Kit can skip a conflicting skill but still install other skills and hooks, and a cancelled
install can still report success. The helper therefore checks the effective integration and
hook setup in addition to the CLI result. If installation or readback is incomplete, it stops
before migration; recover from your backup before retrying. A migration-only failure can be
retried through the same helper. When the installed package already matches the target
byte-for-byte, a rerun skips the native install and repeats only readback and migration.
Readback supports the Copilot skills layout and the generic integration's command or skills
layout; any other integration stops as `incomplete` before conversion. Review and commit migrated
v2 records yourself; the helper does not stage or commit them.

After upgrading to a version that changes the Status command, see
[migrating from the former Status modes](commands/status.md#migrate-from-the-former-status-modes).
If you previously installed a checkout that reported version `0.3.0`, released versions are lower
until releases pass `0.3.0` again; reinstall to move to a dev or release package.

## Verify the result

- `specify extension list --json` lists `factory` as **Spec Kit Factory** with the intended
  version.
- Each skill appears once in Copilot, and all four generated `SKILL.md` files exist.
- Graduate's skill folder contains `workflows/graduate.yml`, `workflows/graduate.py` and
  `workflows/phase.py`. Prepare's
  skill folder contains `workflows/prepare.yml`, `workflows/prepare.py`,
  `github/workflows/speckit-sync.yml` and the folder `github/workflows/speckit-sync/`. Installing or
  upgrading does not write `.github/workflows/`; run [Prepare](commands/prepare.md) for that.
- `.specify/extensions/factory/workflows/` contains `sync.yml` and `sync.py`, which the
  [sync workflow](scenarios/sync-status-in-ci.md) uses in CI.
- `.specify/extensions.yml` has the enabled `before_specify` hook for `speckit.factory.timestamp`
  and ten Status hooks for `speckit.factory.status`: after Specify, Clarify, Plan, Tasks, Analyze,
  Implement and Converge, and before Plan, Tasks and Analyze.
- The retired skills `/speckit-factory-status-draft`, `/speckit-factory-status-analyze`,
  `/speckit-factory-status-implement` and `/speckit-factory-status-converge` are gone, and
  unrelated skills and user-owned files are unchanged.

A native install can skip a skill and still report success. If anything is missing, stop and
investigate before retrying.

## Development builds

Every change to Factory's `main` branch publishes a rolling development build. For a fresh
install, follow the same checks and use the
[dev ZIP](https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip):

```sh
specify extension add --from https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip
```

The `dev` release notes name the version and commit of the package. Use verified, versioned
release URLs for upgrades.

## Replace an old dev install

Only a legacy `speckit-factory` **`--dev`** copy needs this one-time reinstall; it is not a
release upgrade.

1. Check all four skill names and destinations as for a [fresh install](#fresh-install). Also
   check that `factory` is not already registered and has no leftovers. If a name is occupied or
   the install would replace existing content, stop before removing or adding anything and
   resolve the conflict with its owner.
2. Compare the old generated skill directories, extension files and configuration with a clean
   copy of the old dev installation. If removal would delete a user-added file, edit or custom
   configuration, or you cannot verify that removal is safe, stop and leave the old copy intact.
3. If both checks pass, remove the old copy, verify that its ID and generated entries are gone,
   then add the new source:

   ```sh
   specify extension remove speckit-factory
   specify extension list --json
   # Continue only after verifying removal.
   specify extension add --dev /absolute/path/to/speckit-factory/src/factory
   specify extension list --json
   ```

Then [verify the result](#verify-the-result) and confirm there are no old Factory entries or
duplicate hooks. The old invocations are not aliases; update saved references:

| Old invocation | Replacement |
|---|---|
| `/speckit-speckit-factory-graduate` | `/speckit-factory-graduate` |
| `/speckit-speckit-factory-timestamp` | `/speckit-factory-timestamp` |

## Remove Factory

```sh
specify extension remove factory
specify extension list --json
```

Spec Kit asks for confirmation and backs up the extension configuration by default; see the
[v1.4.8 remove options](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/cli.md#remove-an-extension).
Files that Factory wrote into your project are project content and are not part of the installed
extension: workflows installed by [Prepare](commands/prepare.md) under `.github/workflows/`, and
Factory's records under `.specify/factory/`. Review them and delete the ones you no longer need.

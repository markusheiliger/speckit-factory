# Spec Kit Factory

A custom [Spec Kit extension](https://github.com/github/spec-kit/blob/main/docs/extensions/developing.md)
with ID `factory`. In Copilot's skills layout, use [`/speckit-factory-graduate`](src/factory/README.md#graduate)
to prepare an existing specification for implementation,
[`/speckit-factory-status`](src/factory/README.md#check-and-correct-a-specs-status) to check and
correct the Status of selected or named specs, [`/speckit-factory-timestamp`](src/factory/README.md#timestamp) for UTC spec directory prefixes,
and [`/speckit-factory-prepare`](src/factory/README.md#prepare) to install and safely upgrade the
bundled GitHub Actions workflows.
Timestamp also runs automatically before native `/speckit-specify`; Graduate does not support layouts
without Copilot skills.

## Install in a Spec Kit project

Install [Spec Kit CLI](https://github.com/github/spec-kit#installation) 1.4.8 or later and initialize
the project with an integration. For the chat skills, select Copilot with
`--integration-options="--skills"`. Install directly from a release ZIP, not a catalog.

### Fresh install

1. Run `specify extension list --json`. If `factory` is already installed, use the upgrade steps
   below. For an old `speckit-factory` dev copy, use the
   [one-time dev reinstall](src/factory/README.md#replace-an-old-dev-install).
2. In Copilot, check the visible skill names and project destinations:
   `.github/skills/speckit-factory-graduate`, `.github/skills/speckit-factory-timestamp`,
   `.github/skills/speckit-factory-status`, and `.github/skills/speckit-factory-prepare`.
   Check for files as well as directories, including hidden entries. Look for leftovers under
   `.specify/extensions/factory/` and Factory hook entries in `.specify/extensions.yml`.
   If a name is taken, a destination is occupied, or you cannot verify that add would preserve
   existing content, stop before running it. Resolve the conflict with the owner or use another
   project. Do not remove or overwrite another skill.
3. Use a trusted, versioned `speckit-factory.zip`. Inspect its `extension.yml` for ID `factory`
   and the version that matches the release tag. Keep the project unchanged while running the
   install. Replace `vX.Y.Z` with the chosen tag:

```sh
release_url="https://github.com/markusheiliger/speckit-factory/releases/download/vX.Y.Z/speckit-factory.zip"
specify extension add --from "$release_url"
specify extension list --json
```

### Upgrade an existing `factory` install

Inspect the same names and destinations and the four retiring `speckit-factory-status-*`
skills. Compare the affected Factory outputs and extension configuration to a known-clean
installation of the prior package. A Factory
ownership marker does not establish that the files inside are unmodified. Stop before force-add
if it would overwrite a separate skill, user-added or edited files, or reset customized
configuration or hook state, or if you cannot establish what it will replace.

Record the prior version, priority and settings from `specify extension list --json` and the
extension configuration. Back up the prior package, affected files, registry, configuration and
hooks. Extract a verified, versioned target package and run its upgrade helper from the consumer
project root. The helper uses native force-add, verifies the resulting package and effective
Status routes before migration, and retains v1 records:

```sh
python /path/to/target-package/scripts/upgrade.py \
  --from "$release_url" --expected-version "X.Y.Z" --priority "$prior_priority"
```

For a development refresh, use `--dev /absolute/path/to/target-package/src/factory` instead of
`--from`. Pass the exact target manifest version (`0.0.0` for an unbuilt source package). This
procedure is based on the [Spec Kit v1.4.8 extension CLI contract](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/cli.md#install-an-extension);
native `extension add` itself does not run Factory's migration.

### Verify the result

Confirm `factory` is listed as **Spec Kit Factory** with the intended version. In the Copilot
skills layout, check that each skill appears once, all four generated `SKILL.md` files exist,
Graduate has `workflows/graduate.yml` under its skill directory, and Prepare has
`workflows/prepare.yml`, `workflows/prepare.py` and `github/workflows/speckit-sync.yml` under its
skill directory. Adding or upgrading the extension does not write `.github/workflows/`; run
`/speckit-factory-prepare` for that. Confirm `.specify/extensions.yml`
has the enabled `before_specify` hook for `speckit.factory.timestamp`. All seven Status
after-hooks and the Plan, Tasks, and Analyze pre-hooks should target `speckit.factory.status`, and the four
retired status skills should no longer be registered. Unrelated skills and user-owned files
should be unchanged. See [status migration and evidence limits](src/factory/README.md#spec-status-lifecycle).

Spec Kit can skip a conflicting skill but still install other skills and hooks. Cancellation can
also return success. The upgrade helper checks the effective integration invocation and core
hook handoffs in addition to the CLI result. If installation or readback is incomplete, it stops
before migration; recover from the backup before any retry. A migration-only failure can be
retried through the same helper after readback confirms the already-installed target. When the
installed package already matches the target byte-for-byte, a rerun skips native force-add and
repeats only readback and migration, so retries never reinstall blindly. Readback supports the
Copilot skills layout and the generic integration's command or skills layout; any other active
integration stops as `incomplete` before conversion. Review and
commit successfully migrated v2 records separately; the helper does not stage or commit them.

The readback verifies the rendered Status body and package version rather than comparing native
output byte-for-byte with `commands/status.md`: Spec Kit v1.4.8 wraps skills in generated
frontmatter, adds the Copilot skill heading, and resolves `{SCRIPT}` for the selected integration.
Generic command files instead carry the extension manager's `<!-- Extension: factory -->` and
`<!-- Config: .specify/extensions/factory/ -->` context note. The generic integration's commands
directory and skills layout are read from `integration_settings.generic.parsed_options` in
`.specify/integration.json`. These are observed v1.4.8 implementation details, not a broader
extension-format contract; see the
[command registrar](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/agents.py),
[extension manager](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py),
and [integration state](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/integration_state.py).
Factory's upgrade preflight parses only the required manifest and hook fields with the Python
standard library; it does not require PyYAML in the consumer runtime.

### Development builds

For a fresh install of the rolling build, follow the same checks and use the
[dev ZIP](https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip).
Use verified versioned release URLs for upgrades. For local development, after confirming the
destinations are clear, install from a checkout:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/factory
```

## Repository layout

- `src/factory/`: extension manifest, command templates, and extension documentation.
- `tests/`: extension, workflow and installation checks, including the test-only fixture dispatcher.
- `docs/`: development and release guidance.
- `.github/workflows/`: GitHub Actions automation.

See [`docs/README.md`](docs/README.md) for development and release instructions.

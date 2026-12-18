# Development and release

## Develop

See the [agent guidance](../AGENTS.md) for how to verify Spec Kit internals against upstream.

Add command templates to `src/factory/commands/` and register each one under `provides.commands` in `src/factory/extension.yml`. Use the `speckit.factory` command namespace. Hooks go under the top-level `hooks:` key and reference a registered command. Helper scripts live in `src/factory/scripts/` and are referenced from a command's `scripts` frontmatter, which Spec Kit rewrites to the installed location.

Use the [fresh install checks](../README.md#fresh-install) before adding the extension from a
local checkout in an initialized Spec Kit project:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/factory
specify extension list --json
```

For the legacy ID, follow the [one-time dev reinstall](../src/factory/README.md#replace-an-old-dev-install)
instead. The user-facing Copilot skills are `/speckit-factory-graduate`,
`/speckit-factory-timestamp`, `/speckit-factory-status`, and `/speckit-factory-prepare`. Verify that the four former
status skills are absent after a [safe refresh](../README.md#upgrade-an-existing-factory-install).

## Spec status lifecycle

The Factory extension maintains the canonical `**Status**` field in each existing feature
`spec.md`; it does not modify Spec Kit core or install a preset. After successful Specify,
Clarify, Plan, or Tasks commands the spec is Draft. Standalone Analyze sets Ready when it reports
no critical findings and at least one task remains open. Graduate stays Draft for intermediate
high or critical findings and sets Ready only after its successful final ready result with open
tasks. Successful implementation sets Completed only when every task is checked; successful
convergence returns the spec to Ready only when it appends tasks.

Hooks are surfaced for the agent to execute after the native command; the Spec Kit CLI does not
run them or provide structured command results. Each hook reports `updated`,
`already_matching`, or `skipped` with a reason. If the agent omits a mandatory hook, the native
command may still succeed while Status remains stale; check that the hook ran before relying on
the field. All seven lifecycle hooks and Graduate's finalization use `speckit.factory.status`.
The Plan and Tasks pre-hooks call it to open evidence attempts. Verify no per-hook status
skills remain. A bare `/speckit-factory-status` checks the selected feature and can correct
an invalid Ready status. To check a batch, supply exact project-relative feature IDs.
Evidence is portable; if the agent cannot verify a matching generation attempt, don't
infer freshness or block a valid lifecycle transition.

For self-host validation, install the same extension source in this checkout after checking for
conflicts, then verify the `factory` extension and its registered commands and hooks:

```sh
specify extension list --json
specify extension add --dev /absolute/path/to/speckit-factory/src/factory
specify extension list --json
```

The `--dev` install copies files, so refresh it safely after changing `src/factory/`. Presets
customize templates; lifecycle behavior belongs to the Factory extension and is not maintained
in a separate preset. Consumer installation uses the same extension source or its released
package.

Run the checks from the repository root. The workflow tests need PyYAML and the Spec Kit CLI (`specify` 1.4.8 or later) on PATH, and the release script tests need `bash`, `zip` and `unzip`. Without these tools the tests are skipped, and a skip does not count as passing:

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests
```

The freshness and readiness compatibility baseline is Spec Kit v1.4.8. The
[Status command](../src/factory/README.md#check-and-correct-a-specs-status) is the
only supported entry point for targeted validation; the former direct runner and
structured result contract are retired. For evidence migration, use the target package's
`scripts/upgrade.py`; native extension
installation by itself does not invoke Factory conversion in v1.4.8. See the tagged
[extension CLI contract](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/cli.md#install-an-extension)
and the [targeted consumer guide](../specs/010-simplify-factory-status/quickstart.md)
for Windows/Linux validation steps. The [009 matrix](../specs/009-portable-readiness-revalidation/quickstart.md)
records the earlier evidence migration and portability checks.

The workflow tests run a copy of `workflows/graduate.yml` with each phase launch replaced by
`tests/graduate_dispatch.py`. They prove workflow control flow only. The launcher tests
separately cover the JSONL outcome boundary; live Copilot behavior must still be verified in
a separate consumer project.

`tests/test_prepare.py` runs the Prepare helper in disposable projects, including injected
interruptions through the test-only `PREPARE_TEST_FAULT` variable, and runs the shipped
`workflows/prepare.yml` with the real Spec Kit CLI. None of these tests need Copilot.

## Release

The release workflow (`.github/workflows/release.yml`) publishes two kinds of packages, both named `speckit-factory.zip` and containing the contents of `src/factory/` plus the root license.

### Versions

Versions come from `v` tags, not from a file. `src/factory/extension.yml` always carries the placeholder version `0.0.0`; every package build replaces it with the computed version, and the build fails if the placeholder is missing. A dev build's version is the newest `v` tag reachable from the built commit plus the number of commits since it: three commits after `v0.1.0` give `0.1.3`. Every commit counts, so pushing several commits at once skips numbers. Commit messages never change the version.

The history starts at the bootstrap tag `v0.0.0`, which a maintainer creates once on `main` before the first dev build. If no `v` tag is reachable, builds fail and ask for it. Projects that installed an earlier checkout reporting `0.3.0` see lower versions until releases pass `0.3.0` again; reinstall the extension to pick up a dev or release package.

To start a new major version, tag the head of `main` by hand (for example, `git tag v1.0.0 && git push origin v1.0.0`). Later dev builds are `1.0.n`, and the next promotion releases `1.1.0`.

### Dev packages

Every push to `main` runs the test suite and, if it passes, replaces the package of the rolling `dev` pre-release. `dev` is never marked as the latest release. After the [fresh install checks](../README.md#fresh-install), install the newest dev package with:

```sh
specify extension add --from https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip
```

The `dev` release notes name the version and commit of the package. A dev build publishes nothing, and says why in its run summary, when its commit already carries a `v` tag or is no longer the head of `main`, so `dev` never moves to an older build. When several pushes arrive close together, GitHub cancels the superseded pending runs and the newest run publishes. Pushes to other branches build nothing.

There is no manual trigger. To retry a failed dev build, use *Re-run jobs* on its run or push a new commit.

### Releasing

To release, open the `dev` pre-release on the releases page, clear *Set as a pre-release*, and save. The workflow then:

1. checks that `dev` still holds the package of the promoted commit (if a dev build was in progress, promote again after it finishes);
2. runs the test suite and packages that commit as the next minor version, `major.(minor+1).0` of its dev version (for example, dev build `0.1.3` releases `0.2.0`);
3. creates tag and release `v` followed by that version on the promoted commit, marked as the latest release;
4. always turns `dev` back into a pre-release, whether or not the release succeeded.

Nothing is committed to `main`; the next dev build counts from the new tag (`0.2.1` onward). A release fails without tagging or publishing anything if the target version already exists, if the promoted commit already carries a `v` tag, or if the packaged manifest version does not match the tag. Publishing any other release by hand does not produce a package. Each run's summary names the kind of package, its version, its commit and where to get it, or the reason for a failure.

For a versioned release, follow the [native install and upgrade procedures](../README.md#install-in-a-spec-kit-project).
Verify the version, generated skills, Timestamp hook, and lifecycle hooks before treating an
operation as successful.

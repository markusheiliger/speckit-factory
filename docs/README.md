# Development and release

## Develop

See the [agent guidance](../AGENTS.md) for how to verify Spec Kit internals against upstream.

Add command templates to `src/speckit-factory/commands/` and register each one under `provides.commands` in `src/speckit-factory/extension.yml`. Keep command names in the `speckit.speckit-factory.*` namespace. Hooks go under the top-level `hooks:` key and reference a registered command. Helper scripts live in `src/speckit-factory/scripts/` and are referenced from a command's `scripts` frontmatter, which Spec Kit rewrites to the installed location.

Install the extension from a local checkout in an initialized Spec Kit project:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/speckit-factory
specify extension list
```

Run the checks from the repository root. The workflow tests need PyYAML and the Spec Kit CLI (`specify` 1.4.8 or later) on PATH, and the release script tests need `bash`, `zip` and `unzip`. Without these tools the tests are skipped, and a skip does not count as passing:

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests
```

The workflow tests run a copy of `workflows/graduate.yml` in which each Copilot command is replaced by the fixture dispatcher `tests/graduate_dispatch.py`. They prove workflow control flow only; Copilot behavior must still be verified in a separate consumer project.

## Release

The release workflow (`.github/workflows/release.yml`) publishes two kinds of packages, both named `speckit-factory.zip` and containing `src/speckit-factory/` plus the root license.

### Versions

Versions come from `v` tags, not from a file. `src/speckit-factory/extension.yml` always carries the placeholder version `0.0.0`; every package build replaces it with the computed version, and the build fails if the placeholder is missing. A dev build's version is the newest `v` tag reachable from the built commit plus the number of commits since it: three commits after `v0.1.0` give `0.1.3`. Every commit counts, so pushing several commits at once skips numbers. Commit messages never change the version.

The history starts at the bootstrap tag `v0.0.0`, which a maintainer creates once on `main` before the first dev build. If no `v` tag is reachable, builds fail and ask for it. Projects that installed an earlier checkout reporting `0.3.0` see lower versions until releases pass `0.3.0` again; reinstall the extension to pick up a dev or release package.

To start a new major version, tag the head of `main` by hand (for example, `git tag v1.0.0 && git push origin v1.0.0`). Later dev builds are `1.0.n`, and the next promotion releases `1.1.0`.

### Dev packages

Every push to `main` runs the test suite and, if it passes, replaces the package of the rolling `dev` pre-release. `dev` is never marked as the latest release. Install the newest dev package with:

```sh
specify extension add speckit-factory --from https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip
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

Install a published release from a Spec Kit project with:

```sh
specify extension add speckit-factory --from https://github.com/markusheiliger/speckit-factory/releases/download/v0.1.0/speckit-factory.zip
```

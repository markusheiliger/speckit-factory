# Contributing to Spec Kit Factory

This guide covers developing, testing and releasing Factory. For using Factory in a Spec Kit
project, see the [user help](docs/README.md). Coding agents also follow the
[agent guidance](AGENTS.md), including how to verify Spec Kit internals against upstream.

## Repository layout

- `src/factory/`: the installable extension (manifest, commands, workflows, scripts and the
  package entry page). It is the only distributed content.
- `docs/`: the user help, published from the repository.
- `tests/`: extension, workflow and installation checks, including the test-only fixture
  dispatcher.
- `specs/`: this repository's Spec Kit specifications.
- `.specify/`: this repository's Spec Kit configuration and
  [constitution](.specify/memory/constitution.md).
- `.github/`: release automation and repository-local development skills.

## How this repository is developed

Factory is developed with plain Spec Kit. The constitution's Development Workflow and Quality
Gates section is binding; in short:

- Don't install Factory into this repository or run its commands or hooks here. Validate Factory
  only in separate consumer or disposable test projects.
- The one exception is Status evaluation: the repository-local `dev-spec-status` skill runs
  `src/factory/scripts/status.py evaluate` from source to keep the `Status` of this repository's
  specs current. See the [agent guidance](AGENTS.md#spec-status-evaluation).
- Every spec's plan assesses its documentation impact, and its tasks update each affected file.
  The constitution's Documentation Structure section defines where each kind of documentation
  lives.

## Add a command

Add command templates to `src/factory/commands/` and register each one under
`provides.commands` in `src/factory/extension.yml`. Use the `speckit.factory` command namespace.
Hooks go under the top-level `hooks:` key and reference a registered command. Helper scripts live
in `src/factory/scripts/` and are referenced from a command's `scripts` frontmatter, which Spec
Kit rewrites to the installed location. Resources a command needs at run time, such as a bundled
workflow, are listed under that command's `resources`.

Add a help page for each new user-facing command under `docs/commands/`, and a Mermaid flowchart
for each new bundled Spec Kit workflow, then link them from the [help entry page](docs/README.md).

## Validate in a consumer project

Create a disposable, initialized Spec Kit project, follow the
[fresh install checks](docs/install.md#fresh-install), and install the extension from your
checkout:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/factory
specify extension list --json
```

The `--dev` install copies files, so refresh it after changing `src/factory/`. To replace an old
`speckit-factory` dev copy, use the [one-time dev reinstall](docs/install.md#replace-an-old-dev-install).
Changes that affect installation, runtime behavior or file handling must be validated on Windows
and Linux (WSL2 is acceptable) and the results recorded.

The freshness and readiness compatibility baseline is Spec Kit v1.4.8. The
[targeted consumer guide](specs/010-simplify-factory-status/quickstart.md) has Windows and Linux
validation steps; the [009 matrix](specs/009-portable-readiness-revalidation/quickstart.md)
records the earlier evidence migration and portability checks.

## Run the tests

Run the checks from the repository root. The workflow tests need PyYAML and the Spec Kit CLI
(`specify` 1.4.8 or later) on PATH, and the release script tests need `bash`, `zip` and `unzip`.
Without these tools the tests are skipped, and a skip does not count as passing:

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests
```

To run one module, add `-p test_<name>.py`.

Graduate's tests come in three layers, none of which need Copilot:

- `tests/test_graduate_controller.py` calls the controller `workflows/graduate.py` directly: every
  transition, outcome validation rule, answer check, consent rule, lease and failure path, with an
  injected OS identity and clock.
- `tests/test_graduate_workflow.py` runs the shipped `workflows/graduate.yml` with the real Spec Kit
  CLI in a disposable project. `tests/graduate_harness.py` replaces only the phase step with
  `tests/graduate_dispatch.py`, which returns scripted phase outcomes, and drives the
  ask-and-run loop the command performs.
- `tests/test_graduate_phase.py` covers the phase launcher's request file and JSONL outcome
  boundary.

Live Copilot behavior must still be verified in a consumer project.

`tests/test_prepare.py` runs the Prepare helper in disposable projects, including workflow units (a
workflow and its same-named folder installed, upgraded or kept together) and injected interruptions
through the test-only `PREPARE_TEST_FAULT` variable, and runs the shipped `workflows/prepare.yml`
with the real Spec Kit CLI. None of these tests need Copilot.

The sync workflow has two test modules, neither of which needs Copilot:

- `tests/test_sync.py` runs `workflows/sync.py` and the Spec Kit workflow `workflows/sync.yml` with
  the real Spec Kit CLI in disposable projects, with the stand-in Copilot CLI
  `tests/fake_copilot.py`. It is skipped without `specify`.
- `tests/test_sync_workflow.py` checks the bundled GitHub workflow
  `github/workflows/speckit-sync.yml` statically and runs its helpers in
  `github/workflows/speckit-sync/` directly with the current interpreter, with stub `gh` and
  `specify` commands, in temporary git repositories and against a local bare remote. It needs no
  shell.

Helpers bundled with a GitHub workflow (`src/factory/github/workflows/<name>/*.py`) use only the
Python standard library, never import each other (so no `__pycache__` folder reaches the bundle,
which Prepare would reject), and receive every value through the environment or fixed arguments.

## Release

The release workflow (`.github/workflows/release.yml`) publishes two kinds of packages, both
named `speckit-factory.zip` and containing the contents of `src/factory/` plus the root license.

### Versions

Versions come from `v` tags, not from a file. `src/factory/extension.yml` always carries the
placeholder version `0.0.0`; every package build replaces it with the computed version, and the
build fails if the placeholder is missing. A dev build's version is the newest `v` tag reachable
from the built commit plus the number of commits since it: three commits after `v0.1.0` give
`0.1.3`. Every commit counts, so pushing several commits at once skips numbers. Commit messages
never change the version.

The history starts at the bootstrap tag `v0.0.0`, which a maintainer creates once on `main`
before the first dev build. If no `v` tag is reachable, builds fail and ask for it.

To start a new major version, tag the head of `main` by hand (for example,
`git tag v1.0.0 && git push origin v1.0.0`). Later dev builds are `1.0.n`, and the next promotion
releases `1.1.0`.

### Dev packages

Every push to `main` runs the test suite and, if it passes, replaces the package of the rolling
`dev` pre-release. `dev` is never marked as the latest release. The `dev` release notes name the
version and commit of the package. Users install it as described in
[development builds](docs/install.md#development-builds).

A dev build publishes nothing, and says why in its run summary, when its commit already carries
a `v` tag or is no longer the head of `main`, so `dev` never moves to an older build. When several
pushes arrive close together, GitHub cancels the superseded pending runs and the newest run
publishes. Pushes to other branches build nothing.

There is no manual trigger. To retry a failed dev build, use *Re-run jobs* on its run or push a
new commit.

### Releasing

To release, open the `dev` pre-release on the releases page, clear *Set as a pre-release*, and
save. The workflow then:

1. checks that `dev` still holds the package of the promoted commit (if a dev build was in
   progress, promote again after it finishes);
2. runs the test suite and packages that commit as the next minor version,
   `major.(minor+1).0` of its dev version (for example, dev build `0.1.3` releases `0.2.0`);
3. creates tag and release `v` followed by that version on the promoted commit, marked as the
   latest release;
4. always turns `dev` back into a pre-release, whether or not the release succeeded.

Nothing is committed to `main`; the next dev build counts from the new tag (`0.2.1` onward). A
release fails without tagging or publishing anything if the target version already exists, if
the promoted commit already carries a `v` tag, or if the packaged manifest version does not match
the tag. Publishing any other release by hand does not produce a package. Each run's summary
names the kind of package, its version, its commit and where to get it, or the reason for a
failure.

After releasing, verify the published package in a consumer project with the
[install checks](docs/install.md#verify-the-result).

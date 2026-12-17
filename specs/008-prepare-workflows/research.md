# Research: Prepare Repository Workflows

## Local workflow and command resources

**Decision**: Register the command resources explicitly in `extension.yml`. Resolve the workflow relative to the installed `SKILL.md`, and run its absolute path from the consumer root with empty stdin. Keep Graduate-specific prerequisites in Graduate's launch checks, not in Prepare's runtime. Document the distinction between shell-workflow execution and command visibility in different integration layouts.

**Rationale**: Spec Kit v1.4.8 documents [preservation of resource paths in generated skills, and absence of resource copies in non-skill outputs](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/developing.md#L301-L350) and [local YAML execution](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/cli.md#L22-L69). The [tagged local runner](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/command_run.py#L25-L48) treats the current directory (or `SPECIFY_INIT_DIR`) as the project root and does not itself enforce the initialized-project prerequisite. Guard against a conflicting root override before launch. The [tagged test](https://github.com/github/spec-kit/blob/v1.4.8/tests/specify_cli/workflows/test_command_run.py#L1408-L1449) exercises a shell-only local run without an integration configuration. Do not infer universal command registration: availability depends on the active integration and skill rendering. Factory's extension-level Copilot declaration currently describes Graduate's dependency; update dependency messaging so it is not presented as a Prepare requirement, while preserving Graduate's explicit check.

**Alternatives considered**: A named workflow installed in `.specify/` breaks the source-of-truth requirement. Relying on Copilot or requiring it for shell execution adds no value. Claiming that every integration generates an equivalent skill contradicts the tagged resource contract.

## Runner, output, and validation

**Decision**: Use two shell steps. `apply` invokes the helper with the same Python environment lookup pattern as [Factory Graduate](../../src/factory/workflows/graduate.yml), using `SPECKIT_WORKFLOW_DIR`, with `output_format: json`. `validate` passes `steps.apply.output.stdout` as a data-only environment value to a validation-only invocation of the same helper. Do not interpolate report text into shell syntax. Report only a completed CLI run with matching completed state and completed validation.

**Rationale**: v1.4.8 documents [shell output and safe environment binding](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#L290-L318) and [run-state persistence](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/api.md#L248-L274). Tagged implementation shows [the source directory resolved by the engine](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/engine.py#L144-L148), [shell environment, process failure, and JSON decoding](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/shell/__init__.py#L112-L186), and [the stored `output` field](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/_execution.py#L778-L793). JSON decoding accepts values such as a list, so schema checks still need an explicit failure path. The [tagged CLI](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/_commands.py#L1098-L1105) can return zero for a paused run, so exit status alone is not proof of success.

**Alternatives considered**: Trusting parseable JSON would accept a wrong shape. Parsing in the launcher would not make the Spec Kit workflow fail. A second runtime script or a custom step type is unnecessary.

## Ownership and interrupted publication

**Decision**: Store hashes in a versioned project manifest and persist at most one separate pending record. Publish missing files without replacing another file. For managed upgrades, recheck the expected fingerprint before replacement. Retain the staged file until ownership is committed so file identity, not merely a hash match, proves that an interrupted publication belongs to Prepare.

**Rationale**: Spec Kit v1.4.8's [integration manifest implementation](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/integrations/manifest.py#L351-L375) distinguishes recorded files from modified ones by content hash. Factory needs a distinct ownership store because its target workflows are not integration artifacts. A private staging anchor created alongside the destination supports `os.link` for no-clobber publication and for an upgrade replacement candidate; `os.replace` publishes the upgrade, and `os.path.samefile` ties the destination to the anchor on retry. The [Python filesystem API](https://docs.python.org/3/library/os.html#os.link) exposes hard links on Windows and POSIX. If the filesystem refuses links or replacement, stop with an actionable diagnostic instead of weakening guarantees. A repo-local OS-held lock prevents overlapping Prepare writers and is released on process exit; it cannot synchronize other tools.

**Alternatives considered**: Updating the manifest first falsely claims unwritten content. Updating it last without recovery can strand a successful install as untracked. Inferring ownership from a pending hash alone can claim an independently created file with identical bytes. Backing everything out as a batch would add write amplification and could undo deliberate user edits.

## Source location for GitHub Actions workflows

**Decision**: Store each consumer GitHub Actions definition as `src/factory/github/workflows/<name>.yml`. `src/factory/github/` mirrors the consumer's `.github/`: a source's path under `github/` is its destination path under `.github/`, and later features can add other GitHub artifacts beside `workflows/`. Prepare processes only `github/workflows/`. Register each file explicitly as a Prepare command resource. The helper reads sources from `github/workflows/`, a sibling of its own `workflows/` directory in the installed skill.

**Rationale**:

- In Spec Kit v1.4.8, generated skills [preserve resource paths relative to the extension root](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/developing.md#L320-L330), so a top-level resource directory arrives beside `workflows/`.
- The tagged template resolver treats [`.specify/extensions/<ext-id>/templates/`](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/presets/_resolver.py#L30-L38) as an extension template layer. Avoiding that directory prevents Prepare sources from becoming a Spec Kit template layer.
- `src/factory/workflows/` already contains Spec Kit workflows (`graduate.yml`, `prepare.yml`) and their helpers. A separate directory keeps two different YAML formats apart.
- GitHub runs only workflows in the repository-root `.github/workflows/`, so files under `src/factory/github/workflows/` never run in the Factory repository.
- The mirrored path gives a predictable source-to-destination mapping and matches the data model's identity rule.

**Alternatives considered**:

- `workflows/templates/`: literally next to `prepare.yml`, but it mixes GitHub Actions with Spec Kit workflows.
- Root `templates/`: reserved by the resolver.
- `src/factory/github-workflows/`: a flat name that leaves no shared place for other GitHub artifacts.
- `src/factory/.github/workflows/`: a hidden directory that is easily confused with Factory's own CI; the non-dotted `github/` mirrors the destination just as clearly.
- `.specify/` or a remote download: violates the skill-local source-of-truth and offline requirements.

## Release and placeholder

**Decision**: Package the single source at `github/workflows/speckit-sync.yml`, copied as a command resource. Use only `workflow_dispatch`, `permissions: {}`, and a trivial local placeholder step with no checkout, secrets, sync, deployment, or external actions.

**Rationale**: The [existing package builder](../../.github/scripts/package.sh) copies `src/factory/` recursively with the license and stamps the release version, so additional resource entries and regression checks are sufficient. GitHub documents [manual workflow dispatch](https://docs.github.com/actions/using-workflows/events-that-trigger-workflows#workflow_dispatch) and [empty permissions](https://docs.github.com/actions/writing-workflows/workflow-syntax-for-github-actions#permissions). Prepare only copies the definition; it does not dispatch the workflow.

**Alternatives considered**: Shipping Factory's own release automation would be unrelated and unsafe for consumers. Shipping production synchronization would exceed the clarified placeholder scope.

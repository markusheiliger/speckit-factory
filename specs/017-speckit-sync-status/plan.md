# Implementation Plan: Spec Kit sync keeps spec Status current

**Branch**: `017-speckit-sync-status` | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/017-speckit-sync-status/spec.md`

## Summary

The placeholder `speckit-sync.yml` becomes a three-job GitHub Actions workflow that keeps the Status
of changed specs current on the default branch:

- **`detect`** (read-only, plus `actions: read`):
  - Finds the affected specs: the IDs given to a manual start, or the specs changed since the last
    successful sync run.
  - Resolves the Spec Kit and Factory versions recorded in the project, and the install sources
    (templates with `{version}`, overridable by repository variables of the same name).
  - All of this runs in the bundled helpers `affected.py` and `versions.py`, before anything is
    installed. When no spec is affected, the run ends here.
- **`evaluate`** (read-only):
  - Checks the `COPILOT_GITHUB_TOKEN` secret.
  - Installs Copilot CLI, the recorded Spec Kit CLI and Factory. Factory is reinstalled from the
    committed extension files, or installed from the release source when they are missing.
  - Runs Factory's new `sync.py` helper. It runs a new Factory **Spec Kit workflow** `sync.yml`,
    whose single `command` step runs `/speckit-factory-status <ids>` headlessly through Spec Kit's
    Copilot integration. This happens once per batch of up to 50 IDs.
  - Classifies each result:
    - **Corrections** are measured on disk.
    - **Inconclusive results** and their reasons are taken from the command's own report: the
      last line naming each ID in the captured plain text.
  - Uploads the spec-location patch and the results, and writes the run summary.
- **`apply`** (the only job with `contents: write` and `pull-requests: write`), run by the helper
  `apply.py`:
  - Commits the patch to the default branch as `github-actions[bot]`, retrying once if the branch
    moved.
  - If protection rejects the push, it opens or updates a single "Status corrections" pull request
    instead.

**Workflow unit** (spec update 2026-12-19): the workflow file keeps only triggers, permissions,
jobs and one-command steps. Its logic lives in four helpers in `.github/workflows/speckit-sync/` (`affected.py`,
`versions.py`, `evaluate.py`, `apply.py`), and the folder's `README.md` is the companion page that explains the
workflow with Mermaid flowcharts (constitution v2.6.1). Prepare installs and upgrades the
workflow and its folder as one unit: any kept file keeps the whole unit (R16). The folder, not a
top-level `speckit-sync.md`, holds the page because GitHub Agentic Workflows compile top-level
Markdown files in `.github/workflows/` (R15).

Research settled the open questions against Spec Kit `v1.4.8` ([research.md](research.md)):
- **Headless run**: a `command` step with `capture: true`, whose captured output is Copilot's
  plain text, not JSON (R1, R2).
- **Spec Kit CLI**: required in CI (R4).
- **Version records and registry**: their layout (R5).
- **Reinstalling Factory**: `extension add` needs `--force` to reinstall (R6).

It also found three problems that shaped the design:

- **R1/R3**: a captured `command` step returns Copilot's normal **plain-text** output, not JSONL
  (found during analysis). `sync.py` reads the last report line naming each ID and adds
  `--silent --no-ask-user` through the documented `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS`; no
  Copilot JSONL parser is shared with Graduate.
- **R6**: a committed Status skill can name a Windows-only Python. CI therefore reinstalls Factory
  from a copy of the committed files, which also covers `0.0.0`. The installed versions are then
  checked against the records before any Copilot session.
- **R8**: GitHub replaces a waiting run in the same concurrency group, so detection starts from
  the last successful sync run, not from the push's previous commit. Spec FR-003 and FR-004 were
  corrected during planning to say this, and to match how Status discovers nested specs.

The evaluate job's time limit is derived from the batch count (R10), and the missing-secret error
links the help page by absolute URL (R12).

## Technical Context

**Language/Version**:
- GitHub Actions workflow YAML whose steps are single commands (SC-007).
- Python 3 standard library for the bundled helpers `affected.py`, `versions.py`, `evaluate.py`,
  `apply.py` (runner's `python3`) and for `sync.py` (3.7+, like the other helpers).
- Spec Kit workflow YAML, schema 1.0.

**Primary Dependencies**:
- Spec Kit CLI at the recorded version, 1.4.8 or later: `specify workflow run --json`,
  `specify extension add --dev|--from --force`, and the `command` step with `capture`.
- GitHub Copilot CLI (`@github/copilot`, Node 22).
- The GitHub-hosted `ubuntu-latest` runner with `git`, `gh` and `pipx`.
- The GitHub actions `checkout`, `setup-node`, `upload-artifact` and `download-artifact`.

**Storage**:
- Artifacts passed between jobs: `corrections.patch` and `results.json`.
- Spec Kit run state under `.specify/workflows/runs/`, which is never committed.

**Testing**: `unittest`, run on Windows and Linux, without Copilot:
- **New `tests/test_sync_workflow.py`**: static checks of `speckit-sync.yml` (every step is one
  command; helpers are referenced by path), plus `affected.py`, `versions.py`, `evaluate.py` and
  `apply.py` run
  directly with Python against temporary git repositories and stub `gh` executables. No shell is
  needed, so the tests run the same way on Windows and Linux.
- **New `tests/test_sync.py`**: `sync.py` with the real Spec Kit CLI and a fake `copilot`
  executable (`tests/fake_copilot.py`). The fake one writes Status changes and prints a
  plain-text report with progress lines before it.
- **Updated `tests/test_extension.py`**: the Status command declares no resources, the
  `sync.yml` declaration, Prepare's resources list every bundle file, and the companion page
  (Mermaid with `curve: linear`, absolute help links).
- **Updated `tests/test_prepare.py`**: workflow units (FR-030, FR-033, FR-034): the placeholder is
  upgraded and the folder installed; a changed or untracked folder file keeps the whole unit and
  is named; force replaces changed files; a deleted folder file is reinstalled; invalid bundle
  folders are rejected; retired folder files; interrupted publication within a unit.
- **Updated `tests/test_graduate_workflow.py`**: its placeholder reference (line ~472) follows the
  new workflow; Graduate itself is unchanged.
- **Manual**: a live run in a disposable GitHub repository.

**Target Platform**:
- GitHub-hosted Linux runners for the workflow.
- `sync.py` runs on any consumer platform (Windows and Linux are tested).

**Project Type**: Spec Kit extension (commands, bundled GitHub workflow, Spec Kit workflows,
helper scripts).

**Performance Goals**:
- One Copilot session per 50 affected specs (SC-002).
- Pushes without spec changes finish in the `detect` job, without installing anything (SC-005).

**Constraints**:
- No spec ID or file name ever reaches a shell (FR-006).
- `evaluate` can't write to the repository (FR-017).
- Only spec-location changes are committed (FR-021).
- No matrix and no direct call of a Status helper mode (FR-015).
- Bundle helpers import no sibling module (no `__pycache__` in the bundle) and the folder has no
  nested folders or links (FR-034, R13).
- Prepare writes no part of a unit when a file of it is kept, and leaves a unit partly written only
  when interrupted or when a file changes during the run; the next run completes it (FR-033,
  SC-008, R16).

**Scale/Scope**:
- 1 GitHub workflow, rewritten, plus its folder: 4 helpers and 1 companion page.
- 2 new extension files (`workflows/sync.yml`, `workflows/sync.py`).
- Prepare extended (`prepare.py`, Prepare resources in `extension.yml`, `commands/prepare.md`).
- 4 test modules (2 new), 1 test helper, 7 docs pages (1 new), 1 companion page, `CONTRIBUTING.md`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.* The re-check after
design passed; the table below reflects the final design.

| Principle | Assessment |
|---|---|
| I. Spec-Driven Development | Pass. Spec 017 was clarified in 2 sessions (5 answers) and updated on 2026-12-19 (workflow companion files). Planning corrected FR-003 (base commit) and FR-004 (nested specs) to match the research, and moved the companion page into the workflow's folder (user decision, R15). Nothing in the plan goes beyond the spec. |
| II. Extension Over Modification | Pass. Uses only documented mechanisms: Spec Kit workflow `command` steps, `capture`, `specify workflow run --json`, run state, and `specify extension add --dev/--from --force`. The key path inside `state.json` and the registry layout are observed implementation details, read for the pinned version only; a mismatch fails with a named field (R2, R5). No Spec Kit file is changed. |
| III. Reuse Before Reinvention | Pass with one recorded duplication. Headless execution reuses Spec Kit's dispatch (R1), Status logic is reached only through the public command, and spec discovery in `sync.py` imports `status.discover_specs`. The detection step mirrors Status's discovery rules (locations, nearest `spec.md`, nested `.specify`), because it must run before Factory is installed (FR-007). See Complexity Tracking. Prepare's unit handling reuses its existing per-file decisions, atomic publication, recovery and `retired` rule (R16). |
| IV. Deterministic and Recoverable Execution | Pass. Control flow, batching, classification and committing are deterministic. AI is used only by the Status command itself. Inputs, outputs, success and failure behavior are defined in the [contracts](contracts/). Failures stop before writing, and a failed or replaced run is covered by the next one (R8). Corrections are applied with `--check` first, and the run never force-pushes the default branch. |
| V. Portability and Isolation | Pass. All shipped runtime code stays under `src/factory/`; the bundled helpers are installed into `.github/workflows/speckit-sync/` only by Prepare. The GitHub workflow targets GitHub-hosted Linux, which is isolated and documented. `sync.py`, the bundled helpers and Prepare are portable and tested on Windows and Linux. CI reinstalls Factory so skills name the runner's interpreter (R6). |
| VI. Quality by Design | Pass. The tests listed in FR-030 run on both platforms, using real Spec Kit and a fake Copilot. A consumer check of `sync.py` on Windows and WSL and a live GitHub run are recorded in [quickstart.md](quickstart.md). |
| VII. Compatibility and Versioning | Pass. The new GitHub workflow replaces a placeholder that had no behavior. Prepare upgrades the unmodified placeholder and keeps a modified one. Existing Prepare manifests stay valid (same version and shape; folder paths are new keys), and workflows without a folder behave as before. The new Spec Kit workflow `speckit-factory-sync` starts at version `0.1.0`. Graduate is unchanged. The next release is a minor version. |
| VIII. Simplicity and Maintainability | Pass. No new shared module: `sync.py` reads Copilot's plain text, while Graduate's `phase.py` reads the JSONL it requests itself, so they share no parser. The workflow file holds only one-command steps; its logic lives in four small helper files. Prepare gains one concept, the workflow unit, with no new outcome. How the workflow works has one authoritative page (the companion `README.md`); the help page keeps setup and troubleshooting and links to it. |

**Documentation impact assessment** (Development Workflow and Quality Gates):

| File | Impact |
|---|---|
| `src/factory/github/workflows/speckit-sync/README.md` (new) | Companion page (constitution v2.6.1, FR-032), the single authoritative description of how the workflow works: triggers, how affected specs are found (last successful run, `before`, all specs), how versions and sources are resolved and the repository-variable overrides, the jobs and the helper each runs, how corrections are committed or proposed in the corrections pull request, and failure messages. Mermaid flowcharts (`curve: linear`) of the whole run and of the decisions in `affected.py` and `apply.py`. Links to the help with absolute repository URLs. |
| `docs/scenarios/sync-status-in-ci.md` (new) | The help page for the sync workflow (FR-031), setup and operation only:<br>- what it does and when it runs, in a few sentences, linking to the companion page for how it works;<br>- the files that must be committed;<br>- configuration: install-source templates and repository-variable overrides;<br>- creating `COPILOT_GITHUB_TOKEN` (fine-grained PAT with Copilot Requests);<br>- the permissions per job;<br>- cost (one Copilot session per run or per 50 specs) and the job time limit for very large runs (R10);<br>- automatic tool approval and what it means for spec content;<br>- default branch only; correction commits don't start other workflows; the corrections pull request and the repository setting it needs;<br>- troubleshooting by failure message;<br>- the Mermaid flowchart (`curve: linear`) of the shipped Spec Kit workflow `sync.yml` (batches, its single Status command step and its outcomes), as the constitution requires for shipped Spec Kit workflows;<br>- links to the [Status](../commands/status.md) and [Prepare](../commands/prepare.md) command pages. |
| `docs/scenarios/github-actions-workflows.md` | Says what the bundled workflow does, that it is installed with its `speckit-sync/` folder, and links to the new page for setup. |
| `docs/commands/prepare.md` | "The current release bundles one placeholder" becomes a description of `speckit-sync.yml` and its folder with a link; describes workflow units (a workflow and its same-named folder are installed, upgraded or kept together; the report names the blocking file). |
| `docs/README.md` | Adds the new scenario to the scenario list. |
| `docs/install.md` | The "Verify the result" list adds `.specify/extensions/factory/workflows/sync.yml` and `sync.py`. |
| `docs/commands/status.md` | One sentence linking to the new page: Status also runs in CI on the default branch. |
| `docs/scenarios/track-spec-status.md` | One link to the new page (keeping the default branch current without local hooks). |
| `src/factory/README.md`, `README.md` | No change. Their one-line Prepare descriptions stay accurate. |
| `src/factory/commands/prepare.md` | The bundle description covers workflow folders (it is the command's agent instructions, not help). |
| `CONTRIBUTING.md` | "Run the tests" describes each test module. Add the sync tests: `tests/test_sync.py` runs `workflows/sync.py` with the real Spec Kit CLI and the stand-in Copilot `tests/fake_copilot.py` (skipped without `specify`); `tests/test_sync_workflow.py` checks `speckit-sync.yml` statically and runs the bundled helpers directly with stub `gh` and `specify` launchers, against temporary git repositories and a local bare remote. Neither needs Copilot or a shell. Add the rule for bundled workflow helpers: standard library only, no imports of sibling helpers (so no `__pycache__` reaches the bundle, which Prepare would reject), and every value through the environment or arguments. Extend the `test_prepare.py` sentence with workflow units. |
| `AGENTS.md` | No change. Agent guidance about Spec Kit and Status evaluation is unaffected. |

## Project Structure

### Documentation (this feature)

```text
specs/017-speckit-sync-status/
├── plan.md              # This file
├── research.md          # Phase 0 decisions R1–R16
├── data-model.md        # Affected set, versions, sources, batches, results, corrections, workflow unit
├── quickstart.md        # Validation guide (automated, consumer, live)
├── contracts/
│   ├── sync-github-workflow.md   # speckit-sync.yml and its helpers: triggers, env, jobs, outputs, failures
│   ├── sync-speckit-workflow.md  # sync.yml, sync.py, results.json
│   └── prepare-workflow-units.md # Prepare bundle layout, unit decisions, report and manifest
└── tasks.md             # Created by /speckit-tasks
```

### Source Code (repository root)

```text
src/factory/
├── extension.yml                    # Prepare resources list the folder files; Status declares no resources (R13)
├── commands/prepare.md              # bundle description covers workflow folders
├── github/workflows/
│   ├── speckit-sync.yml             # rewritten: detect / evaluate / apply, one-command steps
│   └── speckit-sync/                # new workflow folder (installed by Prepare with the workflow)
│       ├── README.md                # companion page with Mermaid flowcharts
│       ├── affected.py              # affected spec IDs (push range or manual input)
│       ├── versions.py              # recorded versions, install sources, batches, timeout
│       ├── evaluate.py              # secret check, install verification, ids.json, run report
│       └── apply.py                 # commit, push with retry, corrections pull request
└── workflows/
    ├── prepare.py                   # workflow units: bundle folders, decide-then-write, report paths
    ├── sync.yml                     # new Spec Kit workflow: one command step (speckit.factory.status)
    └── sync.py                      # new: batches, runs sync.yml, classifies, writes results and patch

tests/
├── fake_copilot.py                  # new: stand-in Copilot CLI for sync.py tests
├── test_sync.py                     # new: sync.py with real Spec Kit and fake Copilot
├── test_sync_workflow.py            # new: speckit-sync.yml static checks; helpers run directly
├── test_extension.py                # resources, sync.yml declaration, companion page checks
├── test_prepare.py                  # workflow units
└── test_graduate_workflow.py        # placeholder reference updated (line ~472)

docs/
├── README.md
├── install.md
├── commands/{prepare.md, status.md}
└── scenarios/{sync-status-in-ci.md (new), github-actions-workflows.md, track-spec-status.md}
```

**Structure Decision**:
- **Workflow unit**: the GitHub workflow's logic goes into its same-named folder in the bundle,
  because it must run before Factory is installed; the companion page is that folder's
  `README.md` (R13, R15). Prepare installs the folder with the workflow (R16).
- **Extension files**: evaluation files go in `src/factory/workflows/` next to Graduate's and
  Prepare's helpers. They aren't registered as Status resources, because that would switch the
  Status skill to copy mode and break its helper path (R13).
- **New test files**: the tests for the new behavior go in new test files; Prepare's go in its
  existing module.

## Complexity Tracking

| Deviation | Why needed | Simpler alternative rejected because |
|---|---|---|
| Detection mirrors Status discovery rules in `affected.py` (Principle III) | Detection must decide whether anything is installed (FR-007). Before installing, `status.py` may not be on the runner, so it can't be imported. | Installing first on every default-branch push costs minutes and a download for pushes that change no spec. Detecting only `specs/<x>/` would miss nested specs and additional roots. |
| Reading `state.json` by an observed key path (Principle II) | The documented CLI outputs (`--json`, `workflow status --json`) don't include captured step output. Its location and content are documented, but its key path is not (R2). | A second `shell` step that writes the output through `env` needs its own interpreter selection and script for the same data. The run pins the Spec Kit version, and a layout change fails with a named field instead of guessing. |
| Reinstalling Factory from a copy of the committed files (R6) | Committed skills may name an interpreter that doesn't exist on the runner (`integrations/base.py`). | Using the committed skills unchanged breaks for projects whose skills were rendered on Windows or with `.venv`. Downloading the release can't serve `0.0.0`. |
| Prepare manages a workflow folder as a unit (R16) | The helpers must run before Factory is installed, so they must be in the consumer repository next to the workflow, and a workflow from one version with helpers from another would fail (SC-008). | Inline scripts keep Prepare unchanged but make the workflow hard to read and test (the user's request). Per-file decisions without unit rules could mix versions. |

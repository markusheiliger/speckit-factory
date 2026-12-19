# Research: Spec Kit sync keeps spec Status current

All Spec Kit evidence was checked at the **`v1.4.8`** tag. The installed CLI (`specify 1.4.8`)
was compared file by file with the tag (`integrations/copilot/__init__.py`,
`workflows/step/command/__init__.py`, `workflows/step/_capture.py`, `workflows/engine.py`,
`workflows/_commands.py`, `workflows/command_status.py`, `extensions/__init__.py`,
`integration_state.py`, `command_init.py`): all identical. Each decision says whether it rests on
**documentation**, an **observed implementation detail**, or **Factory** behavior.

## R1. Running the Status command headlessly

**Decision**: Factory ships a Spec Kit workflow, `workflows/sync.yml`, with one `command` step
that runs `speckit.factory.status` with `input.args` set to the spec IDs, `integration: copilot`,
`capture: true` and a `timeout`. CI runs it with `specify workflow run`.

**Evidence**:
- Documented: the `command` step and its `capture`, `capture_max_bytes` and `timeout` fields
  ([`docs/workflow-steps/types.md`](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#capturing-command-and-prompt-output)).
- Documented: captured output is the integration CLI's **normal text output**, "not a structured
  format: it can include progress or tool-use lines as well as the final answer"
  ([`types.md` "What the text is"](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#capturing-command-and-prompt-output)).
  The step result also has `exit_code`, `stdout_truncated` and `timed_out`, and a non-zero exit,
  a timeout or an interruption fails the step and the run.
- Observed: a captured `command` step passes `output_json: False` to the integration
  ([`workflows/step/command/__init__.py` L356–361](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/command/__init__.py#L356-L361)),
  so for a skills project Copilot runs as `copilot -p "/speckit-factory-status <args>" --yolo`,
  **without** `--output-format json`
  ([`integrations/copilot/__init__.py` `dispatch_command`](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/integrations/copilot/__init__.py)).
  `--yolo` is added unless `SPECKIT_COPILOT_ALLOW_ALL_TOOLS` turns it off. Factory's Graduate page
  already relies on the same fact.
- Documented: `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS` passes extra Copilot CLI flags to
  workflow dispatch ([`docs/integrations/copilot.md`](https://github.com/github/spec-kit/blob/v1.4.8/docs/integrations/copilot.md#workflow-dispatch-settings));
  the value is split with `shlex` (`integrations/base.py` `_apply_extra_args_env_var`). `sync.py`
  sets it to `--silent --no-ask-user` for its runs, appended to any value already set:
  `--silent` prints only the agent's response without usage statistics, and `--no-ask-user`
  disables the question tool (Copilot CLI 1.0.129 `copilot --help`).
- The arguments go to a subprocess argument list, never to a shell.

**Rationale**: this is Spec Kit's own way to run a command non-interactively (Principle III). It
keeps the public command as the only interface (FR-015), and Spec Kit handles the integration
details. It also follows the split of responsibilities: GitHub workflows control flow and state,
Spec Kit workflows run commands.

**Alternatives considered**:
- Calling `copilot -p` directly from a GitHub step: this duplicates Spec Kit's dispatch logic.
- GitHub Agentic Workflows: a second toolchain, and it doesn't run Spec Kit commands.
- Calling `status.py evaluate`: a private mode, which FR-015 forbids.

## R2. Getting the Status report out of the run

**Decision**: `sync.py` runs `specify workflow run <sync.yml> --json --input spec_ids=<ids>`,
reads the `run_id` and `status` from the JSON outcome, and then reads the captured stdout of the
`status` step from `.specify/workflows/runs/<run_id>/state.json`
(`step_results.status.output.stdout`).

**Evidence**:
- Documented: `--json` prints the run outcome
  ([`docs/workflows/cli.md`](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/cli.md)).
- Documented: run state is kept at `.specify/workflows/runs/<run_id>/state.json`, "including each
  step's output", and captured output is stored there in plain text
  ([`docs/workflows/api.md` State and Resume](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/api.md#state-and-resume)).
- Observed: the key path `step_results.<step id>.output.stdout` (`workflows/engine.py`
  `RunState.save`). `specify workflow status --json` lists step statuses only, not their output
  (`workflows/command_status.py`).

- `sync.py` also requires `output.exit_code == 0` and `output.stdout_truncated` and
  `output.timed_out` to be false; otherwise the batch fails (documented completeness check in
  `types.md`). The default `capture_max_bytes` (1 MiB) is kept.

**Rationale**: the run always uses the Spec Kit version recorded in the project (R5), so the
observed layout is fixed for that version. If the layout differs, `sync.py` fails the run with an
error that names the field. It never guesses.

**Alternatives considered**: a second, `shell` step that receives
`{{ steps.status.output.stdout }}` through `env` (documented in `types.md`, "Shell steps") and
writes it to a file. That needs its own interpreter selection (the spec 016 `python` input) and a
second script, for the same data. Rejected for simplicity (Principle VIII).

## R3. Telling `unchanged`, `corrected` and `inconclusive` apart

**Decision**:
- **corrected**: `sync.py` reads every spec's Status before and after each batch with Factory's
  own discovery (`scripts/status.py` `discover_specs`, imported, not run as a mode). A spec whose
  Status changed is `corrected`, with the previous and resulting Status. A corrected spec that
  wasn't requested is a **dependent** correction.
- **inconclusive / unchanged**: taken from the Status command's own report in the captured plain
  text (R1). The command must present exactly one result per spec using `unchanged`, `corrected`
  or `inconclusive` (`commands/status.md`). For a requested spec whose Status didn't change, the
  **last** line that names the ID and one of those words decides, because the report comes at the
  end of the response and earlier text (for example "Evaluating specs/012 …") can also name IDs.
  Its text becomes the diagnostic. If no line matches, the spec is `inconclusive` with "The Status
  report has no result for this spec".
- No Copilot JSONL parser is needed. Graduate's `phase.py` keeps its own JSONL handling unchanged,
  because it launches Copilot itself with `--output-format json`; the two read different formats,
  so there is no shared behavior to extract.

**Rationale**: the corrections, the part that gets committed, are measured on disk and never
inferred from text. Free text is used only where nothing else exists: the reason a spec is
`inconclusive`. When the report is unclear, the result is a warning (FR-019) and never a wrong
commit.

**Alternatives considered**:
- Adding a machine-readable result format to the public Status command: a new compatibility
  boundary that the spec doesn't ask for (Principle VII).
- Reading the private helper payload: not a supported result (`commands/status.md`).

## R4. The Spec Kit CLI is required in CI

**Decision**: the evaluate job installs the Spec Kit CLI with `pipx install "<resolved
SPECKIT_SOURCE>"`. pipx is preinstalled on GitHub's `ubuntu-latest` image. The default template
`git+https://github.com/github/spec-kit.git@v{version}` is a pip requirement URL.

**Rationale**: both the headless run (R1) and installing Factory (R6) need `specify`.

## R5. Where the versions are recorded

**Decision**:
- **Spec Kit version**: `.specify/integration.json` `version`, else
  `.specify/init-options.json` `speckit_version`. If neither exists or holds a non-empty string,
  the run stops with an error naming both files.
- **Factory version**: the `extensions.factory.version` field in `.specify/extensions/.registry`.
  When `.specify/extensions/factory/extension.yml` exists, its `extension.version` must be the
  same, or the run stops (FR-009).

**Evidence** (observed):
- `integration.json` `version` is written with the running CLI version by `specify init` and by
  `specify integration install/switch/uninstall/upgrade` (`integration_state.py`
  `write_integration_json`, called from `integrations/_helpers.py` `_write_integration_json`). It
  is the version that last generated the project's Spec Kit files.
- `init-options.json` `speckit_version` is written by `specify init` (`command_init.py`).
- `specify extension add` writes neither file.
- `.registry` is JSON: `{"schema_version": "1.0", "extensions": {"<id>": {"version": …,
  "source": …, "manifest_hash": …, "enabled": …, "priority": …, "registered_commands": …,
  "registered_skills": …}}}` (`extensions/__init__.py`, `ExtensionRegistry`). `source` is
  `"local"` or a catalog reference, never a URL. So the download location always comes from the
  template, never from the registry.
- `.specify/.gitignore` doesn't ignore any of these files.

## R6. Using the committed Factory files

**Decision**:
- **Committed extension present**: when `.specify/extensions/factory/extension.yml` exists, the
  evaluate job copies `.specify/extensions/factory` to a temporary directory and runs
  `specify extension add --dev <copy> --force`. That reinstalls exactly the committed version,
  `0.0.0` included, and renders the skills for the runner.
- **Committed extension missing**: the job runs `specify extension add factory --from <resolved
  FACTORY_SOURCE>`, adding `--force` when the registry still lists Factory. For `0.0.0` the run
  stops instead, because development builds have no release (FR-012).
- **Either way**, before any Copilot session:
  - after installing the Spec Kit CLI, `specify --version` must report the recorded Spec Kit
    version; otherwise the run fails with `Spec Kit <installed> was installed, but the project
    records <recorded>`, naming `SPECKIT_SOURCE`;
  - after installing Factory, `.specify/extensions/factory/workflows/sync.yml` must exist
    (otherwise `The installed Factory has no sync workflow`), and the registry's Factory version
    must equal the recorded version (otherwise `Factory <installed> was installed, but the project
    records <recorded>`, naming `FACTORY_SOURCE`);
  - the installation never reaches the commit (FR-021).
- **Summary**: this step records how Factory was obtained (`reinstalled from the committed files`
  or `installed from <resolved source>`) in the evaluate job's summary section (FR-014); `detect`
  only knows whether committed files exist.

**Evidence** (observed):
- `specify extension add` refuses an extension that is already installed unless `--force` is
  given. `--force` removes it and installs again, keeping resource ownership
  (`extensions/__init__.py` `install_from_directory`).
- When Factory is installed, the `{SCRIPT}` interpreter in a generated skill is fixed by
  `resolve_python_interpreter`: `.venv/bin/python`, `.venv/Scripts/python.exe`, `python3`,
  `python`, or the absolute `sys.executable` (`integrations/base.py`). So a skill committed from
  Windows can name an interpreter that doesn't exist on a Linux runner.

**Rationale**: reinstalling from the committed files uses exactly the committed version (FR-011)
and fixes skill portability, all in one command. Copying first is needed because `--force`
removes the target directory before installing.

**Alternatives considered**:
- Using the committed skills as they are: these can break on the runner, as described above.
- Always downloading the release: this can't serve development builds, and it ignores what the
  project committed.

## R7. Triggers and the default branch

**Decision**:
- **Triggers**: `on.push` without branch or path filters, plus `workflow_dispatch` with a required
  `spec_ids` string input.
- **Default-branch check**: the `detect` job runs only when the push is to the default branch
  (`github.ref_name == github.event.repository.default_branch`), or for a manual start. A manual
  start on another branch fails in `detect` with the FR-005a message, before anything is
  installed.

**Evidence** (documented by GitHub): branch filters need literal names, and path filters can't
read `.specify/factory/spec-locations.json`.

**Rationale**:
- Prepare installs the file byte for byte and tracks its hash. A literal `main` would force every
  project with another default branch to edit the file, and from then on Prepare would report it
  `skipped-modified`.
- Spec locations are read inside the job (FR-002).

**Consequence**: a push to another branch creates a workflow run whose jobs are all skipped. It
uses no runner time and evaluates nothing. The help page says so.

## R8. Which commits a push run compares

**Decision**: the base commit is chosen in this order:
1. The `head_sha` of the latest successful run of this workflow on the default branch, if it is
   an ancestor of the pushed commit. This is read with `gh api` and needs `actions: read` in
   `detect`.
2. Otherwise the push's `before` commit, if it exists. If it is missing locally, `detect` tries
   `git fetch origin <sha>`.
3. Otherwise all specs. This covers the first push (`before` is all zeros) and a force push whose
   previous commit is gone.

If `spec-locations.json` changed in the range, all specs are evaluated, because new roots may
hold specs no earlier run has seen.

**Evidence** (documented by GitHub): with `concurrency`, a new run replaces any run already
waiting in the same group.

**Rationale**: starting from the last successful run also covers pushes whose waiting run was
replaced, and pushes whose run failed (spec FR-003, edge cases). The correction commit itself
falls inside the next range, so it costs at most a re-check that comes out `unchanged`.

## R9. Finding affected specs

**Decision**:
- **Where**: the helper `affected.py` in the `detect` job, which runs before anything is
  installed (R13).
- **Locations**: `specs` plus `additional_roots` from `spec-locations.json`. The file is validated
  the way `status.py` `_configured_roots` does it; an invalid file stops the run with that
  message.
- **Mapping**: for each changed path, from `git diff --name-only --no-renames -z <base> <after>`,
  the spec is the nearest enclosing directory inside a location that has `spec.md` at the pushed
  commit (`git ls-tree`). This matches Status discovery: nested specs count, and the search stops
  at a nested `.specify`.
- **Order**: IDs are deduplicated and sorted by `(casefold, id)`. Deleted specs drop out because
  their `spec.md` no longer exists.
- **Unsafe IDs**: IDs containing whitespace or control characters aren't passed. Arguments are
  split on whitespace, so they can't be passed safely. `sync.py` reports them as `inconclusive`.
- **Manual starts**: the input is split on whitespace and deduplicated with its order kept. It is
  never treated as paths.

**Rationale**: FR-007 needs detection before installing, so it can't use the installed
`status.py`. The small mirror of the discovery rules is a justified duplicate (see the plan's
Complexity Tracking).

## R10. Batches and timeouts

**Decision**:
- **Batch size**: 50 IDs per Status call, run one after another in the same job (FR-016).
- **Timeouts**: the `command` step `timeout` is 900 seconds per batch. The evaluate job's
  `timeout-minutes` is computed by `detect` as `min(360, 15 + 15 × batches)` and read with
  `fromJSON(needs.detect.outputs.timeout_minutes)`: enough for every batch to use its full
  timeout, capped at GitHub's 360-minute limit for jobs on GitHub-hosted runners.
- **Large sets**: up to 23 batches (1,150 specs) always fit. Above that, a run can only time out
  if batches use most of their 15 minutes. `detect` doesn't refuse large sets; a timed-out run
  fails and commits nothing (FR-019), and the help page says to evaluate subsets with manual runs.
  A first run evaluates all specs (FR-003), so this matters only for very large repositories.

**Rationale**: one Status call evaluates all its IDs in a single helper run. The prompt length
and the Copilot session, not the evaluation, set the limit, and 50 IDs keep the prompt small. A
per-batch timeout bounds a hung session; the job timeout is only a backstop, so deriving it from
the batch count avoids both a too-short fixed limit and six-hour hangs for small runs.

**Alternative considered**: refusing sets above a maximum. It would contradict FR-003 and FR-016
(all specs in consecutive calls) for repositories that would usually finish well within the limit.

## R11. Committing the corrections

**Decision**:
- **Hand-off**: `evaluate` uploads an artifact containing `corrections.patch`
  (`git diff --binary`, restricted to the spec locations) and `results.json`.
- **Apply**: `apply` checks out the current head of the default branch and runs
  `git apply --check`, then `git apply`. It commits as `github-actions[bot]`
  (`41898282+github-actions[bot]@users.noreply.github.com`) with the message
  `Update spec Status (Spec Kit sync)` and pushes with the job's `GITHUB_TOKEN` (`github.token`),
  the only token `apply` uses; no personal access token or other secret is available to it.
- **Branch moved** (`[rejected] … (fetch first|non-fast-forward)`): fetch, check the patch again
  on the new head, and retry once. If it fails again, the run fails with "re-run the workflow"
  (FR-023).
- **Push refused by protection** (`[remote rejected]`, for example `protected branch hook
  declined` or `GH013`): force-push the same commit, rebuilt on the current head, to
  `speckit-sync/status-corrections`. Then update the open pull request from that branch, or open
  one with `gh pr create` (FR-023a). Its title is `Status corrections (Spec Kit sync)`, matching
  the spec's name for it; the commit message stays `Update spec Status (Spec Kit sync)`. Opening it
  needs the repository setting "Allow GitHub Actions
  to create and approve pull requests". If it is off, the run fails with that hint.

**Evidence** (documented by GitHub): pushes made with `GITHUB_TOKEN` don't start new workflow
runs, which prevents loops (FR-022).

## R12. Copilot authentication and tool approval

**Decision**:
- **Secret check**: the evaluate job's first step fails when the `COPILOT_GITHUB_TOKEN` secret is
  empty, naming the secret and linking to the help page (FR-025). The link is the absolute URL
  `https://github.com/markusheiliger/speckit-factory/blob/main/docs/scenarios/sync-status-in-ci.md`,
  because `docs/` isn't distributed with the extension (constitution, package entry page rule).
- **Token**: the secret is passed to the run as the environment variable `COPILOT_GITHUB_TOKEN`.
  It must be a fine-grained personal access token with the **Copilot Requests** permission.
- **Approval**: the run also sets `COPILOT_ALLOW_ALL=true`, and Spec Kit adds `--yolo`.
- **Install**: Copilot CLI comes from `npm install -g @github/copilot` after `actions/setup-node`
  with Node 22. No Copilot CLI version is recorded in the project, so the latest release is used,
  and the help page says so.

**Evidence**:
- Documented (Copilot CLI 1.0.129, `copilot help environment`): `COPILOT_GITHUB_TOKEN` takes
  precedence over `GH_TOKEN` and `GITHUB_TOKEN`. `COPILOT_ALLOW_ALL=true` approves all tools and
  also trusts the working directory, which loads the project's skills on a fresh runner.
- Documented by GitHub (["Copilot CLI in GitHub Actions"](https://docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/copilot-cli-in-github-actions)):
  - Authentication with a fine-grained PAT needs the "Copilot Requests" permission.
  - Alternatively, the built-in `GITHUB_TOKEN` with the `copilot-requests: write` permission
    works, billed to the repository owner or the organization.

**Open point for the user**: the `GITHUB_TOKEN` option needs no stored secret and is GitHub's
recommended setup for automations in organizations. The spec (FR-025) requires the secret, so the
plan follows the spec. Switching would be a spec change.

## R13. How the helper logic reaches projects

**Decision**: the logic is split by when it runs:
- **In the bundle, next to the workflow** (`src/factory/github/workflows/speckit-sync/`):
  `affected.py` (R8, R9), `versions.py` (R5, R10), `evaluate.py` (the secret check, install
  verification, `ids.json` and the run report; R4, R6, R12) and `apply.py` (R11, converted from bash to
  Python). They must work before Factory is installed, so they travel with the workflow, and
  Prepare installs them with it as one unit (R16). The workflow steps call them as
  `python3 .github/workflows/speckit-sync/<helper>.py`; every workflow step is then a single
  command (SC-007). Each helper is a standalone, standard-library-only script that imports no
  sibling module, so running it never creates a `__pycache__` folder inside the bundle (which
  FR-034 would reject).
- **In the extension**: evaluation (`workflows/sync.yml`, `workflows/sync.py`), shipped in the
  package but **not** registered as resources of `speckit.factory.status`. It arrives with the
  committed extension files under `.specify/extensions/factory/workflows/`.
- **Why not Status resources**: at v1.4.8, a command that declares `resources` is rendered as a
  skill in copy mode, which skips the project-path rewrite
  ([`extensions/__init__.py`](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py):
  `copy_mode = bool(cmd_info.get("resources"))`, then `rewrite_paths=not copy_mode`). The Status
  skill would then tell the agent to run `python scripts/status.py` from the project root, where
  that file doesn't exist. Observed in a prototype project: Status reported `inconclusive`
  ("status.py is missing"). The GitHub workflow runs `sync.py` from the extension folder, so it
  needs no skill copy.
- **Prepare resources**: Prepare already declares resources (it is a copy-mode skill and reads
  its bundle from its own skill folder). Each new bundle file is added to its list by explicit
  path, like `github/workflows/speckit-sync.yml` today. Spec Kit accepts nested relative resource
  paths (validated as gitignore patterns at v1.4.8, `extensions/__init__.py` manifest
  validation); explicit paths keep stray files out of the skill.
- **Version mismatch**: if `sync.yml` is missing from the installed extension (for example, the
  workflow is newer than the committed extension), the run stops with "upgrade Factory and commit
  the extension files".

**Alternatives considered**:
- Inline scripts in the YAML (the previous decision): long steps hide the flow, can't be linted or
  tested as files, and need Git Bash for tests on Windows.
- Shipping the helpers only in the extension: they must run before Factory is installed (FR-007).

## R14. Concurrency and the runner

**Decision**:
- **Concurrency**: group `speckit-sync-${{ github.ref }}` with `cancel-in-progress: false`.
- **Runner**: every job runs on `ubuntu-latest`.
- **Helpers**: steps run `python3 .github/workflows/speckit-sync/<helper>.py` with the runner's
  Python 3, so no setup action is needed.
- **Actions used**: only `actions/checkout`, `actions/setup-node`, `actions/upload-artifact` and
  `actions/download-artifact`, each pinned to a major version.

## R15. GitHub Actions, GitHub Agentic Workflows and the workflow folder

**Decision**: the helper folder and the companion page live at
`.github/workflows/speckit-sync/` (page: `README.md`), not as `.github/workflows/speckit-sync.md`.

**Evidence**:
- Documented by GitHub
  ([Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)):
  workflow files must have a `.yml` or `.yaml` extension and are stored in `.github/workflows`.
  ([Reuse workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)):
  "Subdirectories of the workflows directory are not supported." So Actions treats neither `.py`
  nor `.md` files, nor anything in a subfolder, as a workflow.
- GitHub Agentic Workflows (`gh aw compile`) compile every `.md` file directly in
  `.github/workflows/`; a Markdown file without workflow frontmatter fails the compile
  (github/gh-aw#27312, closed; whether a fix shipped could not be verified). Subfolder files, such
  as `shared/`, are not compiled on their own (gh-aw discussion #4844).

**Rationale**: a top-level companion `.md` would break `gh aw compile` in projects that also use
Agentic Workflows. The folder already exists for the helpers, and a folder `README.md` is shown by
GitHub when browsing the folder. Constitution v2.6.1 states the location.

## R16. Prepare installs a workflow and its folder as one unit

**Decision**:
- **Bundle**: `load_bundle` accepts, in `github/workflows/`, regular `.yml`/`.yaml` files (as
  today) and, for a workflow `<stem>.yml`, at most one folder named `<stem>` holding only regular
  files with portable names (`[A-Za-z0-9][A-Za-z0-9._-]*`, no reserved Windows names). Nested
  folders, links, a folder without a matching workflow, or an empty folder make the package
  invalid (FR-034). Bundle keys are relative names such as `speckit-sync/apply.py`; manifest and
  report paths are `.github/workflows/speckit-sync/apply.py`.
- **Decide, then write**: for each unit, Prepare first decides every file with today's per-file
  rules, without writing. If any file would be kept (`skipped-modified`, including not a regular
  file, or `skipped-untracked`), no file of the unit is written; each file that would have been
  written is reported with that same action and a reason naming the file that blocked the unit
  (for example "Not written because .github/workflows/speckit-sync/apply.py was changed locally.").
  Otherwise every file is published with today's per-file atomic publication.
- **Force**: locally changed files become `overwritten` as today; an untracked file still blocks
  the unit.
- **Interrupted runs and concurrent edits**: publication stays one file at a time with one pending
  record, so an interrupted run, or a file changed by something else during the run, can leave the
  unit partly written. The next run finishes it: written files are recorded and come out
  `unchanged`, missing ones `installed`, unmodified old ones `upgraded`. SC-008 is scoped to runs
  without interruption or concurrent edits.
- **Files that leave the bundle**: today's `retired` rule applies per file (file and record left
  unchanged, reported `retired`); retired files don't block their unit.
- **Workflow folder**: created on demand with the same real-directory checks as
  `.github/workflows` (`safe_dir`); a link or file in its place stops Prepare with an error.
- **Collisions**: the case-insensitive collision check covers folder files too.
- **Units without a folder**: unchanged behavior.

**Evidence** (Factory): `prepare.py` `Prepare.apply` already decides per file before
`publish`; `retired` handles names missing from the bundle; `recover` completes one pending
publication. The report validator and `name_of` accept only top-level `.yml` names today, so both
must accept folder files.

**Alternatives considered**: staging the whole unit and swapping a directory. A directory can't be
swapped atomically together with the workflow file on all platforms, and it would replace files
Prepare doesn't own.

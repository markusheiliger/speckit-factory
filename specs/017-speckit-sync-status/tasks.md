---

description: "Task list for spec 017: Spec Kit sync keeps spec Status current"
---

# Tasks: Spec Kit sync keeps spec Status current

**Input**: Design documents from `specs/017-speckit-sync-status/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by FR-030. Write each story's tests first and confirm they fail before the
implementation. All tests run with `python -m unittest discover -s tests [-p <file>]` and must pass
on Windows and Linux.

**Regenerated 2026-12-19** for the workflow-unit design (spec update 2026-12-19, R13, R15, R16).
Tasks already completed and still valid are kept checked. The current inline
`src/factory/github/workflows/speckit-sync.yml` is the porting source for the helpers: port its
`affected`, `versions`, `factory`, `ids.json`, `summary` and `commit` step logic before the file is
rewritten (T017 rewrites it).

**Organization**: Tasks are grouped by user story. Tasks on the same file are sequential (no [P]).
Helper paths below are relative to `src/factory/github/workflows/speckit-sync/`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: The user story the task belongs to (US1–US4)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Test helpers that several stories need

- [X] T001 [P] Create the stand-in Copilot CLI `tests/fake_copilot.py` (records its argument list, applies scripted Status changes, prints a plain-text report with progress lines; `write_launcher` writes `copilot.cmd` on Windows or an executable script on POSIX).
- [X] T002 [P] Rework the shared helpers of `tests/test_sync_workflow.py` for the helper files ([contracts/sync-github-workflow.md](contracts/sync-github-workflow.md) "Workflow folder"): load `src/factory/github/workflows/speckit-sync.yml` with the repository's YAML loader; run `src/factory/github/workflows/speckit-sync/<helper>.py [mode]` with `sys.executable` in a temporary git repository with a controlled environment, `GITHUB_OUTPUT`, `GITHUB_STEP_SUMMARY` and `RUNNER_TEMP`; put Python-backed stub `gh` and `specify` launchers (via `tests/fake_copilot.py` `write_launcher` or an equivalent) first on `PATH`, recording their argument lists; set `PYTHONDONTWRITEBYTECODE=1`. Remove the script extraction, the shell-only shim directory and the Git Bash discovery.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Manifest resources and Prepare's acceptance of workflow folders. Creating the helper
folder would otherwise make Prepare reject the bundle.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Keep `src/factory/extension.yml` without resources for `speckit.factory.status` (R13: resources would render the Status skill in copy mode and break its `scripts/status.py` path); `workflows/sync.yml` and `workflows/sync.py` ship in the package and install to `.specify/extensions/factory/workflows/`.
- [X] T004 [P] In `tests/test_extension.py` (lines ~444–477), assert that `speckit.factory.status` declares no resources and that `src/factory/workflows/sync.yml` and `sync.py` exist.
- [X] T005 [P] In `tests/test_prepare.py`, add bundle-layout and path tests per [contracts/prepare-workflow-units.md](contracts/prepare-workflow-units.md) "Bundle layout" and "Paths" (data-model.md `Workflow unit.workflow`, `Workflow unit.folder`): a workflow with a same-named folder of regular files is accepted and its files are installed under `.github/workflows/<stem>/`; a nested folder, a link, a folder without a matching workflow, an empty folder and an invalid or reserved name each fail with "the extension package is invalid"; a file or link at `.github/workflows/<stem>` in the project stops Prepare with an error naming the path; manifest and report entries for folder files pass `validate`; the case-insensitive collision check covers folder files; an interrupted publication of a folder file (fault injection) is recovered by the next run.
- [X] T006 Extend `src/factory/workflows/prepare.py` per the same contract sections: `load_bundle` returns relative keys (`speckit-sync.yml`, `speckit-sync/apply.py`) and enforces the folder rules (FR-034); `rel_path`, `name_of` and `validate_report` accept `.github/workflows/<workflow>` and `.github/workflows/<stem>/<file>` only; `check_collisions` covers folder keys; `publish` creates the destination folder with `safe_dir` checks and stages next to the destination file; `pending.json` and `recover` resolve the stage and swap files in the destination's folder; update the module docstring. Run `python -m unittest discover -s tests -p test_prepare.py` and `-p test_extension.py`.

**Checkpoint**: Prepare accepts workflow folders; user story work can begin.

---

## Phase 3: User Story 1 - A push to the default branch keeps the Status of changed specs current (Priority: P1) 🎯 MVP

**Goal**: A push to the default branch that changes specs runs Status once for all affected specs in a headless Copilot session and commits the corrections (or opens the corrections pull request).

**Independent Test**: In a temporary project, `affected.py` returns the changed specs for a push, `sync.py` with the fake Copilot produces `results.json` and a spec-only `corrections.patch`, `evaluate.py report` publishes them, and `apply.py` pushes one bot commit to a local bare remote (quickstart A); live check L3.

### Tests for User Story 1 ⚠️

- [X] T007 [P] [US1] In `tests/test_sync.py`, test `src/factory/workflows/sync.py` against a temporary Spec Kit project with the fake Copilot (batches, outcomes, last matching line, missing report line, unsafe ID, failed/timed-out/truncated runs, spec-only patch, argument list with `--silent --no-ask-user`).
- [X] T008 [US1] In `tests/test_sync_workflow.py`, write the static checks of `speckit-sync.yml` per [contracts/sync-github-workflow.md](contracts/sync-github-workflow.md) "Header", the three job sections and "Workflow folder": only `push` (no filters) and `workflow_dispatch` triggers, no `pull_request`, `pull_request_target` or `schedule`; top-level `permissions: {}`; per-job permissions; concurrency `speckit-sync-${{ github.ref }}` without cancelling; no `matrix`; no reference to `status.py` or its modes; exactly one invocation of `workflows/sync.py`; **no embedded scripts** — every step is a `uses:` action or one command on one line, and every `speckit-sync/<helper>.py` it names exists in the bundle (SC-007); no `${{ }}` expression in a `run:` line; in `evaluate`, checkout precedes `evaluate.py secret`, which precedes every install step; `timeout-minutes` reads `needs.detect.outputs.timeout_minutes`; `apply` checks out with `token: ${{ github.token }}` and references no secret (FR-022); the `detect` job `if:` admits only manual starts and pushes to the default branch.
- [X] T009 [US1] In `tests/test_sync_workflow.py`, test `affected.py` for pushes (data-model.md `Trigger context.event`, `Trigger context.before`, `Trigger context.after`, `Base commit`, `Spec locations`, `Affected set.mode`, `Affected set.base`, `Affected set.spec_ids`, `Affected set.count`): nested files map to the nearest `spec.md` directory; several specs; deleted specs dropped; files outside specs add nothing; additional roots from `.specify/factory/spec-locations.json`; a nested `.specify` stops discovery; an invalid locations file fails with its contract message; a changed `spec-locations.json` → `all`; a first push (zero `before`) → `all`; a force push with its previous commit → `changed` and without it → `all`; the last-successful-run base via the stub `gh` (ancestor used, non-ancestor ignored); an empty result → `count=0`; stable `(casefold, id)` order.
- [X] T010 [US1] In `tests/test_sync_workflow.py`, test `evaluate.py` modes `secret`, `ids` and `report`: `secret` fails without `COPILOT_GITHUB_TOKEN` with the contract message and its absolute help URL and succeeds with it; `ids` writes `$RUNNER_TEMP/ids.json` from `SPEC_IDS` and `UNSAFE_IDS`, keeping `*`, `;`, `$` and `{{` verbatim (data-model.md `Affected set.spec_ids`, `Affected set.unsafe_ids`); `ids` also writes `versions` and `sources` from `SPECKIT_VERSION`, `SPECKIT_FROM`, `FACTORY_VERSION`, `FACTORY_FROM`, `SPECKIT_RESOLVED` and `FACTORY_RESOLVED` per the contract's step 6 (data-model.md `Recorded versions.speckit_version`, `Recorded versions.speckit_version_source`, `Recorded versions.factory_version`, `Recorded versions.factory_from`, `Install sources.speckit_source`, `Install sources.factory_source`); `report` appends `summary.md` to the step summary, prints one `::warning::` per `inconclusive` result (data-model.md `Spec result.outcome`) and writes `corrections=true|false` (data-model.md `Spec result.corrections`); for a failed batch (`summary.md` without `results.json`) it publishes the summary and writes `corrections=false`; without `summary.md` it does nothing; it never exits non-zero.
- [X] T011 [US1] In `tests/test_sync_workflow.py`, test `apply.py` against a local bare remote: a clean push creates one commit as `github-actions[bot]` with "Update spec Status (Spec Kit sync)" containing only the patch's files; a moved branch is retried once on the new head, and a second move or a non-applying patch fails with "The default branch moved during the run; re-run the workflow" and commits nothing; a `pre-receive` hook rejecting the default branch makes it force-push `speckit-sync/status-corrections` and create "Status corrections (Spec Kit sync)" with the stub `gh`, and a second run edits the same pull request (data-model.md `Apply attempt`, `Corrections pull request.branch`, `Corrections pull request.title`, `Corrections pull request.body`, `Corrections pull request.limit`); a failing `gh pr create` fails with "Cannot open the Status corrections pull request" and the repository-setting hint; the summary names the commit SHA or the pull request URL.

### Implementation for User Story 1

- [X] T012 [P] [US1] Create the Spec Kit workflow `src/factory/workflows/sync.yml` per [contracts/sync-speckit-workflow.md](contracts/sync-speckit-workflow.md) (one `command` step `status`, `capture: true`, `timeout: 900`).
- [X] T013 [US1] Implement `src/factory/workflows/sync.py` per [contracts/sync-speckit-workflow.md](contracts/sync-speckit-workflow.md): read `--ids-file` (data-model.md `Affected set.spec_ids`, `Affected set.unsafe_ids`); batch by 50 in order (data-model.md `Batch.batches`); run `specify workflow run --json` and read the `state.json` output; classify each ID from the last matching plain-text line and the Status read before and after each batch (data-model.md `Spec result.outcome`, `Spec result.role`, `Spec result.previous`, `Spec result.resulting`); copy `versions` and `sources` from the ids file (data-model.md `Recorded versions.factory_from`); write `results.json`, `summary.md` and `corrections.patch` (data-model.md `Spec result.corrections`, `Correction set`); exit codes 0/1/2.
- [X] T014 [P] [US1] Create `src/factory/github/workflows/speckit-sync/affected.py` for pushes by porting the inline `affected` step of the current `speckit-sync.yml` ([R8](research.md#r8-which-commits-a-push-run-compares), [R9](research.md#r9-finding-affected-specs)): standard library only, no sibling imports (R13); every value from `EVENT_NAME`, `REF_NAME`, `DEFAULT_BRANCH`, `BEFORE`, `AFTER`, `GH_TOKEN`, `REPOSITORY`, `RUN_ID`; validates spec locations like `_configured_roots` (data-model.md `Spec locations`); chooses the base (data-model.md `Base commit`, `Trigger context.before`, `Trigger context.after`); maps changed paths with `git` argument lists only; writes `spec_ids`, `unsafe_ids`, `count`, `mode` and `base` (data-model.md `Affected set.mode`, `Affected set.base`, `Affected set.spec_ids`, `Affected set.unsafe_ids`, `Affected set.count`); failures print `::error::` with the contract prefixes and exit 1.
- [X] T015 [P] [US1] Create `src/factory/github/workflows/speckit-sync/evaluate.py` with modes `secret`, `ids` and `report` per the contract's "Job `evaluate`" steps 2, 6 and 8, porting the inline `ids.json` and `summary` steps: `ids` reads every `env` input listed in step 6 and writes `spec_ids`, `unsafe_ids`, `versions` and `sources` (data-model.md `Affected set.spec_ids`, `Affected set.unsafe_ids`, `Recorded versions.speckit_version`, `Recorded versions.speckit_version_source`, `Recorded versions.factory_version`, `Recorded versions.factory_from`, `Install sources.speckit_source`, `Install sources.factory_source`), leaving `factory_from` empty when `FACTORY_FROM` is unset until US2; `report` follows step 8 (publishes `summary.md` whenever it exists, `corrections=false` without `results.json`, never fails the job); unknown modes exit 2 with usage.
- [X] T016 [P] [US1] Create `src/factory/github/workflows/speckit-sync/apply.py` by converting the inline bash `commit` step to Python per the contract's "Job `apply`" step 3 and [R11](research.md#r11-committing-the-corrections) (data-model.md `Apply attempt`, `Corrections pull request.branch`, `Corrections pull request.title`, `Corrections pull request.body`, `Corrections pull request.limit`): `git` and `gh` called with argument lists; `git apply --check` then `git apply`; staged names must equal `results.json` `corrections`; commit as `github-actions[bot]`; push; one retry on `[rejected]`; on `[remote rejected]` force-push `speckit-sync/status-corrections` and create or edit the pull request; summary line; exact failure prefixes.
- [X] T017 [US1] Rewrite `src/factory/github/workflows/speckit-sync.yml` with one-command steps per the contract (data-model.md `Trigger context.event`, `Trigger context.ref_name`, `Install sources.speckit_source`, `Install sources.factory_source`, `Batch.timeout_minutes`): the unchanged header; `detect` with checkout and `python3 .github/workflows/speckit-sync/affected.py`; `evaluate` with checkout (`persist-credentials: false`), `evaluate.py secret`, setup-node 22, `npm install -g @github/copilot`, `pipx install "$SPECKIT_RESOLVED"`, `evaluate.py ids`, the `status` step running `sync.py` with `COPILOT_GITHUB_TOKEN` and `COPILOT_ALLOW_ALL: "true"` set only there, `evaluate.py report` (`if: always()` when results exist), and the artifact upload when `corrections` is `true`; `apply` with checkout, download and `apply.py`. Every value reaches helpers through `env`. The `versions`, `speckit` and `factory` steps are added in US2 (T022).
- [X] T018 [US1] Run `python -m unittest discover -s tests -p test_sync.py` and `-p test_sync_workflow.py`; fix until the US1 tests pass.

**Checkpoint**: Push detection, evaluation and applying work end to end with the fake Copilot.

---

## Phase 4: User Story 2 - The run uses the project's own Spec Kit and Factory versions (Priority: P1)

**Goal**: The run resolves the recorded Spec Kit and Factory versions and install sources, reinstalls Factory from the committed files when present, checks the installed versions against the records, and reports versions, sources and how Factory was obtained.

**Independent Test**: `versions.py` resolves versions, sources and the job time limit for each project layout; `evaluate.py speckit` and `factory` install and check with a stub `specify` (quickstart A); live check L9.

### Tests for User Story 2 ⚠️

- [X] T019 [US2] In `tests/test_sync_workflow.py`, test `versions.py` (data-model.md `Recorded versions.speckit_version`, `Recorded versions.speckit_version_source`, `Recorded versions.factory_version`, `Recorded versions.factory_committed`, `Install sources.speckit_source`, `Install sources.factory_source`, `Batch.batches`, `Batch.timeout_minutes`): `integration.json` `version`; fallback to `init-options.json` `speckit_version`; both missing → `No Spec Kit version is recorded`, naming both files; registry `extensions.factory.version`; registry missing or without Factory → `Factory is not recorded in .specify/extensions/.registry`; registry and `extension.yml` disagreeing → `Factory versions disagree`; `0.0.0` with committed files → committed, without → `Factory 0.0.0 is a development build`; `{version}` substitution, a template without `{version}`, and a non-empty variable override winning; Factory source "not needed" when committed; `timeout_minutes` for 1, 24 and 30 batches (30, 360, 360).
- [X] T020 [US2] In `tests/test_sync_workflow.py`, test `evaluate.py speckit` and `evaluate.py factory` with a stub `specify`: a matching and a different `specify --version` (`Spec Kit … was installed, but the project records …`); with committed files the stub records `extension add --dev <copy> --force` where `<copy>` is under `RUNNER_TEMP`; without them `extension add factory --from <resolved>`, plus `--force` when the registry lists Factory; a missing `workflows/sync.yml` afterwards → `The installed Factory has no sync workflow`; a registry version mismatch → `Factory … was installed, but the project records …`; the output `factory_from` and the summary line (data-model.md `Recorded versions.factory_from`).

### Implementation for User Story 2

- [X] T021 [P] [US2] Create `src/factory/github/workflows/speckit-sync/versions.py` by porting the inline `versions` step per the contract's "Job `detect`" step 3 and [R5](research.md#r5-where-the-versions-are-recorded)/[R10](research.md#r10-batches-and-timeouts): reads `SPECKIT_SOURCE`, `FACTORY_SOURCE` and `COUNT` from `env`; parses `extension.yml` `extension.version` without PyYAML; writes `speckit_version`, `speckit_from`, `factory_version`, `factory_committed`, `speckit_source`, `factory_source` and `timeout_minutes` and a "Versions" summary section (data-model.md `Recorded versions.speckit_version`, `Recorded versions.speckit_version_source`, `Recorded versions.factory_version`, `Recorded versions.factory_committed`, `Install sources.speckit_source`, `Install sources.factory_source`, `Batch.batches`, `Batch.timeout_minutes`), with the contract's failure prefixes.
- [X] T022 [US2] Add modes `speckit` and `factory` to `src/factory/github/workflows/speckit-sync/evaluate.py` by porting the inline install checks and `factory` step per the contract's "Job `evaluate`" steps 4–5 and [R6](research.md#r6-using-the-committed-factory-files) (data-model.md `Recorded versions.factory_from`, FR-014); pass the `factory` step output to the `ids` step as `FACTORY_FROM` and the `detect` version and source outputs as the other step-6 `env` inputs. Then add to `src/factory/github/workflows/speckit-sync.yml` the `versions` step in `detect` (only when `count > 0`) and the `speckit` and `factory` steps in `evaluate`, each one command with values through `env`.
- [X] T023 [US2] Run `python -m unittest discover -s tests -p test_sync_workflow.py`; fix until the US2 tests pass.

**Checkpoint**: Versions and sources are resolved, checked after installation and reported.

---

## Phase 5: User Story 3 - A maintainer evaluates named specs on demand (Priority: P2)

**Goal**: A manual start on the default branch evaluates exactly the given IDs; other branches are refused.

**Independent Test**: `affected.py` with `EVENT_NAME=workflow_dispatch` keeps IDs verbatim, removes duplicates, rejects empty input and other branches (quickstart A); live checks L5, L6.

### Tests for User Story 3 ⚠️

- [X] T024 [US3] In `tests/test_sync_workflow.py`, test `affected.py` for manual starts (data-model.md `Trigger context.requested_ids`, `Trigger context.ref_name`, `Affected set.mode`, `Affected set.unsafe_ids`): IDs without the `specs/` prefix kept verbatim and never resolved as paths; duplicates removed keeping the first occurrence; `*`, `;`, `$` and `{{` passed through as data; empty or whitespace-only input → `Provide at least one spec ID`; a start from another branch → `Manual runs must be started from the default branch`. Add a static check that `inputs.spec_ids` appears in the workflow only as an `env` value.

### Implementation for User Story 3

- [X] T025 [US3] Extend `src/factory/github/workflows/speckit-sync/affected.py` for `workflow_dispatch`: read `SPEC_IDS`, split on whitespace, deduplicate in order, refuse empty input and non-default branches with the contract's messages, and set `mode=requested` with an empty `base` (data-model.md `Trigger context.requested_ids`, `Trigger context.ref_name`, `Affected set.mode`, `Affected set.base`); make sure the `affected` step in `speckit-sync.yml` passes `SPEC_IDS: ${{ inputs.spec_ids }}` through `env`.
- [X] T026 [US3] Run `python -m unittest discover -s tests -p test_sync_workflow.py`; fix until the US3 tests pass.

**Checkpoint**: Manual starts work and are safe.

---

## Phase 6: User Story 4 - Prepare installs and upgrades the sync workflow; the help explains it (Priority: P3)

**Goal**: Prepare installs and upgrades the workflow and its folder as one unit; the companion page explains how the workflow works; the help explains setup, secret, cost and troubleshooting.

**Independent Test**: `tests/test_prepare.py` shows the unit outcomes of [contracts/prepare-workflow-units.md](contracts/prepare-workflow-units.md) "Tests"; the companion page has its flowcharts and absolute help links; the help page covers every FR-031 topic and is reachable from `docs/README.md`.

### Tests for User Story 4 ⚠️

- [X] T027 [P] [US4] In `tests/test_prepare.py`, replace the placeholder expectations (`BUNDLED`, line ~25) with the bundle read from `src/factory/github/workflows/` and add the unit cases of [contracts/prepare-workflow-units.md](contracts/prepare-workflow-units.md) "Unit decisions" and "Tests" (data-model.md `Workflow unit.files`, `Workflow unit.blocker`): the old placeholder bytes (`git show HEAD:src/factory/github/workflows/speckit-sync.yml`, embedded as a constant) with a matching record → workflow `upgraded`, folder files `installed`; an edited placeholder → every file `skipped-modified`, naming the placeholder, nothing written; one installed helper edited → the others `skipped-modified` naming it, and with force the helper `overwritten` and the others `upgraded`/`unchanged`; a hand-written `speckit-sync/README.md` → `skipped-untracked` for the unit, also with force; a deleted folder file → `installed`, the rest `unchanged`; a folder file no longer bundled → `retired`, not blocking; a workflow without a folder behaves as before; an injected interruption between two files of a unit leaves it partly written and the next run completes it (SC-008).
- [X] T028 [P] [US4] In `tests/test_extension.py`, replace the placeholder test with: the `sync.yml` declaration (one `command` step `speckit.factory.status`, `capture: true`); Prepare's `resources` include every file under `src/factory/github/workflows/` and nothing missing; the companion page `src/factory/github/workflows/speckit-sync/README.md` has at least three Mermaid blocks, each starting with `%%{init: {"flowchart": {"curve": "linear"}}}%%`, every help link is an absolute `https://github.com/markusheiliger/speckit-factory/blob/main/docs/` URL, and no relative link leaves the folder; links to `docs/scenarios/sync-status-in-ci.md` from `docs/README.md` and the other updated pages resolve. Update the placeholder reference in `tests/test_graduate_workflow.py` (line ~472).

### Implementation for User Story 4

- [X] T029 [US4] Implement unit decisions in `src/factory/workflows/prepare.py` per [contracts/prepare-workflow-units.md](contracts/prepare-workflow-units.md) "Unit decisions" and [R16](research.md#r16-prepare-installs-a-workflow-and-its-folder-as-one-unit) (data-model.md `Workflow unit.files`, `Workflow unit.blocker`): group bundle keys and manifest paths into units; decide every file first without writing; if a file decides `skipped-modified` or `skipped-untracked`, report every would-be-written file with that action and the reason "Not written because <path> …; left unchanged."; otherwise publish each file; keep `retired` and force behavior; no new action.
- [X] T030 [US4] Add every bundle file to `speckit.factory.prepare` `resources` in `src/factory/extension.yml` by explicit path (`github/workflows/speckit-sync/README.md`, `affected.py`, `apply.py`, `evaluate.py`, `versions.py`), and update the bundle description in `src/factory/commands/prepare.md` (step ~42) to cover workflow folders.
- [X] T031 [US4] Write the companion page `src/factory/github/workflows/speckit-sync/README.md` per [contracts/sync-github-workflow.md](contracts/sync-github-workflow.md) "Companion page" (FR-032, constitution v2.6.1): triggers; finding affected specs; versions and sources with the repository-variable overrides; evaluation (`evaluate.py` modes, `sync.py`, batches); applying corrections and the corrections pull request; failure messages by job; Mermaid flowcharts with straight connectors of the whole run, the `affected.py` decisions and the `apply.py` decisions; links to the help as absolute repository URLs; current behavior only.
- [X] T032 [US4] Create `docs/scenarios/sync-status-in-ci.md`, the help page for the sync workflow (FR-031, plan documentation impact), setup and operation only: what it does and when it runs in a few sentences, linking to the companion page by absolute URL for how it works; the files that must be committed (including `.github/workflows/speckit-sync/`); configuration (install-source templates and repository-variable overrides); creating `COPILOT_GITHUB_TOKEN` (fine-grained personal access token with the Copilot Requests permission); permissions per job; cost (one Copilot session per run or per 50 specs) and the job time limit for very large runs, with manual subsets as the fallback (R10); automatic tool approval and what it means for spec content; default branch only; correction commits start no other workflows; the "Status corrections (Spec Kit sync)" pull request and the "Allow GitHub Actions to create and approve pull requests" setting; troubleshooting by failure message; links to `../commands/status.md` and `../commands/prepare.md`; and a Mermaid flowchart starting with `%%{init: {"flowchart": {"curve": "linear"}}}%%` of the shipped Spec Kit workflow `sync.yml`: the batches, its Status command step and its outcomes.
- [X] T033 [P] [US4] Update `docs/scenarios/github-actions-workflows.md`: what the bundled sync workflow does, that it is installed with its `speckit-sync/` folder, and a link to the new page for setup.
- [X] T034 [P] [US4] Update `docs/commands/prepare.md`: replace "the current release bundles one placeholder" with a short description of `speckit-sync.yml` and its folder with a link to the new page, and describe workflow units (a workflow and its same-named folder are installed, upgraded or kept together; the report names the blocking file).
- [X] T035 [P] [US4] Add the new scenario to the scenario list in `docs/README.md`.
- [X] T036 [P] [US4] Update the "Verify the result" list in `docs/install.md`: `.specify/extensions/factory/workflows/` also contains `sync.yml` and `sync.py`.
- [X] T037 [P] [US4] Add one sentence to `docs/commands/status.md` linking to the new page (Status also runs in CI on the default branch).
- [X] T038 [P] [US4] Add one link to the new page in `docs/scenarios/track-spec-status.md` (keeping the default branch current without local hooks).
- [X] T039 [P] [US4] Update "Run the tests" in `CONTRIBUTING.md` per the plan's documentation impact: describe `tests/test_sync.py` (real Spec Kit CLI, stand-in Copilot `tests/fake_copilot.py`, skipped without `specify`) and `tests/test_sync_workflow.py` (static checks of `speckit-sync.yml`, helpers run directly with stub `gh` and `specify`, temporary git repositories and a local bare remote; no Copilot, no shell); add the rule for bundled workflow helpers (standard library only, no imports of sibling helpers so no `__pycache__` reaches the bundle, every value through the environment or arguments); extend the `test_prepare.py` sentence with workflow units.
- [X] T040 [US4] Run `python -m unittest discover -s tests -p test_prepare.py`, `-p test_extension.py` and `-p test_graduate_workflow.py`; fix until the US4 tests pass.

**Checkpoint**: Prepare delivers the workflow unit, the companion page explains it, the help covers setup.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Contract review, full validation on both platforms, consumer checks and the live run

- [X] T041 Review `src/factory/github/workflows/speckit-sync.yml`, the four helpers, `src/factory/workflows/sync.py` and `prepare.py` against the three contracts: every failure prefix in [contracts/sync-github-workflow.md](contracts/sync-github-workflow.md) "Failure messages", the run summary layout, FR-006 (no ID or file name reaches a shell or script text), SC-007 (no step longer than one command), no helper imports a sibling, and the companion page matches the final behavior.
- [X] T042 Run the full suite `python -m unittest discover -s tests` on Windows and on Linux (WSL copy in `/tmp` per quickstart prerequisites); confirm no `__pycache__` appears under `src/factory/github/`; record the results in the "Recorded results" table of `specs/017-speckit-sync-status/quickstart.md`.
- [ ] T043 Manual: run consumer checks C1–C3 of `specs/017-speckit-sync-status/quickstart.md` on Windows and WSL in disposable Spec Kit projects (never in this repository), and record the results there.
- [ ] T044 Manual: run live checks L1–L10 of `specs/017-speckit-sync-status/quickstart.md` in a disposable GitHub repository with the secret and the pull-request setting, and record the results there (FR-030 live run).
- [X] T045 Delete the prototype project `%TEMP%\syncproto-eb8b4d` and any other temporary projects created for this feature.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Setup; blocks all user stories, because the helper folder (US1) must not break Prepare's bundle loading.
- **US1 (Phase 3)**: depends on Foundational. The MVP.
- **US2 (Phase 4)**: depends on T015 (`evaluate.py`) and T017 (the rewritten workflow), which it extends.
- **US3 (Phase 5)**: depends on T014 (`affected.py`) and T017.
- **US4 (Phase 6)**: unit tests and decisions (T027, T029) depend on T006 and on the folder existing (T014–T016, T021); the companion page (T031) depends on US1–US3 behavior; docs T033–T039 can start once US1 is settled.
- **Polish (Phase 7)**: depends on all stories.

### Within Each User Story

- Tests first; confirm they fail.
- Port each inline step into its helper (T014, T015, T016) **before** T017 rewrites `speckit-sync.yml`. The inline version (not in git history; `HEAD` holds the old placeholder) is saved in the session workspace as `speckit-sync.inline.yml`; T021 and T022 port `versions` and the install steps from that copy.
- Tasks on `speckit-sync.yml` run in order: T017 → T022 → T025.
- Tasks on `tests/test_sync_workflow.py` run in order: T002 → T008 → T009 → T010 → T011 → T019 → T020 → T024.
- Tasks on `prepare.py` run in order: T006 → T029; on `tests/test_prepare.py`: T005 → T027.
- `evaluate.py`: T015 → T022; `affected.py`: T014 → T025.

### Parallel Opportunities

- T002, T004 and T005.
- US1: T014, T015 and T016 (different helper files).
- US2: T021 alongside T019/T020.
- US4: T027 and T028; docs T033–T039.

---

## Parallel Example: User Story 1

```text
Task: "Create affected.py (push mode)" (T014)
Task: "Create evaluate.py (secret, ids, report)" (T015)
Task: "Create apply.py (converted from bash)" (T016)
```

## Parallel Example: User Story 4

```text
Task: "Prepare unit tests in tests/test_prepare.py" (T027)
Task: "Resources and companion page checks in tests/test_extension.py" (T028)
Task: "Update docs/commands/prepare.md" (T034)
Task: "Update docs/install.md" (T036)
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 and Phase 2 (Prepare accepts workflow folders).
2. Phase 3 (US1): helpers for detection, evaluation reports and applying; the workflow rewritten
   with one-command steps. Until US2 lands, `evaluate` has no version checks, so the MVP is
   validated with the automated tests only.
3. **Stop and validate** with `test_sync.py` and `test_sync_workflow.py`.

### Incremental Delivery

1. US1 → automated validation.
2. US2 → versions, installation and checks; the workflow is now runnable in a real repository.
3. US3 → manual starts.
4. US4 → Prepare units, companion page and help; then Polish with the consumer checks and the
   live run.

---

## Notes

- Never install Factory or run its hooks in this repository; consumer checks and the live run use
  disposable projects and repositories.
- Docs describe current behavior only. The companion page is the single authoritative description
  of how the workflow works; the help page links to it.
- Commit only when the user asks.

# Contract: `speckit-sync.yml` (bundled GitHub Actions workflow)

Installed by Prepare as `.github/workflows/speckit-sync.yml` and replaces the placeholder under
the same file name (FR-028). It is installed together with its folder
`.github/workflows/speckit-sync/` as one unit ([prepare-workflow-units.md](prepare-workflow-units.md)).
The data shapes are in [data-model.md](../data-model.md).

## Workflow folder

| File | Used by | Purpose |
|---|---|---|
| `affected.py` | `detect` | Affected spec IDs ([R8](../research.md#r8-which-commits-a-push-run-compares), [R9](../research.md#r9-finding-affected-specs)) |
| `versions.py` | `detect` | Recorded versions, install sources, batches, timeout ([R5](../research.md#r5-where-the-versions-are-recorded), [R10](../research.md#r10-batches-and-timeouts)) |
| `evaluate.py` | `evaluate` | Modes `secret`, `speckit`, `factory`, `ids`, `report` (below) |
| `apply.py` | `apply` | Commit, push with one retry, corrections pull request ([R11](../research.md#r11-committing-the-corrections)) |
| `README.md` | people | Companion page: how the workflow works, with Mermaid flowcharts (FR-032) |

Rules for every helper:
- Python 3 standard library only; run as `python3 .github/workflows/speckit-sync/<helper>.py
  [mode]` from the repository root. No helper imports another one (R13).
- Every value arrives through `env` (named below) or fixed arguments; no `${{ }}` expression is
  ever placed in a `run:` line except the helper path and mode (FR-006).
- Step outputs are written to `$GITHUB_OUTPUT`, summary sections to `$GITHUB_STEP_SUMMARY`.
  Failures print `::error::<message>` with the exact prefixes below and exit 1.
- External programs (`git`, `gh`, `specify`) are called with argument lists, never through a
  shell.

Every workflow step is a single command (SC-007): a `uses:` action, a helper call, or one
program call such as `npm install -g @github/copilot` or `pipx install "$SPECKIT_RESOLVED"`.

## Header

```yaml
name: Spec Kit sync
on:
  push:
  workflow_dispatch:
    inputs:
      spec_ids:
        description: Spec IDs to evaluate, separated by spaces
        required: true
        type: string
permissions: {}
concurrency:
  group: speckit-sync-${{ github.ref }}
  cancel-in-progress: false
env:
  SPECKIT_SOURCE: ${{ vars.SPECKIT_SOURCE || 'git+https://github.com/github/spec-kit.git@v{version}' }}
  FACTORY_SOURCE: ${{ vars.FACTORY_SOURCE || 'https://github.com/markusheiliger/speckit-factory/releases/download/v{version}/speckit-factory.zip' }}
```

- **Triggers**: exactly `push` (no branch or path filters, see
  [R7](../research.md#r7-triggers-and-the-default-branch)) and `workflow_dispatch`. There is no
  `pull_request`, `pull_request_target` or `schedule`.
- **Templates**: the two `env` entries are the only install-source templates. Each one names a
  repository variable of the same name.
- **No `strategy.matrix`** in any job.

## Job `detect`

- **Runs when**: `github.event_name == 'workflow_dispatch' || github.ref_name == github.event.repository.default_branch`.
- **Permissions**: `contents: read`, `actions: read`.
- **Steps**:
  1. `actions/checkout` with `fetch-depth: 0`.
  2. **`affected`**: `affected.py`. Inputs are passed only through `env`:
     `EVENT_NAME`, `REF_NAME`, `DEFAULT_BRANCH`, `BEFORE`, `AFTER`, `SPEC_IDS` (dispatch input),
     `GH_TOKEN`, `REPOSITORY` and `RUN_ID`. It writes the affected set as JSON outputs
     (`spec_ids`, `unsafe_ids`, `count`, `mode`, `base`). It fails on:
     - a manual start from another branch: `Manual runs must be started from the default branch
       (<default>).`
     - an empty manual ID list;
     - an invalid `spec-locations.json`.
  3. **`versions`**: `versions.py`, with `SPECKIT_SOURCE`, `FACTORY_SOURCE` and `COUNT` from
     `env`. Runs only when `count > 0`. Writes the outputs
     `speckit_version`, `speckit_from`, `factory_version`, `factory_committed`, `speckit_source`,
     `factory_source` and `timeout_minutes` (`min(360, 15 + 15 × batches)`,
     [R10](../research.md#r10-batches-and-timeouts)). It fails on a missing or conflicting record,
     or on `0.0.0` without committed files. Each error names the file and the fix (FR-009, FR-012).
- **Outputs**: the values from steps 2 and 3.

## Job `evaluate`

- **Needs**: `detect`.
- **Runs when**: `needs.detect.outputs.count != '0'`.
- **Permissions**: `contents: read`.
  `timeout-minutes: ${{ fromJSON(needs.detect.outputs.timeout_minutes) }}`.
- **Environment**: `COPILOT_GITHUB_TOKEN: ${{ secrets.COPILOT_GITHUB_TOKEN }}` and
  `COPILOT_ALLOW_ALL: "true"`, set only on the steps that need them.
- **Steps**, in order:
  1. `actions/checkout` (same commit, `fetch-depth: 1`, `persist-credentials: false`), so the
     helpers are available.
  2. **`secret`**: `evaluate.py secret`. Fails when `COPILOT_GITHUB_TOKEN` is empty, with
     `::error::The repository secret COPILOT_GITHUB_TOKEN is not set. See https://github.com/markusheiliger/speckit-factory/blob/main/docs/scenarios/sync-status-in-ci.md`.
     The link is absolute because `docs/` isn't distributed. Nothing has been installed at this
     point (FR-025).
  3. `actions/setup-node` (Node 22), then `npm install -g @github/copilot`.
  4. `pipx install "$SPECKIT_RESOLVED"` with the resolved Spec Kit source, passed through `env`.
     Then **`speckit`**: `evaluate.py speckit` checks that `specify --version` reports
     `SPECKIT_VERSION`; otherwise it fails with
     `Spec Kit <installed> was installed, but the project records <recorded>`.
  5. **`factory`**: `evaluate.py factory`, with `FACTORY_VERSION`, `FACTORY_COMMITTED` and
     `FACTORY_RESOLVED` from `env`:
     - Committed files present: copy `.specify/extensions/factory` to `$RUNNER_TEMP` and run
       `specify extension add --dev <copy> --force`.
     - Committed files missing: run `specify extension add factory --from "$FACTORY_RESOLVED"`,
       adding `--force` when `.registry` lists Factory.
     - Afterwards, `.specify/extensions/factory/workflows/sync.yml` must exist (else `The installed
       Factory has no sync workflow`: upgrade Factory and commit the extension files), and the
       registry version must equal `factory_version` (else `Factory <installed> was installed, but
       the project records <recorded>`).
     - Writes the step output `factory_from` (`committed` or `installed`) and appends the line
       "Factory: reinstalled from the committed files" or "Factory: installed from
       `<resolved source>`" to the summary (FR-014).
  6. **`ids`**: `evaluate.py ids` writes `$RUNNER_TEMP/ids.json`
     ([sync-speckit-workflow.md](sync-speckit-workflow.md) "Input") from `env`:
     - `SPEC_IDS`, `UNSAFE_IDS`: the `detect` outputs (JSON lists) → `spec_ids`, `unsafe_ids`;
     - `SPECKIT_VERSION`, `SPECKIT_FROM`, `FACTORY_VERSION`: the `detect` outputs →
       `versions.speckit`, `versions.speckit_from`, `versions.factory`;
     - `FACTORY_FROM`: the `factory` step output → `versions.factory_from`;
     - `SPECKIT_RESOLVED`, `FACTORY_RESOLVED`: the `detect` outputs `speckit_source` and
       `factory_source` → `sources.speckit`, `sources.factory`.
  7. **`status`**:
     `python3 .specify/extensions/factory/workflows/sync.py --ids-file "$RUNNER_TEMP/ids.json" --out "$RUNNER_TEMP/sync"`.
     See [sync-speckit-workflow.md](sync-speckit-workflow.md).
  8. **`report`**: `evaluate.py report` runs with `if: always()` and does nothing when
     `$RUNNER_TEMP/sync/summary.md` doesn't exist. Otherwise it appends `summary.md` to
     `$GITHUB_STEP_SUMMARY` (so a failed batch, which `sync.py` reports only there, is shown) and,
     when `results.json` exists, prints one `::warning::` per `inconclusive` result and writes
     `corrections=true` if any result lists corrections. Without `results.json` it writes
     `corrections=false`. It never fails the job itself; the `status` step's exit code does.
  9. `actions/upload-artifact`, artifact name `speckit-sync`. It contains `corrections.patch` and
     `results.json`, and is uploaded only when `corrections` is `true`.
- **Outputs**: `corrections` (`true`/`false`).
- **Failure**: a failure of Spec Kit, Copilot or Status fails the job, and no artifact is
  uploaded, so `apply` doesn't run (FR-019).

## Job `apply`

- **Needs**: `[detect, evaluate]`.
- **Runs when**: `needs.evaluate.outputs.corrections == 'true'`.
- **Permissions**: `contents: write`, `pull-requests: write`. No other job has write access
  (FR-020, FR-026).
- **Steps**:
  1. `actions/checkout` of `default_branch` (`fetch-depth: 0`, `token: ${{ github.token }}`). The
     job references no secret and no other token, so its pushes start no workflow runs (FR-022).
  2. `actions/download-artifact` `speckit-sync`.
  3. **`commit`**: `apply.py`, with `DEFAULT_BRANCH`, `GH_TOKEN: ${{ github.token }}`,
     `REPOSITORY` and the artifact folder from `env`:
     - Set the committer to `github-actions[bot]`
       (`41898282+github-actions[bot]@users.noreply.github.com`).
     - Run `git apply --check`, then `git apply`, on `corrections.patch`.
     - Make sure only spec-location paths are staged: `git diff --cached --name-only` must equal
       `results.json` `corrections`.
     - Commit with the message `Update spec Status (Spec Kit sync)`, then push to
       `default_branch`.
     - On `moved` or `refused`, follow the apply attempt in [data-model.md](../data-model.md).
     - Pull requests are handled with `gh pr list/create/edit/view`.
     - Appends the outcome to the summary: the commit SHA, or the pull request URL.

## Run summary

The summary contains:
- the resolved versions, where each came from, and the sources (`not needed` when unused);
- whether Factory came from the committed files or was installed (FR-014);
- one table row per requested spec: ID, outcome, previous → resulting, detail;
- a separate **Dependent corrections** table;
- the apply outcome.

## Failure messages (exact prefixes, tested)

| Condition | Job | Message starts with |
|---|---|---|
| Manual start from another branch | detect | `Manual runs must be started from the default branch` |
| Manual start without IDs | detect | `Provide at least one spec ID` |
| Invalid `spec-locations.json` | detect | `Cannot use .specify/factory/spec-locations.json:` |
| No Spec Kit version | detect | `No Spec Kit version is recorded` |
| No Factory version | detect | `Factory is not recorded in .specify/extensions/.registry` |
| Factory records disagree | detect | `Factory versions disagree` |
| `0.0.0` without committed files | detect | `Factory 0.0.0 is a development build` |
| Missing secret | evaluate | `The repository secret COPILOT_GITHUB_TOKEN is not set` |
| Installed Spec Kit differs from the record | evaluate | `Spec Kit ` … `was installed, but the project records` |
| Installed Factory lacks `sync.yml` | evaluate | `The installed Factory has no sync workflow` |
| Installed Factory differs from the record | evaluate | `Factory ` … `was installed, but the project records` |
| Branch moved twice or patch no longer applies | apply | `The default branch moved during the run; re-run the workflow` |
| Pull request can't be created | apply | `Cannot open the Status corrections pull request` |

## Companion page `speckit-sync/README.md`

Required content (FR-032, constitution v2.6.1), checked by tests where noted:
- **Sections**: triggers; finding affected specs (`affected.py`); versions and sources
  (`versions.py`, the repository-variable overrides); evaluation (`evaluate.py` modes, `sync.py`,
  batches); applying corrections (`apply.py`, retry, corrections pull request); failure messages
  (the table above, by job).
- **Flowcharts** (tested: at least three Mermaid blocks, each starting with
  `%%{init: {"flowchart": {"curve": "linear"}}}%%`): the whole run (detect → resolve versions →
  evaluate → apply), the decisions in `affected.py` (manual or push, base commit order, location
  changes, nearest `spec.md`), and the decisions in `apply.py` (apply check, push, moved, refused,
  pull request).
- **Links** (tested): every link to the help is an absolute
  `https://github.com/markusheiliger/speckit-factory/blob/main/docs/...` URL; no relative link
  leaves the folder.
- **Current behavior only**: no history, no plans.

# `/speckit-factory-prepare`

Back to the [help overview](../README.md). Used in the scenario
[Add Factory's GitHub Actions workflows](../scenarios/github-actions-workflows.md).

Prepare installs the GitHub Actions workflows bundled with Factory into your project's
`.github/workflows/` folder and safely upgrades them in later runs. Installing or upgrading the
extension never changes `.github/workflows/`; run Prepare when you want the bundled workflows.

The current release bundles one placeholder, `speckit-sync.yml`. It runs only when started
manually, requests no repository permissions and performs no synchronization or deployment.

## Invocation

```text
/speckit-factory-prepare
```

Prepare takes no parameters and asks no questions.

## Prerequisites

- Spec Kit 1.4.8 or later with `specify` on `PATH`, Python 3 as `python3`, and Git. Copilot CLI is
  not needed.
- Run it from the repository root of an initialized Spec Kit project.
- A skills layout that copies command resources into the generated skill, such as Copilot with
  `--skills`. Markdown, TOML and other non-skill layouts get no resource copies, so Prepare cannot
  find its workflow there.

## How it runs

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start(["/speckit-factory-prepare"]) --> preflight["Preflight: skill resources, specify, python3, repository root"]
    preflight -->|check fails| stopped(["Stopped: nothing run"])
    preflight --> apply["apply: decide and write each workflow file"]
    apply -->|error| failed(["Failed: run ID and error"])
    apply --> validate["validate: check the JSON report"]
    validate -->|invalid report| failed
    validate -->|valid report| done(["Completed: one result per file"])
```

The bundled workflow `workflows/prepare.yml` runs once from the generated skill folder with
`specify workflow run <path> --json`. It has two shell steps and no agent steps: `apply` runs the
bundled `prepare.py`, which makes every decision and file change and prints one JSON report, and
`validate` checks that report. Prepare reads the outcome from
`.specify/workflows/runs/<run_id>/state.json`; it never inspects or writes workflow files itself.

Bundled sources live in the extension's `github/` folder, which mirrors your `.github/`. Prepare
processes only `github/workflows/`.

For each bundled or previously installed workflow file, `apply` decides as follows:

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    file["Workflow file"] --> bundled{"Still bundled?"}
    bundled -->|no| retired(["retired"])
    bundled -->|yes| exists{"Exists in .github/workflows?"}
    exists -->|no| installed(["installed"])
    exists -->|yes| recorded{"Written by Prepare?"}
    recorded -->|no| untracked(["skipped-untracked"])
    recorded -->|yes| edited{"Changed since Prepare wrote it?"}
    edited -->|yes| modified(["skipped-modified"])
    edited -->|no| current{"Matches the bundle?"}
    current -->|yes| unchanged(["unchanged"])
    current -->|no| upgraded(["upgraded"])
```

## Results

Prepare reports each file once, sorted by path, with an action and a reason:

| Action | Meaning | What to do |
|---|---|---|
| `installed` | The destination was missing; the bundled file was written and recorded. | Review and commit it. |
| `upgraded` | The file still matched what Prepare last wrote and the bundle changed; it was replaced. | Review and commit it. |
| `unchanged` | The file already matches the bundle; nothing was written. | Nothing. |
| `skipped-modified` | The file was changed locally after Prepare wrote it, or is not a regular file; it was kept. | Merge the bundled version by hand if you want it. |
| `skipped-untracked` | A file Prepare did not write already exists there, even with identical content; it was kept and is not managed. | To let Prepare manage it, move or remove it and run Prepare again. |
| `retired` | Prepare wrote it earlier but the bundle no longer ships it; it was neither deleted nor recreated. | Delete it if you no longer need it. |

Prepare only changes local files. It never commits, pushes or changes GitHub settings.

## Ownership and recovery

- `.specify/factory/prepare/manifest.json` records the path and SHA-256 hash of each workflow
  Prepare wrote. It lives in your project, so it survives extension upgrades. Commit it together
  with the workflows. A malformed manifest stops the run before any workflow is written.
- Files are written atomically, one at a time, and the manifest is updated after each write.
  If a run is interrupted, the next run recognizes a file it had already published and records
  it; anything else is discarded and classified normally. A replaced file is never adopted only
  because its content matches.
- `prepare.lock` prevents two Prepare runs at once. Prepare cannot stop other tools from editing
  the same files during a run.
- Prepare needs a local file system with hard links and atomic replacement; otherwise it stops
  with an explicit error.

## Failures

Prepare reports the run ID, the status and the error. Once the cause is fixed, run Prepare again:
files written before the failure stay recorded, and an interrupted write is recovered or
discarded.

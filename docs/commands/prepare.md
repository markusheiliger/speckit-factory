# `/speckit-factory-prepare`

Back to the [help overview](../README.md). Used in the scenario
[Add Factory's GitHub Actions workflows](../scenarios/github-actions-workflows.md).

Prepare installs the GitHub Actions workflows bundled with Factory into your project's
`.github/workflows/` folder and safely upgrades them in later runs. Installing or upgrading the
extension never changes `.github/workflows/`; run Prepare when you want the bundled workflows.

The current release bundles `speckit-sync.yml` and its folder `speckit-sync/`. The workflow keeps the
`Status` of the specs on the default branch current; see
[Keep spec Status current in CI](../scenarios/sync-status-in-ci.md) for its setup.

A workflow and its same-named folder form a unit: Prepare installs, upgrades or keeps them together.
If any file of the unit is kept (`skipped-modified` or `skipped-untracked`), no file of that unit is
written, and each file that would have been written reports the same action with the reason
`Not written because <path> …; left unchanged.`, naming the file that blocked it.

## Invocation

```text
/speckit-factory-prepare [force]
```

| Argument | Effect |
|---|---|
| none | Install missing workflows and upgrade unmodified ones; files you changed are kept. |
| `force` | Also replace workflows Prepare wrote earlier and you changed since, with the bundled versions. See [Force mode](#force-mode). |

Any other argument, such as `Force` or `--force`, stops Prepare before it runs anything and shows
the usage. Prepare asks no questions; the `force` argument is your confirmation.

Running the bundled workflow directly with `specify workflow run` behaves the same: its optional
input `force` accepts exactly `true` or `false` and defaults to `false`. Spec Kit rejects any other
value before the run starts. Its optional input `python` names the interpreter for its steps; it
accepts only the candidate values Prepare selects from (see [Python](../README.md#python)) and
defaults to `python3`.

## Prerequisites

- Spec Kit 1.4.8 or later with `specify` on `PATH`, a working Python 3 (see
  [Python](../README.md#python)), and Git. Copilot CLI is not needed.
- Run it from the repository root of an initialized Spec Kit project.
- A skills layout that copies command resources into the generated skill, such as Copilot with
  `--skills`. Markdown, TOML and other non-skill layouts get no resource copies, so Prepare cannot
  find its workflow there.

## How it runs

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start(["/speckit-factory-prepare [force]"]) --> args{"Argument"}
    args -->|other text| usage(["Stopped: usage shown, nothing run"])
    args -->|none or force| preflight["Preflight: skill resources, specify, Python 3 selection, repository root"]
    preflight -->|check fails| stopped(["Stopped: nothing run"])
    preflight --> apply["apply: decide and write each workflow file<br/>force adds --input force=true"]
    apply -->|error| failed(["Failed: run ID and error"])
    apply --> validate["validate: check the JSON report"]
    validate -->|invalid report| failed
    validate -->|valid report| done(["Completed: interpreter, force mode and one result per file"])
```

The bundled workflow `workflows/prepare.yml` runs once from the generated skill folder with
`specify workflow run <path> --input python=<selected interpreter> --json`, adding
`--input force=true` in force mode. It has two shell
steps and no agent steps: `apply` runs the bundled `prepare.py`, which makes every decision and
file change and prints one JSON report, and `validate` checks that report, including that it
states the same force mode as the run and lists `overwritten` only in force mode. Prepare reads
the outcome from `.specify/workflows/runs/<run_id>/state.json`; it never inspects or writes
workflow files itself.

Bundled sources live in the extension's `github/` folder, which mirrors your `.github/`. Prepare
processes only `github/workflows/`: its workflow files and, for each, an optional same-named folder
of files the workflow uses.

For each bundled or previously installed file, `apply` decides as follows, then applies the unit
rule above:

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    file["Workflow file"] --> bundled{"Still bundled?"}
    bundled -->|no| retired(["retired"])
    bundled -->|yes| exists{"Exists in .github/workflows?"}
    exists -->|no| installed(["installed"])
    exists -->|yes| recorded{"Written by Prepare?"}
    recorded -->|no| untracked(["skipped-untracked"])
    recorded -->|yes| regular{"Regular file?"}
    regular -->|no| notregular(["skipped-modified"])
    regular -->|yes| edited{"Changed since Prepare wrote it?"}
    edited -->|yes| force{"Force mode?"}
    force -->|no| modified(["skipped-modified"])
    force -->|yes| same{"Matches the bundle?"}
    same -->|yes| realigned(["unchanged, record updated"])
    same -->|no| overwritten(["overwritten"])
    edited -->|no| current{"Matches the bundle?"}
    current -->|yes| unchanged(["unchanged"])
    current -->|no| upgraded(["upgraded"])
```

A file that changes between this decision and the write is kept and reported `skipped-modified`
(changed during the run); a file that appears before an install is kept and reported
`skipped-untracked`. Both apply with and without force.

## Results

Prepare reports the Python interpreter it used and where it came from (for example
`Python: python (PATH)`), whether force mode was used, then each file once, sorted by path, with an
action and a reason:

| Action | Meaning | What to do |
|---|---|---|
| `installed` | The destination was missing; the bundled file was written and recorded. | Review and commit it. |
| `upgraded` | The file still matched what Prepare last wrote and the bundle changed; it was replaced. | Review and commit it. |
| `unchanged` | The file already matches the bundle; nothing was written. In force mode this includes a file you had edited to match the bundle exactly; only its record was updated. | Nothing. |
| `overwritten` | Force mode only: the file was changed locally after Prepare wrote it; your changes were replaced with the bundled version and no copy was kept. | Review with `git diff`; recover changes you still need from version control. |
| `skipped-modified` | The file was changed locally after Prepare wrote it, is not a regular file, or changed during the run; it was kept. | Merge the bundled version by hand, or for a locally changed file, use [force mode](#force-mode). |
| `skipped-untracked` | A file Prepare did not write already exists there, even with identical content; it was kept and is not managed. | To let Prepare manage it, move or remove it and run Prepare again. |
| `retired` | Prepare wrote it earlier but the bundle no longer ships it; it was neither deleted nor recreated. | Delete it if you no longer need it. |

Prepare only changes local files. It never commits, pushes or changes GitHub settings.

## Force mode

`/speckit-factory-prepare force` resets workflows Prepare wrote earlier to the bundled versions,
discarding your local changes to them. Prepare keeps no backup, so before you use it:

1. Commit or stash your local changes to `.github/workflows/`.
2. Run `/speckit-factory-prepare force`.
3. Review the files reported as `overwritten` with `git diff`, then commit them together with
   `.specify/factory/prepare/manifest.json`.

Force mode never touches anything else: files Prepare did not write (even with identical content),
paths that are not regular files, files that change during the run, and retired files are handled
exactly as without force, and no new files are recorded as Prepare-managed.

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

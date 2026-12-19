# Spec Kit sync workflow

`speckit-sync.yml` keeps the `Status` of the specs on the default branch current. After every push
to the default branch it runs Spec Kit Factory's Status command on the specs that push changed,
in a headless Copilot session, with the Spec Kit and Factory versions the repository records, and
commits the corrections. It can also be started by hand for named specs.

This page describes how the workflow and the helpers in this folder work. Setup (the
`COPILOT_GITHUB_TOKEN` secret, the repository settings, cost and troubleshooting) is in the help:
[Keep spec Status current in CI](https://github.com/markusheiliger/speckit-factory/blob/main/docs/scenarios/sync-status-in-ci.md).

| File | Used by | Does |
|---|---|---|
| `affected.py` | job `detect` | Finds the specs to evaluate. |
| `versions.py` | job `detect` | Resolves the recorded versions, the install sources and the time limit. |
| `evaluate.py` | job `evaluate` | Checks the secret, checks the installs, writes the spec IDs, reports the results. |
| `apply.py` | job `apply` | Commits the corrections, or opens the corrections pull request. |

Each workflow step is one action or one command. The helpers use only the Python standard library,
read every value from the environment, and call `git`, `gh` and `specify` with argument lists, never
through a shell. Spec IDs never appear in a command line or script.

## The whole run

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start["push or manual start"] --> gate{"default branch<br/>or manual start?"}
    gate -- no --> skip["nothing runs"]
    gate -- yes --> affected["detect: affected.py"]
    affected --> any{"any spec?"}
    any -- no --> done["run ends"]
    any -- yes --> versions["detect: versions.py"]
    versions --> secret["evaluate: evaluate.py secret"]
    secret --> install["install Copilot CLI and Spec Kit<br/>evaluate.py speckit"]
    install --> factory["evaluate.py factory"]
    factory --> ids["evaluate.py ids"]
    ids --> status["sync.py: Status in batches of 50"]
    status --> report["evaluate.py report"]
    report --> corrections{"corrections?"}
    corrections -- no --> done
    corrections -- yes --> apply["apply: apply.py"]
    apply --> done
```

| Job | Permissions | Runs when |
|---|---|---|
| `detect` | `contents: read`, `actions: read` | A manual start, or a push to the default branch. |
| `evaluate` | `contents: read` | `detect` found at least one spec. |
| `apply` | `contents: write`, `pull-requests: write` | `evaluate` produced corrections. |

Runs for the same branch never overlap; a new run waits for the previous one.

## Triggers

- **Push**: every push starts the workflow, but `detect` runs only for the default branch, so pushes
  to other branches end at once.
- **Manual start** (`workflow_dispatch`): the input `spec_ids` lists spec IDs separated by spaces,
  for example `specs/001-example 002-other`. Manual starts must use the default branch.

The commits the workflow makes use the job's own token, so they start no further workflow runs.

## Finding the affected specs

`affected.py` writes the outputs `spec_ids`, `unsafe_ids` (IDs with spaces or control characters,
which Status reports as inconclusive), `count`, `mode` and `base`.

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start["affected.py"] --> event{"manual start?"}
    event -- yes --> branch{"default branch?"}
    branch -- no --> refuse["fail: Manual runs must be started<br/>from the default branch"]
    branch -- yes --> given{"any ID given?"}
    given -- no --> empty["fail: Provide at least one spec ID"]
    given -- yes --> requested["mode requested:<br/>IDs as given, duplicates removed"]
    event -- no --> locations["read spec locations"]
    locations --> last{"last successful push run<br/>is an ancestor?"}
    last -- yes --> diff["compare with that commit"]
    last -- no --> before{"push has a<br/>previous commit?"}
    before -- yes --> diff
    before -- no --> all["mode all: every spec"]
    diff --> changed{"spec-locations.json<br/>changed?"}
    changed -- yes --> all
    changed -- no --> nearest["mode changed: for each changed file,<br/>the nearest folder with a spec.md"]
```

- **Spec locations**: `specs/` plus the `additional_roots` in `.specify/factory/spec-locations.json`.
  An invalid file fails the run. A folder that contains its own `.specify/` is another project and
  is skipped.
- **Base commit**: the head commit of this workflow's last successful push run on the default
  branch, when it is an ancestor of the pushed commit; otherwise the push's previous commit. Without
  either (a first push, or a force push whose previous commit is gone), every spec is evaluated.
- **Order**: IDs are sorted case-insensitively, so a run is reproducible.

## Versions and sources

`versions.py` reads the versions the repository records:

- **Spec Kit**: `version` in `.specify/integration.json`, else `speckit_version` in
  `.specify/init-options.json`.
- **Factory**: `extensions.factory.version` in `.specify/extensions/.registry`. When the extension
  files in `.specify/extensions/factory/` are committed, their `extension.yml` must record the same
  version, and they are used instead of a download. Version `0.0.0` (a development build) requires
  committed files.

The install sources are templates with `{version}`:

| Source | Default | Override |
|---|---|---|
| Spec Kit | `git+https://github.com/github/spec-kit.git@v{version}` | repository variable `SPECKIT_SOURCE` |
| Factory | the `speckit-factory.zip` of the matching release | repository variable `FACTORY_SOURCE` |

`versions.py` also sets the `evaluate` job's time limit: 15 minutes plus 15 per batch of 50 specs, at
most 360. The versions, their files and the sources appear in the run summary.

## Evaluation

The `evaluate` job checks out the pushed commit and then:

1. `evaluate.py secret` stops the run before anything is installed when the secret
   `COPILOT_GITHUB_TOKEN` is empty.
2. Installs Node.js 22, Copilot CLI and Spec Kit from the resolved source.
   `evaluate.py speckit` checks that `specify --version` is the recorded version.
3. `evaluate.py factory` reinstalls Factory from the committed files (from a copy, with
   `specify extension add --dev`) or installs it from the resolved source. It then checks that
   Factory ships the Spec Kit workflow `sync.yml` and that the installed version is the recorded one.
4. `evaluate.py ids` writes the spec IDs, the versions and the sources to `ids.json`.
5. `sync.py` (installed with Factory) runs the Spec Kit workflow `sync.yml`, which runs Factory's
   Status command in Copilot, once per batch of 50 specs. It writes `results.json`, `summary.md` and
   `corrections.patch`, which holds the changes inside the spec locations only. Copilot runs only in
   this step, with tools approved automatically; besides the secret check, it is the only step that
   receives the secret.
6. `evaluate.py report` adds the results to the run summary (also after a failed batch) and raises a
   warning for each inconclusive spec. When there are corrections, the next step uploads them for
   the `apply` job.

A failure in any of these steps fails the job, and nothing is committed.

## Applying the corrections

`apply.py` runs on a fresh checkout of the default branch.

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start["apply.py"] --> fetch["fetch the default branch"]
    fetch --> check{"patch applies?"}
    check -- no --> moved["fail: The default branch moved<br/>during the run"]
    check -- yes --> staged{"only the corrected<br/>spec files staged?"}
    staged -- no --> outside["fail: files outside<br/>the spec locations"]
    staged -- yes --> commit["commit as github-actions[bot]"]
    commit --> push{"push result"}
    push -- accepted --> pushed["summary: commit SHA"]
    push -- out of date, first time --> fetch
    push -- out of date again --> moved
    push -- refused by the branch --> branch["force-push<br/>speckit-sync/status-corrections"]
    branch --> pr{"open pull request?"}
    pr -- yes --> edit["update it"]
    pr -- no --> create["create it"]
    edit --> url["summary: pull request URL"]
    create --> url
    create -- not allowed --> nopr["fail: Cannot open the Status<br/>corrections pull request"]
```

- The commit message is `Update spec Status (Spec Kit sync)`.
- When branch protection refuses the push, the corrections go to the branch
  `speckit-sync/status-corrections` and the pull request "Status corrections (Spec Kit sync)", with
  the run summary as its body. Later runs update the same pull request.
- Creating the pull request needs the repository setting "Allow GitHub Actions to create and approve
  pull requests".

## Failure messages

| Job | Message starts with | Cause |
|---|---|---|
| `detect` | `Manual runs must be started from the default branch` | A manual start on another branch. |
| `detect` | `Provide at least one spec ID` | A manual start without IDs. |
| `detect` | `Cannot use .specify/factory/spec-locations.json:` | The spec locations file is invalid. |
| `detect` | `No Spec Kit version is recorded` | Neither version file is committed. |
| `detect` | `Factory is not recorded in .specify/extensions/.registry` | Factory is not installed in the committed project. |
| `detect` | `Factory versions disagree` | The registry and the committed `extension.yml` differ. |
| `detect` | `Factory 0.0.0 is a development build` | A development build without committed files. |
| `evaluate` | `The repository secret COPILOT_GITHUB_TOKEN is not set` | The secret is missing. |
| `evaluate` | `Spec Kit … was installed, but the project records …` | The Spec Kit source installs another version. |
| `evaluate` | `The installed Factory has no sync workflow` | The recorded Factory is older than the sync workflow. |
| `evaluate` | `Factory … was installed, but the project records …` | The Factory source installs another version. |
| `apply` | `The default branch moved during the run; re-run the workflow` | New commits conflict, or the branch moved twice. |
| `apply` | `The corrections change files outside the spec locations` | The patch touches other files. |
| `apply` | `Cannot push the Status corrections to` | The push failed for another reason, such as missing permissions. |
| `apply` | `Cannot open the Status corrections pull request` | The pull request setting is off, or the branch push failed. |

What to do for each message is in the help's
[troubleshooting section](https://github.com/markusheiliger/speckit-factory/blob/main/docs/scenarios/sync-status-in-ci.md#troubleshooting).

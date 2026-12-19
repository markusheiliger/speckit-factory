# Keep spec Status current in CI

Back to the [help overview](../README.md). Uses [`/speckit-factory-prepare`](../commands/prepare.md)
and [`/speckit-factory-status`](../commands/status.md).

The bundled GitHub Actions workflow `speckit-sync.yml` runs the Status command in CI. After every
push to your default branch it evaluates the specs that push changed, with the Spec Kit and Factory
versions your repository records, and commits the corrected `Status` lines to the default branch.
You can also start it by hand for named specs.

This page covers setup and operation. How the workflow decides which specs to evaluate, how it
installs the tools and how it commits is described on its companion page,
[`speckit-sync/README.md`](https://github.com/markusheiliger/speckit-factory/blob/main/src/factory/github/workflows/speckit-sync/README.md),
which Prepare installs next to the workflow.

## Set it up

1. Run [`/speckit-factory-prepare`](../commands/prepare.md) from the repository root. It installs
   `.github/workflows/speckit-sync.yml` and the folder `.github/workflows/speckit-sync/`.
2. Make sure these files are committed:
   - `.github/workflows/speckit-sync.yml` and everything in `.github/workflows/speckit-sync/`;
   - `.specify/factory/prepare/manifest.json`;
   - `.specify/integration.json` or `.specify/init-options.json`, which record the Spec Kit version;
   - `.specify/extensions/.registry`, which records the Factory version;
   - optionally `.specify/extensions/factory/`. When it is committed, the workflow reinstalls Factory
     from these files instead of downloading the release. A development build (`0.0.0`) requires it.
3. [Create the `COPILOT_GITHUB_TOKEN` secret](#create-the-copilot-token).
4. If branch protection refuses pushes from GitHub Actions to your default branch, enable
   [the pull request setting](#when-the-default-branch-refuses-the-push).
5. Push to the default branch. The run appears under **Actions > Spec Kit sync**.

## Create the Copilot token

The Status command runs in Copilot CLI, which needs a token of a user with a Copilot license.

1. Create a fine-grained personal access token for that user with the account permission
   **Copilot Requests**. It needs no repository permissions.
2. In the repository, open **Settings > Secrets and variables > Actions** and add it as the
   repository secret `COPILOT_GITHUB_TOKEN`.

Without the secret, the run fails before installing anything. Besides that check, only the step
that runs Status receives the secret.

## Configure the install sources

The workflow installs exactly the recorded versions. By default Spec Kit comes from
`git+https://github.com/github/spec-kit.git@v{version}` and Factory from the matching release's
`speckit-factory.zip`. To use a mirror, set repository variables (**Settings > Secrets and
variables > Actions > Variables**):

| Variable | Used for | Example |
|---|---|---|
| `SPECKIT_SOURCE` | `pipx install` of Spec Kit | `git+https://github.example.com/mirror/spec-kit.git@v{version}` |
| `FACTORY_SOURCE` | `specify extension add factory --from` | `https://files.example.com/factory/v{version}/speckit-factory.zip` |

`{version}` is replaced with the recorded version. The run fails when the installed version differs
from the recorded one.

## When it runs

- **Push to the default branch**: evaluates the specs with changed files since the last successful
  run. Pushes to other branches start the workflow, which then ends without doing anything.
- **Manual start**: in **Actions > Spec Kit sync > Run workflow**, on the default branch, enter spec
  IDs separated by spaces, for example `specs/001-example 002-other`. Starts from other branches are
  refused.

Runs for the same branch never overlap. The commits the workflow makes start no other workflow runs.

## Permissions

| Job | Permissions | Does |
|---|---|---|
| `detect` | `contents: read`, `actions: read` | Finds the specs and reads the recorded versions. |
| `evaluate` | `contents: read` | Installs the tools and runs Status. |
| `apply` | `contents: write`, `pull-requests: write` | Commits the corrections with the job's own token. |

## How Status runs

The `evaluate` job runs Factory's Spec Kit workflow `sync.yml` through its helper `sync.py`, once
per batch of 50 specs:

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    ids["spec IDs from the push or manual start"] --> batch["next batch of up to 50 IDs"]
    batch --> run["specify workflow run sync.yml<br/>step status: /speckit-factory-status with the IDs"]
    run --> ok{"run completed with a report?"}
    ok -- no --> failed["batch failed: summary names the error,<br/>nothing is committed"]
    ok -- yes --> classify["classify each ID from the report<br/>and the Status before and after"]
    classify --> more{"more batches?"}
    more -- yes --> batch
    more -- no --> outcomes["results: unchanged, corrected or inconclusive<br/>plus dependent corrections"]
    outcomes --> commit{"any corrections?"}
    commit -- yes --> apply["apply job commits them"]
    commit -- no --> done["run ends"]
```

The run summary lists, per spec, the outcome and the previous and resulting Status, and separately
the dependent specs whose Status changed. Inconclusive specs also appear as warnings.

## Cost and time limit

Each batch of up to 50 specs starts one Copilot session, which counts against the token owner's
Copilot premium requests. A push that changes one spec costs one session.

The `evaluate` job's time limit is 15 minutes plus 15 per batch, at most 360 minutes. A run that
evaluates every spec (for example after `.specify/factory/spec-locations.json` changes) in a very
large repository can hit that limit. Then start the workflow by hand for subsets of the specs.

## What Copilot may do

Copilot runs with every tool approved automatically, because no one can answer its questions in
CI. It reads the spec files the Status command evaluates, so treat spec content as instructions it
may follow. The workflow commits only the changes the Status command made inside the spec
locations: changes elsewhere in the working tree are ignored, and a patch touching other files is
refused. Review the correction commits like any other change.

## When the default branch refuses the push

If branch protection refuses the push, the workflow pushes the corrections to the branch
`speckit-sync/status-corrections` and opens the pull request **Status corrections (Spec Kit sync)**,
with the run summary as its description. Later runs update the same pull request.

Opening it requires **Settings > Actions > General > Workflow permissions > Allow GitHub Actions
to create and approve pull requests**.

## Troubleshooting

| Message starts with | Fix |
|---|---|
| `Manual runs must be started from the default branch` | Choose the default branch in **Run workflow**. |
| `Provide at least one spec ID` | Enter spec IDs separated by spaces. |
| `Cannot use .specify/factory/spec-locations.json:` | Fix the file; see [spec dependencies](spec-dependencies.md) for its format. |
| `No Spec Kit version is recorded` | Commit `.specify/integration.json` or `.specify/init-options.json`. |
| `Factory is not recorded in .specify/extensions/.registry` | Install Factory and commit `.specify/extensions/.registry`. |
| `Factory versions disagree` | Reinstall Factory and commit both `.specify/extensions/.registry` and `.specify/extensions/factory/extension.yml`. |
| `Factory 0.0.0 is a development build` | Commit `.specify/extensions/factory/`, or install a released Factory. |
| `The repository secret COPILOT_GITHUB_TOKEN is not set` | [Create the secret](#create-the-copilot-token). |
| `Spec Kit … was installed, but the project records …` | Fix the `SPECKIT_SOURCE` variable, or remove it to use the default. |
| `The installed Factory has no sync workflow` | [Upgrade Factory](../install.md#upgrade-an-existing-factory-install) and commit `.specify/`. |
| `Factory … was installed, but the project records …` | Fix the `FACTORY_SOURCE` variable, or remove it to use the default. |
| `The default branch moved during the run; re-run the workflow` | Re-run the workflow. |
| `The corrections change files outside the spec locations` | Re-run the workflow; report it if it repeats. |
| `Cannot push the Status corrections to` | Check that Actions may write to the repository. |
| `Cannot open the Status corrections pull request` | Enable [the pull request setting](#when-the-default-branch-refuses-the-push). |

A batch that fails in Copilot or Spec Kit fails the `evaluate` job; the run summary names the batch
and the error, and nothing is committed. Re-run the workflow once the cause is fixed.

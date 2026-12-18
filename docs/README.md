# Spec Kit Factory help

Spec Kit Factory is a [Spec Kit extension](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/overview.md)
(ID `factory`) that automates spec-driven development. It drives specifications to a
ready-to-implement state, keeps each spec's `Status` accurate through the Spec Kit lifecycle,
names spec directories with UTC timestamps and installs GitHub Actions workflows into your
project.

## Prerequisites

- [Spec Kit CLI](https://github.com/github/spec-kit#installation) 1.4.8 or later (`specify` on
  `PATH`) and a project initialized with `specify init`. Factory's compatibility baseline is
  Spec Kit v1.4.8.
- An integration that generates skills. Graduate requires the Copilot integration installed with
  skills (`specify integration install copilot --integration-options="--skills"`); Prepare needs
  a skills layout such as that one. The examples in this help use Copilot skill names.
- Python 3 as `python3`.
- [Copilot CLI](https://github.com/github/copilot-cli) (`copilot`) for
  [Graduate](commands/graduate.md).
- Git for [Prepare](commands/prepare.md).

## Install, upgrade and remove

- [Install Factory](install.md#fresh-install)
- [Upgrade an existing install](install.md#upgrade-an-existing-factory-install)
- [Verify an install or upgrade](install.md#verify-the-result)
- [Use a development build](install.md#development-builds)
- [Remove Factory](install.md#remove-factory)

## Commands

| Command | What it does |
|---|---|
| [`/speckit-factory-graduate`](commands/graduate.md) | Drives the selected spec through Clarify, Plan, Tasks and Analyze until it is ready to implement. |
| [`/speckit-factory-status`](commands/status.md) | Checks and corrects the recorded `Status` of the selected spec or of named specs. |
| [`/speckit-factory-timestamp`](commands/timestamp.md) | Uses UTC for timestamp prefixes of new spec directories. Runs automatically before `/speckit-specify`. |
| [`/speckit-factory-prepare`](commands/prepare.md) | Installs and safely upgrades the GitHub Actions workflows bundled with Factory. |

## Scenarios

- [Get a spec ready for implementation](scenarios/ready-to-implement.md)
- [Track spec Status through the lifecycle](scenarios/track-spec-status.md)
- [Declare dependencies between specs](scenarios/spec-dependencies.md)
- [Share readiness evidence with your team](scenarios/readiness-evidence.md)
- [Add Factory's GitHub Actions workflows](scenarios/github-actions-workflows.md)
- [Name spec directories with UTC timestamps](scenarios/utc-spec-directories.md)

## Contributing

To develop or release Factory itself, see the [contributor guide](../CONTRIBUTING.md).

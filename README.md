# Spec Kit Factory

A custom [Spec Kit extension](https://github.com/github/spec-kit/blob/main/docs/extensions/developing.md). Its `graduate` command drives an existing feature specification through Clarify, Plan, Tasks and Analyze to a ready-to-implement state; see [`src/speckit-factory/README.md`](src/speckit-factory/README.md#graduate). A `before_specify` hook makes timestamp-based spec directory prefixes use UTC instead of local time; see [`src/speckit-factory/README.md`](src/speckit-factory/README.md#timestamp).

## Install in a Spec Kit project

Install the [Spec Kit CLI](https://github.com/github/spec-kit#installation) and initialize your project with an AI integration. From the project root, install a published release (replace `v0.1.0` with the desired release tag):

```sh
specify extension add speckit-factory --from https://github.com/markusheiliger/speckit-factory/releases/download/v0.1.0/speckit-factory.zip
specify extension list
```

In GitHub Copilot's skills layout, invoke `/speckit-speckit-factory-graduate` in chat. Graduate supports only Copilot with skills. The timestamp hook runs automatically before `/speckit-specify` with any integration. This extension is installed directly from the release, not from a catalog.

To try unreleased changes, install the latest development package, which every push to `main` rebuilds:

```sh
specify extension add speckit-factory --from https://github.com/markusheiliger/speckit-factory/releases/download/dev/speckit-factory.zip
```

For local development, install from a checkout instead:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/speckit-factory
```

## Repository layout

- `src/speckit-factory/`: extension manifest, command templates, and extension documentation.
- `tests/`: extension, workflow and installation checks, including the test-only fixture dispatcher.
- `docs/`: development and release guidance.
- `.github/workflows/`: GitHub Actions automation.

See [`docs/README.md`](docs/README.md) for development and release instructions.

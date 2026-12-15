# Spec Kit Factory

A minimal custom [Spec Kit extension](https://github.com/github/spec-kit/blob/main/docs/extensions/developing.md), ready for additional commands. Its initial `hello` command confirms that the extension is registered.

## Install in a Spec Kit project

Install the [Spec Kit CLI](https://github.com/github/spec-kit#installation) and initialize your project with an AI integration. From the project root, install a published release (replace `v0.1.0` with the desired release tag):

```sh
specify extension add speckit-factory --from https://github.com/markusheiliger/speckit-factory/releases/download/v0.1.0/speckit-factory.zip
specify extension list
```

In GitHub Copilot's skills layout, invoke `/speckit-speckit-factory-hello` in chat. Other integrations may use a different command syntax. This extension is installed directly from the release, not from a catalog.

For local development, install from a checkout instead:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/speckit-factory
```

## Repository layout

- `src/speckit-factory/`: extension manifest, command templates, and extension documentation.
- `tests/`: focused checks for the extension scaffold.
- `docs/`: development and release guidance.
- `.github/workflows/`: GitHub Actions automation.

See [`docs/README.md`](docs/README.md) for development and release instructions.

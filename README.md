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
specify extension add --dev /absolute/path/to/speckit-factory
```

## Layout

- `extension.yml`: extension metadata and command registrations.
- `commands/`: extension command templates.
- `.github/workflows/`: GitHub Actions automation.

## Release

Update the version in `extension.yml`, then create and publish a GitHub release with a matching tag (for example, version `0.1.0` and tag `v0.1.0`). The release workflow packages the manifest, commands, README, and license into `speckit-factory.zip` and uploads it to that release. Wait for the workflow to finish before installing the asset. The workflow requires releases whose assets can be modified after publication.

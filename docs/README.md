# Development and release

## Develop

Add command templates to `src/speckit-factory/commands/` and register each one under `provides.commands` in `src/speckit-factory/extension.yml`. Keep command names in the `speckit.speckit-factory.*` namespace.

Install the extension from a local checkout in an initialized Spec Kit project:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/speckit-factory
specify extension list
```

Run the scaffold checks from the repository root with:

```sh
python3 -m unittest discover -s tests
```

## Release

Update the extension version in `src/speckit-factory/extension.yml` and create a GitHub release whose tag is `v` followed by that version (for example, version `0.1.0` and tag `v0.1.0`). The release workflow checks that the tag matches, packages the extension with the root license, and uploads `speckit-factory.zip` to the release. Wait for the workflow to finish before installing the ZIP from the release assets.

Install a published release from a Spec Kit project with:

```sh
specify extension add speckit-factory --from https://github.com/markusheiliger/speckit-factory/releases/download/v0.1.0/speckit-factory.zip
```

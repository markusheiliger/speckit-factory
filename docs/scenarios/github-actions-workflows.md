# Add Factory's GitHub Actions workflows

Back to the [help overview](../README.md).

Factory bundles GitHub Actions workflows that you can add to your repository and keep up to date
across Factory upgrades, without overwriting your own changes.

The bundled workflow `speckit-sync.yml` keeps the `Status` of the specs on your default branch
current by running the Status command in CI after every push. It is installed together with its
folder `.github/workflows/speckit-sync/`, which holds its helpers and a page describing how it
works. It needs a repository secret before its first run; see
[Keep spec Status current in CI](sync-status-in-ci.md).

## Add the workflows

1. From the repository root, run [`/speckit-factory-prepare`](../commands/prepare.md).
2. Review the files reported as `installed`.
3. Commit them together with `.specify/factory/prepare/manifest.json`, which records what Prepare
   wrote so later runs can upgrade safely. Prepare never commits or pushes.

## Keep them current after a Factory upgrade

[Upgrading Factory](../install.md#upgrade-an-existing-factory-install) doesn't touch
`.github/workflows/`. After upgrading, run Prepare again:

- Unmodified files are `upgraded` when the bundle changed; review and commit them.
- Files you changed are `skipped-modified` and kept; merge the bundled version by hand if you want
  it, or [reset them](#reset-changed-workflows).
- Files the bundle no longer ships are `retired` and left in place; delete them if you don't need
  them.

See the [Prepare results](../commands/prepare.md#results) for every action.

## Reset changed workflows

To replace workflows you changed with the bundled versions:

1. Commit or stash your changes to `.github/workflows/`; Prepare keeps no backup.
2. Run `/speckit-factory-prepare force`.
3. Review the files reported as `overwritten` with `git diff`, then commit them with the manifest.

Files Prepare did not write are never replaced, even in force mode. See
[Force mode](../commands/prepare.md#force-mode) for exactly what it changes.

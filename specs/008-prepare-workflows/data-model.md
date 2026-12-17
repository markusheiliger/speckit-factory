# Data Model: Prepare Repository Workflows

## Bundled workflow

| Field | Rule |
|---|---|
| Source | A regular `.yml` or `.yaml` file directly in `github/workflows/`, where `github/` is a sibling of the helper's `workflows/` directory and mirrors the consumer's `.github/`. In source, this is `src/factory/github/workflows/`; in the installed skill, `<skill>/github/workflows/`. Other `github/` subdirectories are outside this feature and ignored. Each source is shipped as a command resource. Validate the entire inventory before any workflow mutation. A missing or empty source directory is a packaging error. |
| Identity | Repository-relative `.github/workflows/<filename>` with `/` separators. Require one portable filename component; reject traversal, alternate separators, unsafe names, and case-insensitive collisions across bundle and stored records. |
| Payload | Exact bundled bytes and their lowercase SHA-256 digest; no interpolation or line-ending normalization. |

The initial release contains one resource, `speckit-sync.yml`. The upgrade scenarios use a larger fixture bundle to exercise mixed outcomes in one run.

## Ownership manifest

File: `.specify/factory/prepare/manifest.json`.

```json
{
  "version": 1,
  "files": {
    ".github/workflows/speckit-sync.yml": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  }
}
```

`files` maps each path to the digest of the bytes Prepare last successfully published there. A missing manifest means no recorded ownership. Invalid versions, shapes, duplicate keys, paths, or hashes are errors, not an empty manifest. Retired and modified workflows keep their existing records. No-op runs leave manifest bytes and timestamps intact. Project-local state is not part of extension installation or release assets.

## Pending publication

Use one separate versioned JSON record, `.specify/factory/prepare/pending.json`, serialized under a per-project OS-held lock. Record the canonical destination path, expected prior destination (`missing` or a managed digest), intended digest, and generated staging names. Validate state and parent paths before touching any workflow: do not follow links or directory redirections, including Windows junctions. Stage next to the destination with private, generated non-workflow names and exclusive creation; pending names may reference only those reserved scratch names, never a workflow or arbitrary path.

1. Persist the pending intent without changing the committed manifest. Write and flush the staged bytes. Ensure the stage is complete and matches the intended hash before publication.
2. For a missing destination, link the stage to the destination without replacing an existing entry. For an eligible upgrade, create a temporary hard link to the stage, recheck the managed digest, and atomically replace the destination with that temporary entry. Keep the staging anchor until the manifest commit. If the destination changed before publication, do not overwrite it; classify the new state normally.
3. If publication succeeds, atomically replace the manifest with the updated digest. Only after that commit, remove the pending record and associated scratch paths without removing the published entry. Use same-directory temporary files for metadata replacements, flush before publication, and use directory sync where supported. The recovery contract covers interrupted processes and write failures, not all power-loss or filesystem failures.
4. On retry, if the manifest already has the intended digest, finalize scratch cleanup and apply the normal rules to the current file. Otherwise, reconcile a publication only when the destination and regular stage are the same file and the destination has the intended digest. Verify both conditions; identical bytes alone do not prove ownership. If nothing was published, or the destination was replaced or edited, discard the uncommitted intent and classify the actual destination against the committed manifest and current bundle. Malformed or unverifiable recovery metadata fails closed. Never revert local edits. Recovery is applied before the current bundle and can still recognize a completed publication from an older bundle.

## Outcomes and transitions

Evaluate the sorted union of packaged and recorded paths after pending recovery.

| State before processing | Action | Effect |
|---|---|---|
| Previously recorded, not in current bundle | `retired` | No destination or manifest change, even for an absent file. |
| Bundled, destination missing | `installed` | Publish bundle bytes and record digest. |
| Bundled, destination exists, no record | `skipped-untracked` | Preserve entry, even if its bytes match. |
| Bundled and recorded, file type unsafe or digest differs from record | `skipped-modified` | Preserve entry and record. |
| Bundled, regular, matches record and bundle | `unchanged` | No write. |
| Bundled, regular, matches record but differs from bundle | `upgraded` | Publish bundle bytes and advance record. |

An unsafe ancestor directory, unreadable required state, unsupported publication operation, or write failure is a run failure. A non-regular entry at an individual destination is a conflict, not a file to open or follow. External edits between the last check and replacement cannot be excluded by Prepare's own lock; document that users and other tools must not write the same destinations concurrently.

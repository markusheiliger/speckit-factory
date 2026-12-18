# Contract: Consent record

## Location

| Project | Consent folder |
|---|---|
| Inside a git repository (main clone or any worktree) | `<git common directory>/speckit-factory/consent/` |
| Not inside a git repository | `.specify/factory/local/consent/`, with `.specify/factory/local/.gitignore` containing `*` |

The git common directory is found without the git CLI, starting at the project root and walking up:

1. `.git` is a directory: it is the common directory.
2. `.git` is a file whose first line is `gitdir: <path>`: resolve `<path>` relative to the file's
   folder. If that git directory contains `commondir`, resolve its content relative to the git
   directory; that is the common directory. Otherwise the git directory is the common directory.
3. Anything else (unreadable, malformed): treated as no git repository found at that level.

## File

`<consent folder>/<user-key>.json`, where `<user-key>` is the first 16 hex characters of the
SHA-256 digest of the OS identity ([research R5](../research.md#r5-identifying-the-os-user)).

```json
{"schema": 1, "user": "CONTOSO\\markus", "scope": "<sha256 hex of the consent text>", "granted_at": "2026-12-18T17:40:00Z"}
```

## Rules

- **Valid** when the file parses, has exactly these keys, `user` equals the current identity and
  `scope` equals the digest of the current consent text.
- **Stale** when it is valid except for `scope`. Graduate asks again; the workflow fails with
  `consent_stale`.
- **Missing** in every other case, including an unreadable or malformed file.
- `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` does not change these rules (FR-024).
- Granting writes only the current user's file. Revoking deletes only the current user's file.
  Deleting the file by hand is equivalent to revoking.

## Consent text

Shown by the command and hashed into `scope`. It states that each Graduate phase runs in its own
Copilot CLI process that the user cannot see or type into, that every tool call in those processes,
including shell commands and file writes in the project, is approved automatically unless
`SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` is set, that phase output and answers are kept in local run
state so answers must not contain secrets, and that consent applies to this OS user in this clone
and all its worktrees until revoked with `/speckit-factory-graduate revoke-consent`.

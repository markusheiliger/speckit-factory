# Implementation Plan: UTC Spec Directory Prefixes

**Branch**: `002-utc-spec-prefix` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-utc-spec-prefix/spec.md`

## Summary

Add a `speckit.speckit-factory.timestamp` command and register it as a mandatory `before_specify`
hook in the extension manifest. A small, cross-platform Python helper deterministically gathers the
facts the command needs: the raw numbering settings from `.specify/init-options.json`, any
`SPECIFY_FEATURE_DIRECTORY` already present in the environment, the current UTC timestamp in the
native `YYYYMMDD-HHMMSS` format, and the path of the file that currently supplies
`speckit.specify`, as resolved by Spec Kit. The command then reads that native specify skill file,
applies its numbering precedence and directory-construction rules with the UTC prefix substituted
for the local one, and hands `SPECIFY_FEATURE_DIRECTORY` to the native specify command. In every
case other than an automatically generated timestamp prefix, it does nothing and leaves native
behavior unchanged.

## Technical Context

**Language/Version**: Markdown command template; Python 3 standard-library helper launched through
Spec Kit's `py` script variant (Spec Kit resolves the interpreter). Spec Kit CLI 1.4.8 inspected
locally.

**Primary Dependencies**: Spec Kit extension hooks (`hooks.before_specify`), command `scripts`
frontmatter with the `{SCRIPT}` placeholder, `specify artifact info speckit.specify --kind command
--json`, and the default integration's manifest under `.specify/integrations/`. No third-party
runtime packages.

**Storage**: None. The hook reads project configuration and writes nothing; the native specify
command still creates the directory and `.specify/feature.json`.

**Testing**: Existing Python `unittest` suite. Extend `tests/test_extension.py` with manifest and
command checks, and add `tests/test_timestamp.py` for the helper (fixed instants across positive
and negative UTC offsets, numbering settings, explicit directory, skill-path resolution from a
preset/extension layer and from the integration manifest, and resolution failures). Validate
end-to-end in a separate consumer project configured for timestamp numbering.

**Target Platform**: Any Spec Kit 1.4.8+ consumer project, any agent integration, in either the
skills or commands layout, on Windows, macOS or Linux.

**Project Type**: Independently installable Spec Kit extension.

**Performance Goals**: The helper finishes in well under a second plus one `specify artifact info`
call; no hard target is specified.

**Constraints**: Do not copy the native directory-construction rules (FR-003); the command must
point at the resolved native skill file. Locate that file through Spec Kit only, never through a
hard-coded agent path (clarification 1). Keep the native prefix format (clarification 2). Never
create spec artifacts or touch branch naming (FR-005). Fail explicitly without a guessed path when
the skill file cannot be resolved (FR-006). Hooks run before the native command in the same agent
session, so the hand-off is the hook's reported result, following the convention the bundled git
extension uses for `BRANCH_NAME`.

**Scale/Scope**: One command, one helper script, one manifest hook entry, a minor version bump,
README updates, focused tests and one consumer-project validation.

## Constitution Check

**Pre-research gate: PASS**

- **I. Spec-Driven Development**: The behavior is defined by `spec.md` (FR-001 to FR-006,
  SC-001 to SC-003) including two recorded clarifications. Nothing outside it is added.
- **II. Extension Over Modification**: Uses only the manifest `hooks` section, `provides.commands`
  and command `scripts` frontmatter. The native specify skill is read, never modified.
- **III. Reuse Before Reinvention**: Directory construction stays in the native specify skill and
  is referenced rather than duplicated. Skill-file lookup reuses Spec Kit's own artifact resolution.
  The capability gap (native timestamps use local time) is stated in the spec.
- **IV. Deterministic and Recoverable Execution**: Fact gathering (settings, UTC timestamp, skill
  path, explicit-directory check) is executable logic with a JSON contract. The agent only
  interprets the native skill and generates the short name. Failures are explicit and change no
  state.
- **V. Portability and Isolation**: Command and helper live in `src/speckit-factory/`. The helper
  uses only the Python standard library and the `specify` CLI, both already required by Spec Kit,
  and runs identically on every platform through the `py` variant. No agent-specific paths.
- **VI. Quality by Design**: Measurable criteria exist; tests cover UTC/local-date divergence,
  unaffected modes, both resolution paths and failures; manifest integrity checks are extended;
  a consumer-project run validates installation and hand-off.
- **VII. Compatibility and Versioning**: Adds a command and a hook without changing existing
  contracts: a MINOR bump to `0.3.0`. The `>=1.4.8` baseline already covers the features used.
- **VIII. Simplicity and Maintainability**: One command with one helper; no abstractions or
  dependencies beyond the standard library.

**Post-design re-check: PASS** — the design artifacts keep the same boundaries. No exception is
required.

## Research Decisions

Details are in [research.md](research.md). In short:

- Hooks are declared under a top-level `hooks:` key; `optional: false` makes the native command run
  the hook automatically.
- `specify artifact info` reports a `sourcePath` (the installed agent file) for active preset and
  extension layers. The core layer reports none, so the helper falls back to the specify entry
  listed in the default integration's manifest.
- A `py`-only `scripts` entry is selected on every platform, and Spec Kit supplies the interpreter.
- The hand-off is the hook's reported `SPECIFY_FEATURE_DIRECTORY`, which the native command treats
  as explicitly provided. This is the main behavior to confirm in the consumer-project run.

## Project Structure

### Documentation (this feature)

```text
specs/002-utc-spec-prefix/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── timestamp-command.md
│   └── timestamp-helper.md
├── checklists/
│   └── requirements.md
└── tasks.md                 # Generated later by /speckit-tasks
```

### Source Code (repository root)

```text
src/speckit-factory/
├── extension.yml            # Register the command and the before_specify hook; bump to 0.3.0
├── README.md                # Document the timestamp hook
├── commands/
│   └── timestamp.md        # Hook command; runs the helper via {SCRIPT}
└── scripts/
    └── timestamp.py        # Standard-library helper emitting the JSON facts

tests/
├── test_extension.py        # Manifest, hook registration and command checks
└── test_timestamp.py       # Helper behavior across offsets, settings and resolution paths
```

**Structure Decision**: Keep everything installable in `src/speckit-factory/`. The command is the
hook target. The helper sits in `scripts/` so Spec Kit rewrites the frontmatter path to the
installed `.specify/extensions/speckit-factory/scripts/` location. Tests stay in `tests/`.

## Complexity Tracking

No constitutional violations to justify.

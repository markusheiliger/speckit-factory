# Feature Specification: UTC Spec Directory Prefixes

**Feature Branch**: `main`

**Created**: 2026-12-15

**Status**: Completed

**Input**: User description: "Add a Spec Kit Factory pre-specification command that uses UTC for timestamp-based spec directory prefixes and sets `SPECIFY_FEATURE_DIRECTORY` by referring to the host project's original Spec Kit specify skill rather than copying its directory-construction instructions."

## Clarifications

### Session 2026-12-15

- Q: How should the hook find the host project's original specify skill file? → A: Ask Spec Kit which file supplies the specify command, including any preset or override.
- Q: Should a UTC timestamp prefix keep the native format or carry a UTC marker? → A: Keep the native `YYYYMMDD-HHMMSS` format with no marker; only the value is UTC.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get the same prefix across time zones (Priority: P1)

As a contributor to a project that uses timestamp-based spec directories, I want new spec prefixes to reflect UTC rather than my local time so that teammates can read and compare them consistently.

**Why this priority**: The same instant should produce the same prefix regardless of where a contributor runs Spec Kit.

**Independent Test**: Start specification at the same fixed instant in two different non-UTC time zones and confirm that both resulting directory names use the expected UTC date and time.

**Acceptance Scenarios**:

1. **Given** a host project configured for timestamp numbering and no explicit feature directory, **When** a contributor starts specification at 00:01:02 UTC on December 16, 2026 from a locale still on December 15, **Then** the new spec directory starts with `20261216-000102`, and the rest of the path follows the host's native specify skill.
2. **Given** the extension is installed and the project uses timestamp numbering, **When** a contributor starts the native specify command, **Then** the hook supplies the directory through `SPECIFY_FEATURE_DIRECTORY` before the native skill creates the directory and specification.

### User Story 2 - Keep existing directory choices (Priority: P2)

As a contributor with a custom directory or a sequentially numbered project, I want the extension to leave that choice alone so I can keep using my existing conventions.

**Why this priority**: Installing the extension should only change automatically generated timestamp prefixes.

**Independent Test**: Start specification with an explicit directory, with sequential numbering, and with no numbering preference, and compare the results with native Spec Kit behavior.

**Acceptance Scenarios**:

1. **Given** the caller supplies `SPECIFY_FEATURE_DIRECTORY`, **When** specification starts in a timestamp-configured project, **Then** the supplied path is used unchanged.
2. **Given** the project uses sequential numbering or has no numbering preference, **When** specification starts with no explicit path, **Then** native Spec Kit still selects the directory without a hook-supplied override.

### Edge Cases

- Around UTC midnight, both the date and the time in the prefix follow UTC, even when the local calendar date differs.
- When both the current and deprecated numbering settings appear, the host skill's precedence decides which setting applies. A legacy-only timestamp setting is honored if the host skill still supports it, including any deprecation notice it requires.
- If the native specify skill cannot be resolved when a UTC override is needed, the hook reports the problem rather than guessing a path or silently reverting to local time.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Spec Kit Factory MUST register its command on `before_specify` and run it automatically when the hook is enabled.
- **FR-002**: The command MUST set `SPECIFY_FEATURE_DIRECTORY` only when the host project's effective numbering mode is timestamp and no explicit directory was supplied. The prefix MUST represent the current UTC date and time in the native `YYYYMMDD-HHMMSS` format, with no time-zone marker added.
- **FR-003**: The command MUST refer to the host project's original Spec Kit specify skill as the source for how the feature path is resolved and constructed. That skill file MUST be located by asking Spec Kit which file currently supplies the specify command (honoring presets and overrides), not by a hard-coded or per-agent path. The extension MUST NOT copy those instructions; UTC is the only change to automatic directory naming.
- **FR-004**: Explicit feature directory paths MUST be preserved verbatim. Sequential and default numbering MUST remain under native Spec Kit control.
- **FR-005**: The native specify skill MUST remain responsible for creating the specification directory and file and persisting the selected path. The hook MUST NOT create those artifacts or alter branch naming.
- **FR-006**: When a UTC override is needed but the native rules cannot be resolved, the command MUST report an actionable error without supplying a guessed directory.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In representative positive and negative UTC offsets, 100% of automatically generated timestamp prefixes at the same fixed instant match UTC, including a case where UTC and local dates differ.
- **SC-002**: All three unaffected cases (explicit path, sequential numbering, and no numbering preference) produce the same paths with and without the extension.
- **SC-003**: A successful specification run creates exactly one spec directory, and its recorded path matches the directory the contributor sees.

## Assumptions

- The host project has a compatible Spec Kit installation exposing the original specify skill. The extension does not require the Spec Kit Factory development checkout.
- Existing spec directories and Git branches are not renamed or migrated.

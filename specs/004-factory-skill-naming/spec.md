# Feature Specification: Spec Kit Factory Skill Naming

**Feature Branch**: `main`

**Created**: 2026-12-16

**Status**: Completed

**Input**: User description: "speckit-factory command should show up in the consuming project as skills with the following naming pattern speckit-factory-\*"

## Clarifications

### Session 2026-12-16

- Q: After upgrading Spec Kit Factory, should saved shortcuts using the old skill names still work? → A: No. Only the new names work; users update saved references using the migration guide.
- Q: If another skill already uses a required Factory name, should the whole install or upgrade stop? → A: Originally yes; the later planning decision below supersedes the requirement for automatic rejection by Spec Kit.
- Follow-up decision: Constitution v2.0.0 changes the extension ID to `factory` and keeps the display name `Spec Kit Factory`. The only legacy installation is a `--dev` copy. Replace it through a documented one-time reinstall, not an automatic upgrade from the old ID.
- Planning decision: Keep native Spec Kit installs and upgrades and proceed without an upstream collision fix. Require documented checks before installation or removal, and disclose that bypassing those checks can result in a partial install.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find and run Factory skills (Priority: P1)

As a contributor in a project that installs Spec Kit Factory, I want to find its skills by typing
`/speckit-factory-` so I can tell which skills come from the extension and invoke them by a
predictable name.

**Why this priority**: The Factory prefix is the main way contributors recognize and discover the
extension's skills.

**Independent Test**: In a separate consumer project with Copilot skills enabled, install the
extension, search the skill list for `speckit-factory-`, and invoke Graduate and Timestamp by
their displayed names.

**Acceptance Scenarios**:

1. **Given** a fresh install in a supported consumer project, **When** a contributor inspects the
   installed extension and searches for its skills, **Then** it has ID `factory` and display name
   `Spec Kit Factory`. Its commands appear once under the Factory prefix, including
   `/speckit-factory-graduate` and `/speckit-factory-timestamp`, without legacy aliases. Existing
   non-Factory skills remain available under their original names.
2. **Given** a feature eligible for graduation, **When** the contributor invokes
   `/speckit-factory-graduate`, **Then** it follows the existing Graduate flow and asks for the
   same confirmations without requiring the contributor to install a separate workflow.
3. **Given** a project using timestamp-based numbering with no explicit spec directory,
   **When** the contributor invokes `/speckit-factory-timestamp`, **Then** it supplies a UTC
   directory choice using the project's existing naming rules.
4. **Given** the extension is installed, **When** the contributor starts native
   `/speckit-specify`, **Then** the UTC override still runs automatically for timestamp-based
   numbering without an explicit directory, while explicit paths, sequential numbering and
   default numbering continue to behave as before.

---

### User Story 2 - Reinstall the development copy under the new ID (Priority: P2)

As a maintainer with the old `speckit-factory` development copy, I want to replace it with `factory`
without keeping duplicate Factory skills or changing the project's other skills.

**Why this priority**: A one-time reinstall is sufficient for the sole development copy. Checking
the new names first avoids removing a working installation when the replacement cannot be added.

**Independent Test**: Start with a consumer project that has the old `--dev` copy and unrelated
skills. Follow the documented reinstall and compare the skill lists. Repeat with each of the two
target names occupied in turn and verify that the old copy is not removed.

**Acceptance Scenarios**:

1. **Given** the old development copy is installed and both target skill names are free,
   **When** the maintainer completes the documented one-time `--dev` reinstall, **Then** the
   old copy is replaced by `factory`, the obsolete Factory-generated entries are gone, and the
   new names are available. Typing an old name no longer invokes a Factory skill, and unrelated
   skills and user-owned files are unchanged.
2. **Given** either target skill name is already occupied, **When** the maintainer checks both
   names before removing the old development copy, **Then** the reinstall stops and identifies
   the conflict and how to resolve it. The old copy, its skills and its automatic Timestamp
   behavior remain intact; no new Factory skills are installed.
3. **Given** a non-Factory skill occupies a required name, or a previous Factory installation
   contains user-owned changes that would be replaced, **When** the maintainer follows the
   documented native install or upgrade procedure, **Then** they identify the conflict and stop
   before invoking a native mutation. Existing skills, files and any prior Factory installation
   remain intact.
4. **Given** a maintainer has saved references to the doubled-prefix names, **When** they read the
   reinstall guide, **Then** they can identify both replacement names and update their references.
5. **Given** an existing `factory` release meets the documented upgrade checks, **When** a
   maintainer upgrades it with native Spec Kit commands, **Then** the selected version provides
   both skills and the Timestamp hook, and unrelated skills and user-owned files are unchanged.

### Edge Cases

- The one-time reinstall removes old Factory-generated `speckit-speckit-factory-*` entries, not
  user-owned skills or files, even if they use the old prefix.
- Checking for a name conflict before a reinstall or upgrade leaves the previous Factory skills
  and automatic Timestamp behavior available when the procedure stops.
- Native Spec Kit can skip an occupied name while registering other skills or hooks. A successful
  CLI exit without both expected skills is not a successful Factory install or upgrade.
- In projects that do not use the supported skills layout, the naming change does not add skill
  support or remove any existing hook support.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The extension MUST use ID `factory`, display name `Spec Kit Factory` and command
  namespace `speckit.factory`. In a supported consumer project configured for skills, each
  Factory command MUST appear once as a discoverable, invocable skill named
  `speckit-factory-<command>` (without a second `speckit-` prefix).
- **FR-002**: The current commands MUST be discoverable and invocable as
  `/speckit-factory-graduate` and `/speckit-factory-timestamp`. The new extension MUST NOT
  register legacy aliases for either command.
- **FR-003**: Renaming MUST preserve Graduate's existing flow and confirmations without adding
  setup steps. Timestamp MUST still run automatically before native specification.
  Timestamp MUST continue to leave explicit directories, sequential numbering and default
  numbering unchanged.
- **FR-004**: The documented one-time `--dev` reinstall MUST check both target skill names
  before removing `speckit-factory` and adding `factory` from the new source root. If either
  name is occupied, the reinstall MUST stop before removing or installing anything, identify
  the conflict, and explain how to resolve it. A completed reinstall MUST remove obsolete
  Factory-generated entries without changing built-in, third-party or user-owned skills or files.
- **FR-005**: Factory MUST document a supported native install and upgrade procedure that checks
  for occupied names and user-owned files or configuration that would be replaced, and instructs
  users to stop before invoking Spec Kit when a conflict is found or ownership cannot be verified.
  Successful operations MUST preserve unrelated skills and user-owned content. The procedure
  MUST disclose the risk of a partial native install and show how to verify the version, both
  skills and the Timestamp hook. Automatic rejection by Spec Kit is out of scope.
- **FR-006**: Consumer documentation MUST list the new invocation names and explain how to
  replace the old development copy with a one-time `--dev` reinstall and update saved references
  to the doubled-prefix names. Automatic migration from the old extension ID is out of scope.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In both a fresh installation and a project that completed the one-time dev
  reinstall, the extension is listed as `factory` with display name `Spec Kit Factory`, and
  100% of its commands appear exactly once with the `speckit-factory-` prefix. No doubled-prefix
  names are listed as Factory skills or still invoke them.
- **SC-002**: A contributor using only the consumer documentation can find and start both current
  Factory skills by their displayed names on the first attempt.
- **SC-003**: In the consumer project, Graduate starts its normal flow, and starting a native
  specification with timestamp numbering still produces the expected UTC prefix. All three
  unaffected directory cases (explicit, sequential and default) keep their existing behavior.
- **SC-004**: For each target name tested separately, the documented checks identify the
  conflict before invoking a native install, upgrade or dev removal. Zero existing skills,
  user-owned files or hooks change. A native same-ID upgrade that meets the documented checks
  leaves unrelated content unchanged and provides both skills and working Timestamp behavior.

## Assumptions

- The consumer project uses a compatible Spec Kit installation with the GitHub Copilot skills
  layout. Adding support for other integrations or layouts is out of scope.
- There are no active release deployments to migrate. The one-time reinstall is for the
  existing development copy only.
- The extension uses the `src/factory/` source root defined by constitution v2.0.0. The ID
  and naming changes do not add commands or change the display name.
- The supported native procedure assumes the maintainer can verify destinations and avoid
  concurrent project changes during the operation. Native transactional rollback is not assumed.

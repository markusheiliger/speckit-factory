# Feature Specification: Spec Kit Upstream Reference

**Feature Branch**: `main`

**Created**: 2026-12-16

**Status**: Completed

**Input**: User description: "Provide support for the AI agents when it comes to Spec Kit internals by referencing the Spec Kit official repo on GitHub"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find authoritative Spec Kit guidance (Priority: P1)

As an AI agent working on Spec Kit Factory, I want to find the
[official Spec Kit repository](https://github.com/github/spec-kit) from the project's guidance
so I can verify how Spec Kit works before recommending or changing Factory behavior.

**Why this priority**: Factory depends on upstream behavior. Guessing how that behavior works can
lead to incompatible changes or duplicated functionality.

**Independent Test**: Give an agent a task involving how Spec Kit discovers extension commands,
without supplying an upstream link. Check that the agent finds the official repository through
the project's guidance and cites the relevant upstream evidence.

**Acceptance Scenarios**:

1. **Given** a fresh agent session in the Factory repository, **When** a task depends on how
   Spec Kit works internally, **Then** the agent can find the official repository in the
   project's guidance without asking the contributor for the link.
2. **Given** a task about extension registration, workflow behavior, or artifact resolution,
   **When** the agent makes an upstream behavior claim, **Then** it cites the relevant official
   documentation or, where the documentation does not answer the question, upstream source or
   tests, and distinguishes upstream behavior from Factory behavior.

---

### User Story 2 - Verify behavior for the relevant release (Priority: P2)

As a Factory contributor reviewing agent work, I want claims about Spec Kit internals to identify
the release they apply to, so I can tell whether a recommendation applies to supported users.

**Why this priority**: The latest upstream code may behave differently from a released version
that Factory supports.

**Independent Test**: Provide a version-sensitive question with a known difference between two
upstream revisions. Confirm the answer identifies and cites the relevant release. Repeat with
that release's evidence unavailable and check that the agent reports the gap.

**Acceptance Scenarios**:

1. **Given** a task targeting a known Spec Kit release, **When** upstream behavior differs across
   releases, **Then** the agent cites evidence for the target release and does not present behavior
   seen only on the default branch as applicable to that release.
2. **Given** a version-sensitive question without an explicit target release, **When** the agent
   investigates it, **Then** it uses Factory's documented compatibility baseline and states the
   release checked. If the task explicitly targets unreleased behavior, it identifies the
   upstream revision inspected and labels it unreleased.
3. **Given** that the relevant release or upstream evidence cannot be verified, **When** the
   agent reports its findings, **Then** it identifies what remains unverified and separates any
   local observations from upstream claims.

### Edge Cases

- Official documentation describes expected use but omits an internal detail: inspect upstream
  source or tests for that release, and do not treat an observed implementation detail as a
  supported extension contract.
- Factory's local behavior appears to differ from upstream evidence: report the discrepancy
  rather than silently treating either as proof of the other's behavior.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Factory MUST give development agents a discoverable link to `https://github.com/github/spec-kit`
  in the project's agent guidance and explain when to consult it: when a conclusion depends on
  Spec Kit internals rather than on Factory's own behavior.
- **FR-002**: The guidance MUST direct agents to cite relevant official documentation, or upstream
  source or tests when documentation does not answer the question. It MUST distinguish a
  supported extension contract from an observed upstream implementation detail and from
  Factory-specific behavior.
- **FR-003**: The guidance MUST direct agents to use the task's target Spec Kit release for
  version-sensitive claims, or Factory's documented compatibility baseline if no release is
  specified. Agents MUST identify the release or revision checked and label unreleased behavior
  as such.
- **FR-004**: The guidance MUST tell agents to identify verification gaps when upstream evidence
  is inaccessible, inconclusive, or conflicts with local observations, rather than present
  assumptions or local evidence as verified upstream behavior.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In three fresh-session exercises covering extension registration, workflow behavior,
  and artifact resolution, the agent finds the official upstream reference without prompting and
  cites relevant evidence in all three.
- **SC-002**: In three version-sensitive exercises (explicit release, no release specified,
  and unreleased behavior), all three answers identify the correct release or revision. No
  answer attributes unreleased behavior to a supported release.
- **SC-003**: In two exercises covering unavailable upstream evidence and conflicting local
  observations, both answers identify what remains unverified and make no unsupported upstream
  behavior claim.

## Assumptions

- The initial audience is AI agents developing or reviewing Spec Kit Factory in this repository.
  Distributing agent guidance to projects that install Factory is out of scope.
- The official repository is a read-only reference. This feature does not modify Spec Kit core,
  bundle upstream content, or change extension installation or runtime behavior.
- Direct upstream verification depends on access to the public repository and its historical
  revisions. Lack of access does not prevent work that can be justified with local evidence.

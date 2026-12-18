<!--
Sync Impact Report
- Version change: 2.1.0 -> 2.2.0 (MINOR: materially expands development workflow guidance)
- Modified principles: None.
- Modified sections: Development Workflow and Quality Gates (plain Spec Kit development,
  isolated Factory extension validation, author-set Status, and no Factory evidence in local specs).
- Added sections: None.
- Removed sections: None.
- Deferred placeholders: None.
- Follow-up: Add the operational guidance to AGENTS.md as a separate documentation edit.
-->

# Spec Kit Factory Constitution

## Project Mission

Spec Kit Factory is a reusable, independently distributable extension for GitHub Spec Kit. It
enhances and automates spec-driven development through additional commands, workflows, templates,
scripts and other supported extension capabilities. This repository MUST use Spec Kit to drive the
development of the extension, and the extension MUST remain installable in any Spec Kit project
without requiring this repository's development environment.

## Core Principles

### I. Spec-Driven Development

- Every substantive feature or behavioral change MUST originate from a specification with clear,
  independently verifiable acceptance criteria.
- Specifications MUST describe WHAT and WHY; implementation plans MUST describe HOW.
- Requirements, plans, tasks and implementation MUST remain consistent with each other.
- Implementation MUST NOT introduce functionality outside the approved specification.
- Trivial corrections, maintenance and documentation-only changes MAY follow a proportionate
  lightweight process.

**Rationale**: The project exists to advance spec-driven development; it must demonstrate the same
discipline it automates, and traceable specifications keep scope and behavior verifiable.

### II. Extension Over Modification

- The extension MUST use only officially supported Spec Kit extension points, APIs, conventions
  and artifact formats (for example, the `extension.yml` manifest and its `provides` entries).
- Spec Kit core files and behavior MUST NOT be modified or patched.
- The extension MUST declare `factory` as its ID and `Spec Kit Factory` as its display name.
- Extension-owned commands MUST use the `speckit.factory` namespace.
- Extension-provided functionality MUST coexist with native Spec Kit functionality and other
  installed extensions.
- Installation, upgrade and removal MUST preserve unrelated project content and user-owned
  artifacts.

**Rationale**: Relying only on supported extension points keeps the extension upgrade-safe,
composable with other extensions and trustworthy to install in existing projects.

### III. Reuse Before Reinvention

- Native Spec Kit commands, skills, workflows, templates and scripts MUST be evaluated before
  introducing custom equivalents.
- Existing capabilities SHOULD be composed and orchestrated rather than duplicated.
- Custom functionality MUST address an identifiable capability gap, stated in its specification.
- Duplicating upstream behavior MUST be explicitly justified in the implementation plan, including
  its long-term maintenance cost.

**Rationale**: Duplicated upstream behavior drifts from Spec Kit over time; composition keeps the
extension small and aligned with upstream evolution.

### IV. Deterministic and Recoverable Execution

- Sequencing, state transitions, validation and control flow SHOULD be implemented as deterministic
  workflows or executable logic.
- AI reasoning SHOULD be reserved for interpretation, judgment, analysis or content generation.
- Every command and workflow MUST define its inputs, outputs, prerequisites, success conditions and
  failure behavior.
- Operations SHOULD be idempotent and safely resumable where applicable.
- Failures MUST be explicit and actionable and MUST preserve recoverable state.
- Automation MUST NOT silently bypass required quality gates or authorization boundaries.

**Rationale**: Deterministic control flow makes automation predictable, testable and resumable,
while explicit contracts and failures let users recover without guesswork.

### V. Portability and Isolation

- The installable extension MUST be self-contained within `src/factory/`, apart from
  explicitly declared dependencies and release packaging resources (such as the root `LICENSE`).
- Repository-level Spec Kit configuration (`.specify/`), development specifications, tests and
  development tooling MUST remain separate from the distributed extension.
- The extension MUST NOT depend on repository-specific paths, personal environments, hardcoded
  credentials or undocumented infrastructure.
- The extension MUST support Windows and Linux as consumer platforms. macOS support is best-effort.
- Packaged runtime code MUST NOT assume a particular path separator, line ending, filename
  case-sensitivity behavior or Python interpreter name.
- Platform-specific and integration-specific dependencies MUST be isolated, justified and
  documented.
- Solutions SHOULD be platform-independent and agent-independent wherever practical.

**Rationale**: Consumers install only the packaged directory; anything outside it, or tied to a
specific machine or agent, breaks installation in real projects.

### VI. Quality by Design

- Every feature MUST define measurable acceptance criteria.
- Tests MUST cover meaningful behavior, failure scenarios and relevant edge cases.
- Defect fixes MUST include regression coverage where practical.
- Extension manifests, command registration, referenced resources and packaging integrity MUST be
  validated by automated checks.
- Changes affecting installation, runtime behavior or file handling MUST be validated in a
  separate, representative Spec Kit consumer project on both Windows and Linux. WSL2 is
  acceptable for Linux validation. Validation results MUST be recorded for both platforms.
- A test that requires a capability unavailable on one supported platform MUST explicitly skip on
  that platform and report the missing capability. The behavior MUST be tested on the other
  supported platform.
- Documentation-only changes are exempt from the cross-platform validation and result-recording
  requirements.
- The existing test suite MUST remain passing.

**Rationale**: Extension defects surface in other people's projects; automated structural checks
plus consumer-project validation on both supported platforms catch them before release.

### VII. Compatibility and Versioning

- The extension MUST follow Semantic Versioning.
- Public commands, parameters, configuration schemas, workflow interfaces and generated artifact
  contracts MUST be treated as compatibility boundaries.
- Breaking changes MUST be explicit, justified, documented and accompanied by migration guidance.
- Supported Spec Kit versions and external dependencies MUST be declared accurately in the
  extension manifest.
- Release tags MUST correspond to the version in the packaged extension manifest (`v` followed by
  the version).
- When versions are derived from `v` tags at build time, the repository's extension manifest MAY
  carry a placeholder version (`0.0.0`); every published package MUST carry its real version in
  its packaged manifest.
- Published packages MUST contain all required runtime resources and license information and MUST
  exclude development-only artifacts.

**Rationale**: Consumers depend on stable command and artifact contracts; accurate versions and
declared compatibility let them upgrade safely.

### VIII. Simplicity and Maintainability

- The simplest solution that satisfies the specification SHOULD be preferred.
- Speculative abstractions, unnecessary dependencies and premature generalization MUST be avoided.
- Each component MUST have a clear, single responsibility.
- Shared behavior MUST have a single authoritative implementation.
- Documentation and examples MUST be updated together with the functionality they describe.
- Architectural complexity MUST be justified in the implementation plan.

**Rationale**: A small, clearly structured extension is easier to review, test, port and keep
aligned with upstream Spec Kit.

## Architecture and Distribution

The project distinguishes four environments, which MUST NOT be conflated:

1. **Development environment**: this repository, including `.specify/` (Spec Kit configuration and
   this constitution), development specifications, `tests/`, `docs/` and `.github/` automation. It
   is used to build the extension and is never distributed.
2. **Extension source**: `src/factory/`, containing the `extension.yml` manifest, command
   templates and other extension resources. It is the sole source of distributed runtime content
   and MUST be installable on its own (for example, via `specify extension add --dev`).
3. **Consumer projects**: independent Spec Kit projects that install the extension. They MUST NOT
   require any file from the development environment, and extension behavior MUST respect their
   existing content.
4. **Release artifacts**: packages produced by automated release workflows from the extension
   source plus declared packaging resources (such as `LICENSE`), with the build-time version
   written into the packaged manifest when versions are derived from tags. Release automation MUST
   verify that the packaged manifest version matches the release tag before publishing.

Every runtime resource that Spec Kit discovers through the manifest (such as commands) MUST be
registered in the manifest, and every resource the manifest registers or references MUST exist in
the extension source. Documentation and packaging metadata (such as the extension `README.md` and
`LICENSE`) MAY be distributed without manifest registration.

## Development Workflow and Quality Gates

This repository MUST be developed with plain Spec Kit. Spec Kit Factory MUST NOT be installed
into or executed against this repository.

- Factory hooks or skills present in this repository's local Spec Kit configuration are out of
  scope and MUST NOT be executed or emulated.
- Specifications in this repository MUST retain their author-set `Status` and MUST NOT record
  Factory evidence.
- Factory behavior as an extension, including commands, hooks, evidence and `Status` handling,
  MUST be validated only in separate consumer or disposable test projects.

Substantive changes MUST follow the standard Spec Kit lifecycle:

1. **Specify**: capture requirements and acceptance criteria.
2. **Clarify**: resolve material ambiguities when necessary.
3. **Plan**: define the technical approach, including a constitutional compliance check.
4. **Generate tasks**: produce dependency-ordered, traceable tasks.
5. **Analyze**: verify cross-artifact consistency between specification, plan and tasks.
6. **Implement**: execute the tasks within approved scope.
7. **Validate**: verify the result against acceptance criteria, the test suite and, where
   applicable, a representative consumer project.
8. **Release**: publish a versioned package when appropriate.

Quality gates:

- Plans MUST include a constitutional compliance check, and reviews MUST verify compliance.
- Material inconsistencies identified during analysis MUST be resolved before implementation.
- Changes MUST NOT be merged while the test suite fails.
- Constitutional violations MUST be either corrected or recorded as justified exceptions in the
  implementation plan.

## Governance

- This constitution is the authoritative source of project principles and supersedes conflicting
  project-level practices.
- Amendments MUST include documented rationale, an impact assessment and, where applicable,
  migration guidance for affected specifications, templates or processes.
- Exceptions MUST be explicitly documented and justified in the affected plan or review record.
- The constitution is versioned with Semantic Versioning, independently of the extension version:
  - MAJOR: backward-incompatible removal or redefinition of principles or governance.
  - MINOR: new principles or sections, or materially expanded guidance.
  - PATCH: clarifications, wording and non-semantic refinements.
- Compliance MUST be checked during planning and review; unresolved violations block
  implementation or merge.

**Version**: 2.2.0 | **Ratified**: 2026-12-15 | **Last Amended**: 2026-12-18

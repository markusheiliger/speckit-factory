# Implementation Plan: Spec Kit Upstream Reference

**Branch**: `main` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**: [Feature specification](spec.md). Spec Kit selected `005-spec-kit-upstream-reference`
through the local feature directory pointer, independently of the checked-out Git branch.

## Summary

Add a short, root-level `AGENTS.md` that routes Factory development agents to the official Spec
Kit repository when their work depends on upstream internals. It will cover source selection,
release selection, citations, and what to report when evidence is missing or conflicts with
local observations. The development guide will point to the same instructions without
duplicating them.

## Technical Context

**Language/Version**: Markdown only; no application code.

**Primary Dependencies**: The public [`github/spec-kit`](https://github.com/github/spec-kit)
repository and a repository-aware agent that loads `AGENTS.md`. Factory's current compatibility
baseline is Spec Kit 1.4.8, documented in the root README and extension manifest.

**Storage**: Repository documentation only; no fetched sources, session state, or new cache.

**Testing**: Static review of discovery and scope, plus eight fresh-session exercises in the
[quickstart](quickstart.md) for all three spec success criteria.

**Target Platform**: Factory development checkouts on any platform; exercise on GitHub Copilot
in the repository context. No claim is made for clients that do not load `AGENTS.md`.

**Project Type**: Repository-local development guidance for a Spec Kit extension.

**Performance Goals**: Fresh agents locate the reference without receiving the link in their prompt.

**Constraints**: Read-only upstream reference; no changes to Spec Kit core, release packaging,
extension behavior, or consumer projects. No runtime network requirement.

**Scale/Scope**: One canonical instruction file and one link from the development guide.

## Constitution Check

| Principle | Planning gate |
|-----------|---------------|
| I. Spec-Driven Development | Scope and exercises trace to FR-001–FR-004 and SC-001–SC-003. |
| II. Extension Over Modification | No core patch, registration change, extension interface change, or change to installed projects. |
| III. Reuse Before Reinvention | Use existing agent instruction discovery and official upstream evidence; no new skill, workflow, or mirror. |
| IV. Deterministic and Recoverable Execution | Specify a consistent release selection order and explicit reporting for missing or conflicting evidence. No new automation. |
| V. Portability and Isolation | Keep guidance outside the installable source; public references require no local path or credentials. |
| VI. Quality by Design | Validate discovery, sourcing, versions, and failure cases. Consumer-project validation is not applicable because installation and runtime behavior are unchanged. |
| VII. Compatibility and Versioning | Read the existing compatibility baseline; do not change the manifest, packaged contents, or public contracts. |
| VIII. Simplicity and Maintainability | A single guidance file; development docs link to it instead of duplicating its rules or the minimum version. |

**Pre-research result**: Pass. **Post-design result**: Pass. The
[research](research.md) and [validation guide](quickstart.md) support this design without
introducing a new integration or violating a gate. No exceptions required.

## Project Structure

### Documentation (this feature)

```text
specs/005-spec-kit-upstream-reference/
  spec.md
  plan.md
  research.md
  data-model.md
  quickstart.md
  tasks.md         # Produced later by /speckit-tasks
```

### Source Code (repository root)

```text
AGENTS.md             # Canonical development-agent guidance (planned)
docs/
  README.md           # Link from the development section (planned)
src/
  factory/            # Installable extension (unchanged)
```

**Structure Decision**: Use the repository root for agent discovery and the existing development
guide for human discovery. There is no `contracts/` output: this change adds no external
interface or changes to existing extension interfaces.

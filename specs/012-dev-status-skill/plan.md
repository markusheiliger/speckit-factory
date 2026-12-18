# Implementation Plan: Development Status Skill

**Branch**: `012-dev-status-skill` (no Git branch created) | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/012-dev-status-skill/spec.md`

## Summary

Add a development-only agent skill, `.github/skills/dev-spec-status/SKILL.md`, that runs Factory's
Status evaluator from source:

- It runs `src/factory/scripts/status.py evaluate` with explicit `spec_ids` and presents one
  result per spec.
- It records no evidence, registers no hooks, and makes no change to the saved feature selection.

Two related changes complete the feature:

- Reset `.specify/extensions.yml` to Spec Kit's normalized, Factory-free state.
- Document in `AGENTS.md` when agents run the skill, including after Implement or Converge.

This implements the Status evaluation exception in constitution v2.3.0.

## Technical Context

**Language/Version**: Markdown agent skill; Python 3 (standard library) for the existing evaluator

**Primary Dependencies**: Spec Kit v1.4.8 (repository baseline); `src/factory/scripts/status.py` (spec 011)

**Storage**: Files only. Spec `Status` lines (written by the evaluator) and `.specify/extensions.yml`

**Testing**: `python -m unittest discover -s tests -p test_dev_status_skill.py`, plus the quickstart run

**Target Platform**: Windows (`python`) and Linux/macOS (`python3`) development checkouts

**Project Type**: Repository development tooling; not part of the distributed extension

**Performance Goals**: One evaluator process per invocation

**Constraints**:
- Evaluate mode only.
- No Factory install or copy.
- No evidence, hooks, or `feature.json` changes.
- No Git operations.

**Scale/Scope**: 12 specs today. Changes touch one skill file, one configuration file,
`AGENTS.md`, and one test module.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / rule | Assessment |
|---|---|
| I–III (Spec Kit native, lifecycle, extension contract) | Pass. No Spec Kit or extension contract changes, and nothing is distributed. |
| IV (deterministic, safe automation) | Pass. Uses the evaluator's guarded writes; failures are reported without retrying (FR-007). |
| V–VII (testing, documentation, compatibility) | Pass. A structural test and `AGENTS.md` documentation are added. Spec Kit v1.4.8 behavior is cited in research R4. |
| VIII (single implementation) | Pass. The skill calls the source helper; nothing is copied (research R1). |
| Workflow: Status evaluation exception (v2.3.0) | Pass. The skill is repository-local, runs `status.py evaluate` from source, records no evidence, and registers no hooks. |
| Workflow: Factory hooks MUST NOT be registered here | Pass after implementation. The design removes the stale registrations (research R4, FR-008). |
| Workflow: other Factory capabilities prohibited | Pass. Other modes and the installed command are excluded by the contract. |

**Post-design re-check**: Pass. No violations, so no Complexity Tracking is needed.

## Project Structure

### Documentation (this feature)

```text
specs/012-dev-status-skill/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── dev-spec-status.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
.github/skills/dev-spec-status/
└── SKILL.md             # new development-only skill (contracts/dev-spec-status.md)
.specify/extensions.yml  # reset to installed: [], settings kept, hooks: {}
AGENTS.md                # new "Spec Status evaluation" section
tests/
└── test_dev_status_skill.py  # structural boundary checks
src/factory/scripts/status.py # unchanged; invoked from source
```

**Structure Decision**:
- The skill sits with the repository's other agent skills in `.github/skills/`.
- It stays outside `src/factory/`, so it is never packaged.
- The evaluator is reused without modification.

# Implementation Plan: Development Status Hooks

**Branch**: `013-dev-status-hooks` (no Git branch created) | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/013-dev-status-hooks/spec.md`

## Summary

Register the existing `dev-spec-status` skill as a repository-local, mandatory hook under the
non-Factory extension ID `dev` on all 18 lifecycle events that this repository's Spec Kit command
skills check. Nothing is installed.

Spec Kit v1.4.8 shows mandatory hooks to the agent only as `EXECUTE_COMMAND: dev-spec-status`, and
the hook's `prompt` is never shown. Because of that, target resolution and skipping move into a new
"Hook invocation" section of the skill:

- With no IDs, the skill evaluates exactly the spec the triggering command resolved.
- When no spec is in scope (`before_specify` and the constitution events), it reports `skipped`.
- It always returns control to the triggering command.

The structural tests switch from `hooks: {}` to exact-match registration checks. The event set is
derived from the generated skills. `AGENTS.md` and the skill's Ready guidance are aligned with
constitution v2.4.0.

## Technical Context

**Language/Version**: YAML configuration; Markdown skill and guidance; Python 3 (standard library
plus PyYAML) for tests

**Primary Dependencies**: Spec Kit v1.4.8 hook handling; `dev-spec-status` skill (spec 012);
`src/factory/scripts/status.py` (unchanged)

**Storage**: `.specify/extensions.yml`; spec `Status` lines, written only by the evaluator

**Testing**: `python -m unittest discover -s tests -p test_dev_status_skill.py`, plus the
quickstart steps

**Target Platform**: Windows and Linux development checkouts using the Copilot integration
(`ai_skills: true`)

**Project Type**: Repository development tooling; not distributed

**Performance Goals**: One evaluator run per hook event that has a target spec

**Constraints**:
- No extension installed.
- No Factory entries.
- No `condition` on any hook.
- The skill never uses `.specify/feature.json`.
- Hooks never stop the triggering command.

**Scale/Scope**: 18 registrations. Four files change: `.specify/extensions.yml`,
`.github/skills/dev-spec-status/SKILL.md`, `AGENTS.md`, and `tests/test_dev_status_skill.py`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / rule | Assessment |
|---|---|
| I–III (Spec Kit native, lifecycle, extension contract) | Pass. Uses Spec Kit's native hook mechanism unchanged. Nothing is distributed. |
| IV (deterministic, safe automation) | Pass. Evaluation uses guarded writes, skips are explicit, and failures are isolated from the triggering command (research R5). |
| V–VII (testing, documentation, compatibility) | Pass. Exact-match structural tests; `AGENTS.md` updated; Spec Kit v1.4.8 behavior cited (research R2, R3, R6). |
| VIII (single implementation) | Pass. Hooks invoke the existing skill, which runs the source evaluator. Nothing is copied. |
| Workflow: repository-local hooks on any event (v2.4.0) | Pass. Entries are declared directly in `extensions.yml` under `dev`, with no install, and invoke only the repository-local `dev-spec-status` skill. |
| Workflow: Factory hooks prohibited | Pass. The test asserts no `factory` text. |
| Status evaluation exception (v2.4.0) | Pass. The hooks invoke only `dev-spec-status` with the affected spec's ID, evaluate only, and record no evidence. Pre-implementation `Ready` demotion is documented. |

**Post-design re-check**: Pass. Research R3 moves the hook-context target rule into the skill.
This keeps spec 012's "no IDs → usage and stop" outside hooks, and FR-009's "skill does not
register or invoke hooks and works on demand without them" still holds. No justified exceptions
are needed.

## Project Structure

### Documentation (this feature)

```text
specs/013-dev-status-hooks/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── status-hooks.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
.specify/extensions.yml                  # 18 dev/dev-spec-status registrations
.github/skills/dev-spec-status/SKILL.md  # + "Hook invocation" section; v2.4.0 Ready wording
AGENTS.md                                # "Spec Status evaluation" section rewritten for hooks
tests/test_dev_status_skill.py           # exact-match hook checks, derived event set, updated wording checks
```

**Structure Decision**: Only existing repository development files change. No new files are
needed outside this spec folder.

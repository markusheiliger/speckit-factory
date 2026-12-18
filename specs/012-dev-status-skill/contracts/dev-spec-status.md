# Contract: `dev-spec-status` Skill

**Location**: `.github/skills/dev-spec-status/SKILL.md`. The skill is development-only and lives
outside the `speckit-*` and `speckit-factory-*` namespaces (FR-001).

## Invocation

- **Input**: One or more spec IDs.
  - Exact IDs such as `specs/011-unified-status-evaluation` are passed unchanged.
  - A bare folder name or numeric prefix is expanded only when exactly one folder in `specs/`
    matches (research R3).
- **No IDs**: Show usage, ask for spec IDs, and stop. The skill never falls back to
  `.specify/feature.json`, the branch, or the open file (FR-003, FR-006).
- **Ambiguous or unmatched shorthand**: Pass it unchanged; the evaluator reports that ID as
  `inconclusive`, and other IDs are still evaluated.
- **Run**: From the repository root, send one JSON object, `{"spec_ids":[<resolved IDs>]}`, on
  standard input to `<python3> src/factory/scripts/status.py evaluate`.
  - `<python3>` is `python` on Windows and `python3` elsewhere, as described in research R2.
  - Never use another mode (`begin`, `read`, `measure`, `complete`), `feature_dir`, the installed
    Factory command, or a copy of the helper (FR-002, FR-005).

## Presentation (FR-004)

Present one line per returned spec, in the evaluator's order, in this form:

```text
<feature> — <outcome>: <previous> → <status>   [role]   reasons: <reasons>
  diagnostic: <code>: <message>
```

- For an `unchanged` outcome, show `<previous>` once.
- When `status` is `null`, render it as `(not written)`, for example `Ready → (not written)`.
- For an `inconclusive` outcome, include every diagnostic.
- Dependent results must say whether the dependent was corrected or its write is inconclusive.
- End with a one-line summary that counts the results by outcome.

## Failure handling (FR-007)

| Condition | Behavior |
|---|---|
| Interpreter missing or not Python 3 | Report the failure and stop; no Status claim is made. |
| Exit code other than 0, or top-level `status` other than `ok` | Report the helper's `message` (or its standard error) and stop. No spec is presented as changed. |
| A per-spec `inconclusive` outcome | Present that result with its diagnostics; other results are unaffected. |

## Prohibitions (FR-005)

- No evidence recording.
- No writes under `.specify/factory/`.
- No Factory hook registration.
- No change to `.specify/feature.json`.

The skill does not stage, commit, or revert files. It may write only the Status lines that the
evaluator itself writes.

## Lifecycle integration (FR-009, research R5)

`AGENTS.md` documents the following:

- **When to run**: After `/speckit-implement` or `/speckit-converge` completes for a spec, the
  agent runs this skill with that spec's ID. It can also be run on demand.
- **Before implementation**: Evaluating a spec demotes an author-set `Ready` to `Draft`. Run it
  before implementation only when that demotion is intended.
- **Scope**: This repository registers no Factory hooks, and evaluating Status here is not Factory
  validation.

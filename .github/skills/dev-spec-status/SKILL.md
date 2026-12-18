---
name: "dev-spec-status"
description: "Development-only: evaluate the Status of named specs in this repository with Factory's Status evaluator, run from source. Evaluate-only. Runs as a repository-local hook on every Spec Kit lifecycle event for the spec that command targets, or on demand."
compatibility: "Only for the speckit-factory development repository; requires src/factory/scripts/status.py and Python 3"
metadata:
  scope: "development-only; never packaged with the extension"
  governance: "constitution v2.4.0, Status evaluation exception and repository-local hooks"
---

# Evaluate spec Status (development)

This skill evaluates the `Status` of named specs in this repository with Factory's own rules. It
runs Factory's evaluator directly from the extension source and only evaluates. This is the
constitution's bounded Status evaluation exception; it is not a validation of Factory.

## Input

```text
$ARGUMENTS
```

The input is one or more spec IDs, separated by spaces or commas.

1. **No spec IDs**: outside hook context (see Hook invocation), show this usage and stop without
   running the evaluator:
   `dev-spec-status <spec-id> [<spec-id> ...]`, for example
   `dev-spec-status specs/011-unified-status-evaluation 010`. Never take the target from the saved
   feature selection, the branch, or the open file.
2. **Resolve each ID** against the `specs/` folders only:
   - An exact project-relative ID such as `specs/011-unified-status-evaluation` is used unchanged.
   - A bare folder name or numeric prefix (for example `011` or `011-unified-status-evaluation`) is
     expanded to `specs/<folder>` only when exactly one folder under `specs/` matches.
   - Any other value is passed unchanged. The evaluator reports that ID as `inconclusive`, and the
     other IDs are still evaluated.
3. Remove duplicates after resolution, keeping the first occurrence order.

## Hook invocation

This repository registers this skill as a mandatory hook on every Spec Kit lifecycle event in
`.specify/extensions.yml` (constitution v2.4.0). You are in hook context when a native Spec Kit
command emits `EXECUTE_COMMAND: dev-spec-status` for one of its pre-hooks or after-hooks. The hook
entry carries no arguments, so these rules decide the target:

1. **Explicit IDs given**: evaluate those IDs, as described under Input.
2. **No IDs, and the triggering command resolved one spec**: pass that spec's project-relative ID
   as this skill's argument and evaluate exactly that ID. Take it only from the triggering
   command's own resolution: its `FEATURE_DIR`, or the explicit target it was run with. Never take
   it from `.specify/feature.json`, the branch, or the open file.
   - `after_specify`: the newly created spec.
   - Before and after Clarify, Plan, Tasks, Checklist, Analyze, Implement, and Converge: the spec
     the command resolved.
3. **No IDs, and no single target spec**: `before_specify` (the spec does not exist yet),
   `before_constitution` and `after_constitution` (not about a spec), and any command that
   resolved no single spec. Print exactly one line,
   `dev-spec-status: skipped (no spec in scope for <event>)`, and run no evaluation. Never fall
   back to another source for the target.
4. **Results**: present them as described under Present results, prefixed with the event, for
   example
   `after_implement: specs/013-dev-status-hooks — corrected: Draft → Completed   [target]   reasons: …`.
5. **Failures**: report the failure once, as described under Failures, and do not retry. Always
   return control to the triggering command. A pre-hook failure never stops the command, and an
   after-hook failure never changes its outcome.

Outside hook context, no IDs still means: show the usage and stop.

## Run

1. Pick the interpreter: `python` on Windows, `python3` on Linux and macOS. Run it with
   `--version` and confirm it reports Python 3. If it does not, report the failure and stop.
2. From the repository root, pipe exactly one JSON object with the resolved IDs to the evaluator:

   ```text
   {"spec_ids": ["specs/<id-1>", "specs/<id-2>"]} | <python> src/factory/scripts/status.py evaluate
   ```

   On PowerShell, pipe the JSON as a single-quoted string, for example
   `'{"spec_ids":["specs/011-unified-status-evaluation"]}' | python <helper above>`.
   Run it once. Do not run any other helper mode.
3. Parse the standard output as JSON.

## Present results

If the exit code is 0 and the top-level `status` is `ok`, present one line per entry of `specs`,
in the order returned. Named specs come first, in the order you passed them, followed by any
dependents:

```text
<feature> — <outcome>: <previous> → <status>   [<role>]   reasons: <rule>/<code>, ...
  diagnostic: <code>: <detail>
```

- Copy `feature`, `outcome`, `previous`, `status`, `reasons`, and `diagnostics` verbatim.
- `unchanged`: show `<previous>` once.
- `corrected`: the evaluator confirmed the Status write.
- `inconclusive`: list every diagnostic. When `status` is `null`, show it as `(not written)`.
- `role` is `target` for a named spec. Label a `dependent` result as a **dependent correction**
  when its outcome is `corrected`, or as an **inconclusive dependent write** otherwise.
- End with one summary line counting the results by outcome.

## Failures

If the interpreter is unavailable, the exit code is not 0, the top-level `status` is not `ok`, or
the output is not valid JSON, report the helper's `message` (or its standard error), state that no
correction is claimed, and stop. Do not retry the evaluation automatically.

## Status without evidence

This repository records no Factory evidence, so evaluation can only confirm:

- `Completed`: every task in `tasks.md` is checked (P2).
- `Ready`: a `Ready` or `Completed` spec with both checked and unchecked tasks (FR-004a).

Any other spec is demoted to `Draft`. Status hooks run on pre-implementation events, so an
author-set `Ready` is demoted to `Draft` before implementation starts, because its readiness
cannot be confirmed. Specs therefore move `Draft` → `Completed`, and `Ready` arises only through
FR-004a.

## Prohibitions

- No other modes of the helper and no installed Factory command. Only the single evaluate
  invocation above.
- No Factory evidence: do not record Plan, Tasks, or Analyze evidence, and do not write under
  `.specify/factory/`.
- No hook management: do not register or invoke Spec Kit hooks yourself, and keep working on
  demand without them. Handling hook context as described above is part of this skill.
- Do not read or change `.specify/feature.json`.
- No Git or remote operations: do not stage, commit, revert, or push. The only files changed are
  the Status lines the evaluator itself writes.
- Do not prompt for Status values, edit Status by hand, run Analyze, or regenerate artifacts.

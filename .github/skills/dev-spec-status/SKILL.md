---
name: "dev-spec-status"
description: "Development-only: evaluate the Status of named specs in this repository with Factory's Status evaluator, run from source. Evaluate-only. Use after /speckit-implement or /speckit-converge for that spec, or on demand."
compatibility: "Only for the speckit-factory development repository; requires src/factory/scripts/status.py and Python 3"
metadata:
  scope: "development-only; never packaged with the extension"
  governance: "constitution v2.3.0, Status evaluation exception"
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

1. **No spec IDs**: show this usage and stop without running the evaluator:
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

Any other spec is demoted to `Draft`. That includes an author-set `Ready` spec before
implementation starts, because its readiness cannot be confirmed. Evaluate such a spec before
implementation only when that demotion is intended.

## Prohibitions

- No other modes of the helper and no installed Factory command. Only the single evaluate
  invocation above.
- No Factory evidence: do not record Plan, Tasks, or Analyze evidence, and do not write under
  `.specify/factory/`.
- No Spec Kit hooks: do not register, invoke, or depend on hooks.
- Do not read or change `.specify/feature.json`.
- No Git or remote operations: do not stage, commit, revert, or push. The only files changed are
  the Status lines the evaluator itself writes.
- Do not prompt for Status values, edit Status by hand, run Analyze, or regenerate artifacts.

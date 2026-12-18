# Contract: Graduate controller and workflow

`workflows/graduate.py` is the controller; `workflows/graduate.yml` is the workflow. Both ship in
the Graduate skill folder and are registered as resources of `speckit.factory.graduate`.

## Controller command line

```text
python3 graduate.py <subcommand> [options]
```

Every subcommand runs from the project root, prints exactly one JSON object on stdout, and exits
`0` on success or `1` on failure with `{"error": "<message>", "kind": "<kind>"}`. Diagnostics go to
stderr.

| Subcommand | Called by | Effect |
|---|---|---|
| `consent status` | command | `{"consent": "valid" \| "missing" \| "stale", "text": "<consent text>"}`. `stale` means a record exists for this user with a different scope. |
| `consent grant` | command | Writes the record for the current user and scope. |
| `consent revoke` | command | Deletes the current user's record; `{"removed": true \| false}`. |
| `status --feature <dir>` | command | The graduation state summary: `state` (`new`, `waiting`, `ready_to_run`, `running`, `interrupted`, `failed`, `done`), pending questions, failure, result, Analyze counts, whether plan or tasks exist, and for a held lease its age and when it expires. `interrupted` means `in_flight` is set without a fresh lease; it is reported as a `phase_error` for that phase and round. |
| `answer --feature <dir> --payload <json>` | command | Validates `{"answers": {...}}` against the pending questions. Valid: stores them. Invalid: exit `1`, kind `invalid_answers`, state unchanged. |
| `begin --feature <dir> [--holder <token>] [--regenerate confirmed]` | workflow | Checks consent, acquires the lease for `holder` (generated when empty; a stale lease is taken over), creates or loads the state, clears a stale `in_flight`, and refuses a new graduation whose `plan.md` or `tasks.md` exists without `--regenerate confirmed`. Returns `{"holder": "<token>"}`. |
| `next --feature <dir> --holder <token>` | workflow | Renews the lease and decides: `{"action": "phase", "request": "<path>"}` (and sets `in_flight`) or `{"action": "stop"}` when answers are pending, a result is set, or this run recorded a failure. |
| `record --feature <dir> --holder <token>` | workflow | Reads the outcome file of the current request, validates it, applies the transition table and clears `in_flight`. Invalid output or an `error` outcome records the failure for this run and still exits `0`, so the loop reaches `end`. |
| `end --feature <dir> --holder <token>` | workflow, command | Releases the lease. Exits `1` with the failure's kind when this run recorded a failure, or records `budget_exhausted` and exits `1` when the state still has a phase to run. The command also calls it after a workflow run that ended abnormally. |

Failure kinds: `consent_missing`, `consent_stale`, `lease_held`, `regenerate_unconfirmed`,
`invalid_answers`, `invalid_output`, `phase_error`, `inconsistent_analyze`, `budget_exhausted`,
`state_invalid`.

The `consent_missing` and `consent_stale` errors name the cause and how to give consent: run
`/speckit-factory-graduate` (FR-021).

## Workflow

```yaml
inputs:
  feature:    { type: string, required: true }
  regenerate: { type: string, default: "" }
  holder:     { type: string, default: "" }
steps:
  - id: begin            # graduate.py begin (consent, lease, state)
  - id: drive
    type: do-while
    max_iterations: 64
    condition: "{{ steps.decide.output.data.action == 'phase' }}"
    steps:
      - id: decide       # graduate.py next
      - id: run
        type: if
        condition: "{{ steps.decide.output.data.action == 'phase' }}"
        then:
          - id: phase    # phase.py, env GRADUATE_REQUEST={{ steps.decide.output.data.request }}
          - id: record   # graduate.py record
  - id: end              # graduate.py end
```

- Every step is a `shell` step with `output_format: json` (except `phase`), run through
  `python3 -c` with `runpy` and `SPECKIT_WORKFLOW_DIR`, as Prepare does.
- The workflow has no gates and no answer inputs. It never pauses.
- 64 iterations cover the longest run without a pause: a remediation round that asks nothing runs
  at most 4 phases, and 5 such rounds plus the first pass stay well below 64. If the budget still
  runs out, `end` fails with `budget_exhausted` and the next run continues.
- Phase failures do not fail a step: `phase` always writes an outcome file, `record` stores any
  failure and exits `0`, the next `decide` returns `stop`, and `end` releases the lease before it
  fails the run. A run that still ends abnormally (a crashed step or a killed process) leaves
  `in_flight` set; the command then calls `end` with its holder token to release the lease, and
  `status` reports the interrupted phase. A lease nobody releases expires after 20 minutes.

## Phase launcher changes

`phase.py` reads `GRADUATE_REQUEST`, takes `phase` and `prompt` from the request, and writes the
validated outcome to the request's `outcome` path as well as stdout. Launcher failures (Copilot
missing, non-zero exit, timeout, unparsable output) are written as an `error` outcome with the
reason, and the step exits `0`; it exits non-zero only when the outcome file cannot be written.
JSONL parsing, tool-approval handling and failed-phase Status evaluation are unchanged.

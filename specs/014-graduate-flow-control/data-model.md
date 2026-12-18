# Data Model: Graduate Flow Control and Per-Repository Consent

All records are UTF-8 JSON, written to a temporary file and renamed into place. Unknown keys are
rejected, so a malformed or foreign file is treated as absent (consent) or as an error (state).

## Graduation state

`.specify/factory/local/graduate/<feature-key>/state.json`. One per feature per worktree. Each
workflow run's own results stay in Spec Kit's run storage; this file is the graduation's progress
across runs.

| Field | Type | Meaning |
|---|---|---|
| `schema` | integer, `1` | Format version. |
| `feature` | string | Project-relative feature directory, forward slashes. |
| `regenerate_confirmed` | boolean | The user allowed regenerating an existing `plan.md` or `tasks.md` (FR-015). |
| `next` | phase name or `null` | The phase to run next: `clarify`, `plan`, `tasks`, `analyze`. `null` once a result is reached. |
| `clarify_answered` | integer 0–5 | Answered rounds in the current Clarify loop. Reset when a remediation round starts at Clarify. |
| `remediation_round` | integer 0–5 | Remediation rounds started. |
| `findings` | list of findings | Blocking findings that the current remediation round resolves; empty in the first pass. |
| `pending` | pending questions or `null` | Questions waiting for the user. |
| `answers` | answers or `null` | Validated answers to `pending`, not yet applied. |
| `in_flight` | `{phase, round}` or `null` | Set by `next` when it hands out a phase request, cleared by `record`. Still set without a fresh lease means the phase was interrupted. |
| `last_analyze` | Analyze outcome or `null` | The most recent complete Analyze outcome. |
| `failure` | failure or `null` | Why the last run stopped with an error. |
| `result` | readiness or `null` | `ready`, `not_ready_clarification`, `not_ready_findings`; set once, ends the graduation. |
| `history` | list of entries | One `{phase, round, outcome}` per recorded phase, for reporting and tests. |

**Pending questions**: `{phase, round, questions}`. `questions` is the phase's list unchanged; each
item has a unique non-empty `id`, a non-blank `prompt` and optional `choices`.

**Answers**: `{question_id: answer}`. Valid only when it has exactly one non-empty string per
pending question ID, and, where a question has `choices`, the answer is one of them unchanged.

**Failure**: `{phase, round, kind, message, run}`. `kind` is `invalid_output`, `phase_error`,
`inconsistent_analyze` or `budget_exhausted`; these are the only kinds stored in state. `run` is
the lease holder of the run that recorded it, so `next` and `end` can tell a failure of the
current run from one left by an earlier run. The other controller failure kinds
(`consent_missing`, `consent_stale`, `lease_held`, `regenerate_unconfirmed`, `invalid_answers`,
`state_invalid`) are only returned as errors and leave the state unchanged.

### Lifecycle

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    absent(["No state"]) -->|first run| running["Running: next is set"]
    running -->|phase asks| waiting["Waiting for answers"]
    waiting -->|valid answers recorded| running
    waiting -->|cancelled or invalid answers| waiting
    running -->|invalid output or phase error| failed["Failed: failure is set"]
    failed -->|new run| running
    running -->|process killed| interrupted["Interrupted: in_flight set, lease not fresh"]
    interrupted -->|new run| running
    running -->|readiness reached| done(["Done: result is set"])
    done -->|Graduate run again| absent
```

Starting Graduate when `result` is set archives the old state and starts a new graduation.
Recording a valid phase outcome clears `failure`.

## Phase request

`<graduation folder>/request.json`, written by the controller for each phase.

| Field | Type | Meaning |
|---|---|---|
| `phase` | `clarify`, `plan`, `tasks`, `analyze` | Native skill to run. |
| `round` | integer | Remediation round, `0` in the first pass. |
| `continuation` | boolean | The request applies answers to earlier questions. |
| `prompt` | string | Full argument text for the native skill. |
| `outcome` | string | Path of the file the launcher writes the outcome to. |

## Phase outcome

One JSON object returned by each phase; the format is unchanged from spec 001
([phase outcome contract](contracts/phase-exchange.md)).

- `complete`: the phase finished. Analyze adds `critical`, `high`, `medium`, `low` (non-negative
  integers), `route` (`clarify`, `plan`, `tasks`, `none`), `findings` and `report`. `route` is
  `none` exactly when `critical` and `high` are both 0.
- `decision`: `questions`, at least one. Not allowed for a continuation.
- `error`: `message`.

## Consent record

`<consent folder>/<user-key>.json`; see [the consent record contract](contracts/consent-record.md)
for the folder and key.

| Field | Type | Meaning |
|---|---|---|
| `schema` | integer, `1` | Format version. |
| `user` | string | The OS account name that gave consent. |
| `scope` | string | SHA-256 hex digest of the consent text that was shown. |
| `granted_at` | string | UTC timestamp, ISO 8601. |

Valid only when `user` equals the current OS identity and `scope` equals the digest of the current
consent text.

## Lease

`<graduation folder>/lease.json`: `{holder, renewed_at}`. `holder` is a random token that the
command creates for each workflow run and passes as the workflow's `holder` input; a direct
workflow run without that input gets a token generated by `begin`. Only the same holder renews or
releases the lease, so the command can release it with `end` when a run ends abnormally. Stale when
`renewed_at` is more than 20 minutes in the past; a stale lease is taken over by the next `begin`.

## Transition table

`N` is the current Clarify loop's `clarify_answered`; `R` is `remediation_round`.

| Phase result | Condition | Next |
|---|---|---|
| Clarify `complete` | | `next = plan` |
| Clarify `decision` | `N < 5` | wait for answers |
| Clarify `decision` | `N = 5` | result `not_ready_clarification` |
| Clarify continuation `complete` | | `N += 1`, `next = clarify` |
| Plan or Tasks `complete`, or their continuation `complete` | | `next = tasks` or `analyze` |
| Analyze continuation `complete` | | as Analyze `complete` (the rows below) |
| Plan, Tasks or Analyze `decision` | | wait for answers |
| Analyze `complete`, `route = none` | | result `ready` |
| Analyze `complete`, blocking | `R = 5` | result `not_ready_findings` |
| Analyze `complete`, blocking | `R < 5` | `R += 1`, store findings, `next = route`; if `route = clarify`, `N = 0` |
| any `error`, invalid or inconsistent output | | failure with `run` = current holder; `next` unchanged; the run stops |
| continuation returns `decision` | | failure `invalid_output` |

Mixed findings pick the earliest affected artifact: `clarify` before `plan` before `tasks`. The
controller recomputes the route from `findings` and rejects an outcome whose `route` disagrees.

# Contract: Phase exchange

The phase prompts and outcome objects. Outcome objects are unchanged from spec 001; only the way
they travel changes ([controller contract](controller-cli.md#phase-launcher-changes)).

## Prompts

The controller builds each prompt. Every prompt names the feature directory, demands exactly one
JSON object as the final response and forbids questions in prose.

| Request | Prompt asks the phase to |
|---|---|
| Clarify, first pass | Ask its clarification questions without editing (`decision`), or reply `complete` if it has none. |
| Clarify, remediation round | Ask the questions needed to resolve the listed spec findings without editing (`decision`), or resolve the findings in `spec.md` and reply `complete`. |
| Clarify continuation | Apply the given answers to `spec.md` (and the listed findings in a remediation round), then reply `complete`. |
| Plan, Tasks | Create or update the artifact, addressing listed findings; ask before work that depends on a decision. |
| Plan, Tasks continuation | Finish the artifact using the given answers. |
| Analyze, Analyze continuation | Analyze read-only and return counts, route, findings and report. |

Continuations embed the original `decision` object and the answers payload, and must not return
`decision`.

## Outcome objects

```json
{"phase": "plan", "outcome": "complete"}
{"phase": "plan", "outcome": "decision", "questions": [{"id": "q1", "prompt": "…", "choices": ["A", "B"]}]}
{"phase": "plan", "outcome": "error", "message": "…"}
{"phase": "analyze", "outcome": "complete", "critical": 0, "high": 1, "medium": 2, "low": 0,
 "route": "plan", "findings": [{"id": "F1", "severity": "HIGH", "artifact": "plan", "summary": "…"}],
 "report": "…"}
```

## Validation (controller `record`)

The outcome is rejected as `invalid_output` when any of these holds:

- It is missing, not a single JSON object, has duplicate keys, or `phase` differs from the request.
- `outcome` is not `complete`, `decision` or `error`.
- `decision` has no questions, a question without a unique non-empty `id` or non-blank `prompt`,
  or `choices` that are not a non-empty list of strings.
- A continuation returns `decision`.

An Analyze `complete` is rejected as `inconsistent_analyze` when a count is not a non-negative
integer, `route` is unknown, `route` is `none` while `critical` or `high` is non-zero (or the
reverse), a finding's `severity` or `artifact` is unknown, the findings do not match the counts, or
`route` is not the earliest artifact among the findings.

An `error` outcome is recorded as `phase_error` with its message.

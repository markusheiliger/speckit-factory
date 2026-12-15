# Graduate Skill Contract

**Feature**: [spec.md](../spec.md)

## User-facing entry point

- **Command identifier**: `speckit.speckit-factory.graduate`
- **Purpose**: Graduate the currently selected feature through clarification, planning, task
  generation and analysis.
- **Input**: Optional natural-language context or a user's response to a pending workflow
  question. The selected feature remains governed by the consumer project's normal Spec Kit
  feature-selection behavior.
- **Output**: The phase outcome, paths to generated/updated feature artifacts, analysis findings,
  readiness state and, when applicable, workflow run ID and recovery instruction.

## Bundled workflow resource

- **Source file**: `workflows/graduate.yml` in the extension package.
- **Installed location**: a copied resource within the generated graduate skill directory.
- **Invocation**: `specify workflow run <local-path-to-the-copied-workflow.yml> --json`.
- The workflow MUST NOT be installed in `.specify/workflows/` or invoked by a registry ID. The
  extension's install copy under `.specify/extensions/` is only the source of the skill folder's
  copy and MUST NOT be run directly.
- The skill MUST resolve the actual installed resource path inside its own skill folder; it MUST
  NOT assume the process working directory is the skill directory.

## Integration support

- Require active `integration: copilot` and `integration_settings.copilot.parsed_options.skills`
  equal to `true` in `.specify/integration.json`, plus Copilot CLI for headless workflow steps.
  Merely listing Copilot among installed integrations is insufficient.
- Otherwise, or when the workflow file is missing from the skill folder, the skill MUST stop
  before running anything and report what is unsupported or missing. It MUST NOT fall back to
  another location.

## Pre-run confirmations

- The skill MUST tell the user that workflow steps run headless with automatic tool approval and
  MUST start only after explicit consent.
- If `plan.md` or `tasks.md` already exists for the feature, the skill MUST ask the user to confirm
  regeneration. That confirmation also covers regeneration by remediation rounds in the same run.
- Declining either confirmation stops without changes.
- Explain that captured output and answers can persist in local run state; do not solicit secrets.

## Workflow behavior

1. Validate that the selected feature and required prerequisites are present.
2. **Clarify loop** (at most 5 answered rounds plus one final discovery pass). Each round runs
   `speckit.clarify` pass 1 to list questions without changing the spec. If there are questions,
   the next unused gate of `clarify_verdict_1..5` pauses the run, the skill asks the user and
   resumes the same run, and pass 2 runs `speckit.clarify` with the answers. Rounds repeat until
   pass 1 finds no questions. When pass 1 still finds questions after 5 answered rounds, the
   pool is exhausted: the run records `clarify_limit`, skips all later phases and completes.
3. **Graduate loop** (the first pass plus at most 5 remediation rounds). The first pass runs
   `speckit.plan`, `speckit.tasks` and `speckit.analyze`. While the latest Analyze outcome reports
   CRITICAL or HIGH findings, a remediation round returns to its `route`:
   - `clarify`: run one fix round (`speckit.clarify` with the findings: pass 1 lists any
     questions, an unused `fix_spec_verdict_1..5` gate pauses for them, pass 2 resolves the
     findings and applies answers), then Plan, Tasks and Analyze;
   - `plan`: run Plan with the findings, then Tasks and Analyze;
   - `tasks`: run Tasks with the findings, then Analyze.
   The findings travel in the returning phase's `input.args`. Plan, Tasks and Analyze decisions use
   the next unused gate of `plan_verdict_1..6`, `tasks_verdict_1..6` and `analyze_verdict_1..6`.
   Each iteration ends with `validate_analyze`, which checks the Analyze outcome rules below.
   If they fail, it runs `exit 1` and fails the run. This happens before the loop condition is
   evaluated and before any route branch can run, so remediation never starts from an
   unvalidated outcome.
4. Do not show a continue-only decision when pass 1 finds no questions; skip the gate and pass 2.
5. Apply the phase decision contract below to every required decision. Optional offers after a
   phase finishes are not required decisions.
6. Do not run dependent phases after an unresolved required decision, failed prerequisite,
   failed phase or invalid outcome.
7. Report `completed`, `paused`, `failed` and `aborted` distinctly. After a completed run, derive
   readiness from the last outcomes only:
   - **ready**: the final Analyze outcome has `critical` and `high` equal to 0;
   - **not ready (findings)**: the final Analyze outcome still has CRITICAL or HIGH findings after
     the 5th remediation round; list them;
   - **not ready (clarification)**: `clarify_limit` was recorded; list the remaining questions;
   - **unknown**: the run failed or did not finish, including when `validate_analyze` rejected an
     Analyze outcome; never reported as ready.
   List MEDIUM and LOW findings without blocking. A completed run alone is not readiness.
8. Preserve completed artifacts and expose the run ID and actionable resume/retry guidance when
   execution pauses or fails.
9. Do not create a new feature, implement code, commit, push or release.

## Phase decisions

Each captured command must return one complete JSON object. This is the output requested
by Graduate, not an assumption that Spec Kit converts prose into a decision. Accept only a
successful, uninterrupted, non-truncated capture for the expected phase:

- `{"phase":"plan","outcome":"decision","questions":[{"id":"storage","prompt":"Which store?","choices":["Local","Remote"]}]}`
  requests input. Require at least one question, unique non-empty IDs, non-blank prompts and,
  if provided, distinct non-empty choice strings. Omit choices for free text. The phase must
  not perform work that depends on the answer.
- `{"phase":"plan","outcome":"complete"}` permits advancement only after the expected
  artifacts are available. Clarify pass one with no questions leaves the spec unchanged.
- Analyze completes with
  `{"phase":"analyze","outcome":"complete","critical":0,"high":1,"medium":2,"low":0,"route":"plan","findings":[{"id":"C1","severity":"HIGH","artifact":"plan","summary":"..."}],"report":"..."}`.
  Counts are non-negative JSON integers. `findings` lists every CRITICAL and HIGH finding with the
  earliest artifact it affects (`spec`, `plan` or `tasks`). `route` is `clarify` if any of
  them affects `spec`, else `plan` if any affects `plan`, else `tasks`; it is `none` exactly when
  `critical` and `high` are 0.
- `validate_analyze` checks the effective Analyze outcome. That is the Analyze continuation's
  outcome when Analyze asked a question in the current iteration; otherwise it is Analyze's own
  result. The outcome must have `phase` set to `analyze`, `outcome` set to `complete`, and a
  `route` from the allowed set. `critical` and `high` must be non-negative JSON integers; a
  missing or null value, string, boolean, float, list or object is rejected. `route` must be
  consistent with these counts. Unparseable or noisy output fails at `from_json`. Any failure
  stops the run before routing. The skill then reports the blocked phase, round and run ID, and
  readiness is unknown. Loop and route conditions read only an outcome this step accepted.

Use `clarify`, `plan`, `tasks` or `analyze` for the phase; the Clarify fix round also uses
`clarify`. Route a decision to the next unused gate of its site's pool with the structured
request in `gate.message`. A continuation that returns another decision fails the run with a
message to rerun after resolving it; it is not treated as complete. Run and resume with
non-interactive stdin and `--json`. The skill checks `run_id`, `status: paused`, gate step and
requesting phase. The gate step ID is the verdict input name; if `current_step_id` is reported
as `<loop>:<id>:<n>`, use `<id>`. Present the phase, prompt and choices unchanged, not the gate's
control options.

Collect one answer per question. Keep text or the exact selected choice as a string keyed by
question ID, for example `{"storage":"Local"}`. Validate against the pending request, including
choice membership, before resuming. Invalid, missing or cancelled answers leave the same gate
pending: send neither a verdict nor a resume, report the run ID, and let the user return with
`specify workflow status <run_id> --json` and answer through Graduate. Never treat an explicit
negative answer as cancellation.

On return, recheck the same pending gate and feature. Allow one resume at a time. Supply
`specify workflow resume <run_id> --input plan_verdict_2=approve --input plan_answers=<payload> --json`
for the second Plan decision, substituting the paused gate ID and the site's answers input
(`clarify_answers`, `fix_spec_answers`, `plan_answers`, `tasks_answers` or `analyze_answers`)
elsewhere. The payload is `{"gate":"<gate id>","answers":{"<question id>":"<answer>"}}` serialized
as one argument, not shell code; `--input` trims outer whitespace, which the braces protect.
`approve` only releases the gate; it never substitutes for an answer. Validate the payload
again before forwarding it as data in the requesting command's `input.args`; the continuation
rejects a payload whose `gate` does not match its request. Resume the unfinished phase, not a
suspended Copilot process. Never approve a gate other than the paused one or reuse an earlier
verdict.

For malformed, missing, mismatched or prose-only results, stop before dependent work or
readiness reporting. Report the blocked phase, run ID, completed artifacts and how to correct
the missing information and retry. Never guess a question from prose, assume no questions,
or automatically resume. Actual runner aborts are terminal, unlike cancelled questions.

## Compatibility

- The extension manifest MUST declare the core command dependencies used by the workflow and
  Copilot CLI under `requires.tools`.
- Target `>=1.4.8`; verify local YAML execution, command capture, structured outcomes,
  `do-while` loops, single-use gate pools and gate/resume behavior on the declared baseline.
- Shell steps use only `echo` and `exit`, which behave the same under `cmd` and `sh`.
- Workflow schema and command fields MUST conform to the official
  [Workflow API](https://github.github.io/spec-kit/workflows/api.html).

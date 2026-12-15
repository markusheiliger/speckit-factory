# Research: Graduate Skill

**Date**: 2026-12-15
**Feature**: [spec.md](spec.md)

## Workflow file path invocation

**Decision**: Package the YAML as a declared resource of the graduate skill command and pass the
installed skill-local YAML path as the positional `source` argument to `specify workflow run`.
Do not install the YAML in the consumer project's normal `.specify/workflows/` directory.

**Rationale**: The installed CLI 1.4.8 help shows `specify workflow run [source]`, where `source`
is a workflow ID or YAML file path; it has no `--path` option. The upstream
[Workflow CLI reference](https://github.github.io/spec-kit/workflows/cli.html#run-a-workflow)
documents the same syntax. The user confirmed that the intended contract is the supported local
YAML path, not a literal named option.

**Alternatives considered**:

- Invoke a workflow by installed ID: rejected because that requires installation into the
  consumer project's workflow registry and does not keep the definition with the skill.
- Add `--path`: rejected because the inspected CLI and upstream documentation do not provide this
  option.
- Store the workflow in `.specify/workflows/`: rejected by the feature's explicit distribution
  and isolation requirements.

## Extension skill resource packaging

**Decision**: Register the skill command in `extension.yml` and declare the workflow YAML in its
`resources` list.

**Rationale**: The official
[extension development guide](https://github.github.io/spec-kit/extensions/developing.html#skill-resources)
defines command resources as extension-root-relative files copied into each generated skill
directory, preserving their relative paths. Resource-copy mode prevents path rewriting, so the
skill contract must use a reliable path to the copied resource rather than assume the shell's
working directory is the skill directory.

**Alternatives considered**:

- Depend on a workflow file in the extension source checkout: rejected because consumers install
  the extension independently and may not have its source repository.
- Rely on current working directory for a relative workflow path: rejected because the official
  guide says the agent shell's working directory is not guaranteed to be the skill root.

## Skill-folder location and integration support

**Decision**: Treat the graduate skill's own folder as the only valid workflow location. Before
running, the skill (1) reads `.specify/integration.json` and confirms the active integration is
`copilot` installed with skills as folders, and (2) confirms `workflows/graduate.yml` exists in its own skill
folder. If either check fails, it stops with an explicit unsupported or missing-resource report
and never looks for the workflow under `.specify/`.

**Rationale**: The clarified spec (FR-003, FR-013) requires the workflow to live where the skill
lives and restricts support to the Copilot integration in the skills layout. Only Copilot's
headless dispatch behaviour (Copilot CLI, `--yolo` auto-approval) has been verified, and FR-014's
consent wording describes it; other integrations can be added later as a minor version.
`.specify/integration.json` records
the active integration and its parsed options, for example `"skills": true` for Copilot. The
[extension development guide](https://github.github.io/spec-kit/extensions/developing.html#skill-resources)
states that command resources are copied only into generated skill folders; Markdown and TOML
command outputs get no copies. So the file's presence next to the skill confirms both the
location and skills support.

**Alternatives considered**:

- Fall back to running the extension install copy under `.specify/extensions/`: rejected by
  FR-003; that copy is only the source of the skill folder's copy.
- Search the repository for any `graduate.yml`: rejected because it could pick up an unrelated
  or stale workflow and is not deterministic.

## Analysis readiness threshold

**Decision**: Report the feature as ready for implementation only when the final Analyze outcome
reports 0 CRITICAL and 0 HIGH findings. MEDIUM and LOW findings are listed without blocking or
triggering remediation. Read the counts from structured outcome fields, not from report prose.

**Rationale**: The 2026-12-15 clarification superseded the earlier CRITICAL-only threshold so that
Graduate drives specifications through to readiness. The native analyze command already rates
findings as CRITICAL, HIGH, MEDIUM or LOW; Graduate asks it to also return those counts as JSON so
the workflow can evaluate loop conditions deterministically.

**Alternatives considered**: CRITICAL only (superseded; HIGH inconsistencies reached
implementation); including MEDIUM (not chosen by the user); reading a `CRITICAL: <n>`
line from the report text (expressions cannot parse Markdown, and a missing line could not drive
a loop).

## Headless dispatch and Clarify rounds

**Decision**: Each Clarify round runs in two passes inside the workflow. Pass 1 runs
`speckit.clarify` with an instruction to list its questions and recommended answers without
changing the spec. If it lists any, a gate pauses the run; the skill reads the questions from the
run, asks the user, and resumes the same run with that gate's verdict and the answers. Pass 2 runs
`speckit.clarify` with those answers. Rounds repeat until pass 1 finds no questions, for at most
5 answered rounds plus one final discovery pass. Before starting, the skill tells the user that
steps run headless with automatic tool approval and requires explicit consent, and it checks that
Copilot CLI is available.

**Rationale**: The
[Copilot integration reference](https://github.github.io/spec-kit/integrations/copilot.html#runtime-events-and-workflow-permissions)
states that workflow steps require Copilot CLI separately from the IDE setup, run headless, and
add `--yolo` (automatic tool approval) by default unless `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` is set.
A headless clarify step cannot ask the user mid-step, so questions must cross a gate. Disabling
auto-approval would stop headless steps from writing artifacts, so explicit up-front consent keeps
the approval visible (constitution Principle IV). The user chose the two-pass design and, later,
repeating rounds until discovery is clear. A final discovery pass after the 5th answered round
lets the limit report the questions that remain rather than an unknown state.

**Alternatives considered**:

- Run clarify interactively in the skill before the workflow: rejected by the user because the
  workflow would no longer cover clarification.
- Set `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0`: rejected because headless steps could not write
  feature artifacts without interactive approval.
- A single Clarify round: rejected because answers can introduce new ambiguities that would reach
  planning unchecked.

**Risk**: Pass 1 depends on `speckit.clarify` honouring a "list questions only" instruction when
headless. The consumer-project validation (quickstart) must confirm that the spec is unchanged
after pass 1.

## Phase decisions and run recovery

**Decision**: Pause at a workflow step boundary, not inside a headless command. Use the
[decision contract](contracts/graduate-skill.md#phase-decisions) for all four phases. Require
an explicit completion or decision result before advancing. A decision ends that command
without completing its phase; after the gate, another invocation of the same native command
receives the answers. This is a Graduate convention, not a built-in native command response.

**Rationale**: The
[Workflow CLI reference](https://github.github.io/spec-kit/workflows/cli.html) documents
interactive input prompts, JSON run outcomes that expose a paused gate and its choices, and
`specify workflow resume <run_id> --input key=value`. The
[Workflow API reference](https://github.github.io/spec-kit/workflows/api.html#state-persistence-and-resume)
documents persisted run checkpoints and resumption. It also notes callers must ensure only one
resume invocation is active per run ID.

**Verification (Spec Kit 1.4.8)**: A disposable local YAML workflow paused at a conditional
Plan gate, then at Tasks and Analyze gates. A status read left the first gate pending.
Three non-interactive resumes of run `2c6e5111` supplied distinct phase verdicts and string
inputs. The next gate echoed each value exactly, including doubled spaces, `=`, `&`, quotes,
Unicode and a newline. A later probe showed that `specify workflow resume --input` strips
leading and trailing whitespace from each value, so answers travel inside a serialized JSON
payload whose outer characters are braces. The gate's options were control verdicts, not user
choices. The
[gate reference](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#L469-L502)
explains why a non-empty default or a reused approval can bypass a later pause.

The [Copilot adapter](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/integrations/copilot/__init__.py#L451-L551)
dispatches a non-interactive process. [Command capture](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#L54-L157)
is opt-in, may include progress text and persists unredacted output. Use `capture: true` and
[workflow expressions](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/expressions.md)
to check capture flags and parse the complete result with `from_json`. Pass response data
through `input.args`, not `options` or shell source. The probe did not run Copilot or prove
that native commands honor the result format or consume answers. Verify these separately in
the consumer scenarios; a noisy or invalid result must block, never imply success.

**Alternatives considered**:

- Restart the workflow from the beginning after a decision: rejected because resume preserves
  completed work.
- Treat cancellation as a gate rejection: rejected because it can terminate the run. Leave
  the gate untouched. Do not use a gate verdict to carry arbitrary text or infer it from prose.
- Treat a paused or failed run as successful: rejected because that would misreport readiness and
  could skip required user input or phases.

## Bounded loops with pause and resume

**Decision**: Implement both loops with the native `do-while` step and `max_iterations: 6`:
Clarify (5 answered rounds plus a final discovery pass) and Graduate (the initial
Plan → Tasks → Analyze pass plus 5 remediation rounds). Derive readiness and limit outcomes from
the final phase results, not from how the loop ended.

**Rationale**: The installed 1.4.8 runner
([do-while step](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/do_while/__init__.py))
always runs the body once and re-evaluates `condition` after each iteration. The execution tree
persists each iteration, so a resume replays completed iterations from state instead of
rerunning them. `steps.<id>` always holds the latest iteration's result, so loop conditions and
later steps read the most recent discovery or analysis. Steps nested below the direct loop body
keep their plain IDs in `current_step_id`; direct body steps of later iterations are reported as
`<loop>:<id>:<n>`. Reaching `max_iterations` ends the loop as completed and the run continues; no
error is raised.

**Verification (Spec Kit 1.4.8, disposable local workflows, no Copilot)**: A `do-while` loop with
a gate in its body paused inside iteration 1, and a resume continued the same run into
iteration 2. A 3-iteration loop whose condition stayed true ended as completed at the cap and
ran the following step.

**Alternatives considered**:

- `while` loops: rejected because both loops must run their body at least once.
- Letting the skill start a new run per round: rejected because it breaks same-run resume
  (SC-002, SC-006) and moves control flow into AI reasoning.

## Single-use decision gates

**Decision**: Give each decision site a pool of single-use gates: `clarify_verdict_1..5`,
`fix_spec_verdict_1..5`, `plan_verdict_1..6`, `tasks_verdict_1..6` and `analyze_verdict_1..6`.
A nested `if` chain selects the first gate whose `steps.<gate>.output.choice` is not `approve`.
Each gate ID equals its `verdict_input`, declared as a string input with an empty default.

**Rationale**: The [gate step](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/gate/__init__.py)
reads its verdict from `context.inputs`, and resume merges supplied inputs into the run for good.
Only a rejection with `on_reject: retry` clears a verdict. A probe with one gate in a 3-iteration
loop paused only in iteration 1: after `--input v=approve`, iterations 2 and 3 passed the gate
without pausing. With a 3-gate pool, the same run paused at `plan_verdict_1`, `plan_verdict_2`
and `plan_verdict_3` in turn and completed only after each was approved. A missing step reference
evaluates to `None`, so an unused gate is always selectable.

**Alternatives considered**:

- One gate per site: rejected because later rounds would skip the user (probed).
- A round counter in a shell step routed through `switch`: worked in the probe but needs Python or
  another interpreter whose syntax differs between `cmd` and `sh` (Principle V).
- Expressions that pick a verdict by round: rejected because the expression grammar has no
  conditional value or dynamic key lookup, and `and`/`or` return booleans only.
- Nested `workflow` calls per round: rejected because call targets must be installed registry IDs
  (FR-003).

## Remediation routing and outcome evaluation

**Decision**: Analyze returns `critical`, `high`, `medium` and `low` counts, its blocking
findings, the full `report`, and a `route` naming the earliest artifact affected by any CRITICAL or
HIGH finding (`clarify` for the specification, `plan`, `tasks`, or `none`). The workflow tests
`[steps.<id>.output.stdout | from_json] | map('<field>')` with `contains` or `join('')` and
membership in a literal list. It runs the Clarify fix step when the route is `clarify`, Plan when
it is in `[clarify, plan]` or on the first pass, Tasks for any route, and Analyze every
iteration. An explicit `validate_analyze` step is the last step in each iteration. It accepts the
effective Analyze outcome only if `phase` is `analyze` and `outcome` is `complete`. `route` must be
`clarify`, `plan`, `tasks` or `none`. `critical` and `high` must be non-negative JSON integers.
`route` must be `none` exactly when both counts are 0. Otherwise its `else` branch runs
`exit 1`, which fails the run. The effective outcome is the Analyze continuation's result if
Analyze asked a question in this iteration; otherwise it is Analyze's own result.

**Rationale**: Classifying which artifact a finding affects needs interpretation, so Analyze
supplies it; choosing the earliest route, sequencing reruns and counting rounds are deterministic
workflow logic. Each step ID appears once in the loop body, which keeps `steps.<id>` unambiguous.
Expressions were evaluated with the installed engine. Routing, blocking and first-pass guards
returned the expected values. With missing counts, however, the blocking condition was true while
no route branch matched. Remediation could therefore start without a target phase, so routing
alone does not fail closed. `map` returns `None` for a missing key, and `join('')` turns it into
`"None"`, so a non-empty check is insufficient. The accepted validation expression rejects
`null`, string, boolean, float, list and object values by checking their `to_json` form. It then
requires `>= [0]` and short-circuits, so it never raises. It returned true for the two valid
outcomes and false for all 10 invalid cases: missing counts, a single missing count, string,
negative, float, boolean, list and object counts, and both route/count mismatches. In real runs,
an invalid outcome executed `exit 1` and the run ended `failed` before the route step, including
inside a `do-while`, where no second iteration and no step after the loop ran. Progress text
before the JSON raised `from_json: invalid JSON`, which also failed the run. Returning to Clarify
runs one fix round, and that round's Analyze reports anything still unresolved, avoiding nested
5×5 loops.

**Continuation and stale-result probe (Spec Kit 1.4.8, no Copilot)**: Guard both
validation and the loop condition on the current `analyze` outcome. Use the
continuation only when that outcome is `decision`; otherwise use the direct result.
At the start of the next iteration, use the same guarded selection on the previous
validated results, before `analyze` overwrites its output. Skip route lookup on the
initial pass. The runner retains the last continuation result even when a later
iteration skips the continuation, so its presence is not a freshness test.

Disposable workflows with an actual gate and `resume --input` demonstrated:

| Stub sequence | Observed result |
|---|---|
| Decision → continuation missing `high` | Same run failed at validation; no route or post-loop step ran. |
| Decision → clear continuation | Same run completed without remediation. |
| Decision → blocking continuation with `route: plan` → direct clear result | Plan route ran once. The second round ignored the stale blocking continuation, completed and ran the post-loop step. |
| Decision → blocking continuation with `route: plan` → direct result missing `high` | The first remediation ran, but validation failed in the second iteration; no third round or post-loop step ran. |
| Direct clear result without any continuation | Completed without reading a missing continuation. |

**Alternatives considered**:

- Route on finding categories: rejected because categories such as inconsistency span artifacts.
- Always restart from Clarify: rejected because it rewrites unaffected upstream artifacts and asks
  needless questions.
- A `switch` with a branch per route: rejected because Plan and Tasks would need duplicate step IDs.
- Validation only through loop and route conditions: rejected because missing counts made the
  loop continue with no route (probed).
- A shell or Python validator: rejected because interpreters and quoting differ between `cmd`
  and `sh` (Principle V).

## Round-aware test fixtures

**Decision**: For structural tests, derive a copy of the actual workflow in a temporary
consumer project. Replace each native command step with a fixture dispatcher call,
preserving step IDs, gates, validation and loop logic. Give each command site (including
each continuation) its own ordered fixture sequence and persisted cursor in that project's
temporary files. Each dispatch emits the next fixture to stdout and records one call;
missing or exhausted fixtures fail rather than reusing a result. The files survive
`specify workflow resume` and are isolated between test cases. Pass an empty stdin pipe
to the runner; Windows `DEVNULL` did not reliably exercise the paused-gate path in the probe.

**Rationale and evidence**: A test-only Python dispatcher uses the existing test interpreter
(`sys.executable`, passed through an environment variable) and writes ASCII-escaped JSON
bytes. Use a fixed command with a quoted interpreter and test-owned step key:
`"%GRADUATE_TEST_PYTHON%" dispatch.py <key>` for `cmd`, or
`"$GRADUATE_TEST_PYTHON" dispatch.py <key>` for `sh`. Fixture data is read from disk, never
interpolated into shell source. Negative tests may opt into raw fixture bytes to exercise
malformed or noisy output. The Windows 1.4.8 workflow probe used this dispatcher under
`cmd`; separate calls under both `cmd` and Git's `sh` each consumed two fixtures in order
and produced the exact serialized JSON bytes (apart from the final newline), including
quotes, Unicode, newline, whitespace and shell metacharacters. This did not run the full
workflow on Linux or exercise Copilot.

**Alternatives considered**: One fixed outcome per step cannot exercise a change between
rounds. Shell-specific `echo` escaping embeds payloads in shell source and risks changing
the JSON; fixture files and a test-only dispatcher avoid that without a runtime dependency.

## Native command composition and compatibility

**Decision**: Delegate each phase to the native `speckit.clarify`, `speckit.plan`,
`speckit.tasks` and `speckit.analyze` commands. Use `>=1.4.8` as the initial supported baseline,
not a claim that this is the earliest release with gates.

**Rationale**: This is the version inspected and probed for local YAML, conditional gates,
`do-while` loops, single-use gate pools, expression filters and resume inputs. Gate support alone
does not establish capture and expression compatibility. Validate the complete flow on the
baseline before publishing compatibility.

**Alternatives considered**:

- Reimplement any phase inside the new skill: rejected as duplicate upstream behavior.
- Assume the extension's existing `>=0.1.0` requirement guarantees workflow/gate support:
  rejected because the existing version floor predates the workflow's documented gate contract.

## Implementation findings (Spec Kit 1.4.8)

Observed while implementing and testing the workflow with the fixture harness (no Copilot):

- **Paused gate in public output**: `specify workflow run --json`, `resume --json` and
  `status <run_id> --json` include `gate.step_id` and the evaluated `gate.message` for a paused
  run, and `status` lists per-step statuses. The skill reads the decision request there.
- **Final outcomes**: the public run and status JSON do not include step outputs. After a
  completed run, the skill reads the phase outcomes from the run's persisted checkpoint
  `.specify/workflows/runs/<run_id>/state.json` (`step_results.<id>.output.stdout`), applying the
  same effective-outcome rule as the workflow.
- **Fix round without questions**: when the Clarify fix discovery returns no questions, the
  `fix_spec_update` step resolves the specification findings directly; `fix_spec_apply` runs only
  after a fix-round decision. Neither reads a stale answer.
- **Per-phase result checks**: every captured command result is checked for its phase tag, an
  allowed outcome, non-empty questions for a decision and a non-truncated capture before
  dependent work. A continuation must return `complete`, so a second decision fails the run.
- **Unreachable pool exhaustion**: six loop iterations cannot exhaust a six-gate pool, so the
  `*_exhausted` branches are fail-safes. The test raises the loop cap in a test-only copy to
  exercise them.
- **Installation**: `specify extension add --dev` copied `workflows/graduate.yml` into
  `.github/skills/speckit-speckit-factory-graduate/` unchanged and registered no workflow under
  `.specify/workflows/`.
- **Test tooling**: the structure tests and harness parse YAML with PyYAML, declared in
  `requirements-dev.txt` as a development-only dependency.

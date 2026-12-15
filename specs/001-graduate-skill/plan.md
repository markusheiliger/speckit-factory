# Implementation Plan: Graduate Skill

**Branch**: `main` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-graduate-skill/spec.md`

## Summary

Add a user-invocable graduate skill to the extension and bundle its workflow as a resource in the
generated skill directory. The workflow drives the selected specification to ready-to-implement.
It repeats Clarify rounds until a discovery pass finds no questions, then runs Plan, Tasks and
Analyze. While Analyze reports CRITICAL or HIGH findings, it remediates from the earliest affected
phase and reruns the following phases and Analyze. Each loop is capped at 5 rounds. Required user
decisions in any phase pause the same run and resume it with the user's exact answer. The workflow
runs only from the graduate skill's own folder, by passing its local YAML path as the source to
`specify workflow run`. Integrations other than Copilot installed with skills as folders are
reported as unsupported.

## Technical Context

**Language/Version**: Markdown skill and YAML workflow; Spec Kit CLI 1.4.8 inspected and probed
locally.

**Primary Dependencies**: Spec Kit workflow runner (`do-while`, `if`, `gate`, `command` and
`shell` steps; `from_json`, `map`, `join` and `contains` expression filters) and the existing
`speckit.clarify`, `speckit.plan`, `speckit.tasks` and `speckit.analyze` commands. Copilot CLI,
which Spec Kit uses to dispatch workflow command steps headless and which is installed separately
from the IDE setup. Target Spec Kit `>=1.4.8`, the baseline probed for the loop, gate and resume
behavior below.

**Storage**: Existing consumer-project feature artifacts and Spec Kit workflow run state; no new
application data store.

**Testing**: Existing Python `unittest` suite in `tests/test_extension.py`, extended with
manifest/resource/package checks and structural workflow validation (gate pools, verdict inputs,
loop caps, routing conditions); round-aware stub runs and a representative independent
consumer-project acceptance run.

**Target Platform**: Only consumer projects with Copilot active, skills installed as folders
and Copilot CLI available. A skills folder alone does not establish support.

**Project Type**: Independently installable Spec Kit extension.

**Performance Goals**: No latency target specified. A run executes at most 6 Clarify discovery
passes and 6 Plan → Tasks → Analyze passes (the initial pass plus 5 remediation rounds); user input
may pause it indefinitely.

**Constraints**: The workflow YAML must be copied into the generated skill directory as a
declared extension resource and run by local file path from that directory only. It must not be
installed in `.specify/workflows/`; the extension's install copy under `.specify/extensions/` is
only the source of the skill folder's copy and is never run. Nested `workflow` calls resolve
registry IDs only, so the whole flow lives in one YAML file. Reject non-Copilot integrations and
Copilot's commands layout before execution. Headless steps auto-approve tools, so the skill
obtains explicit user consent before starting, and confirms before regenerating an existing plan
or task list; that consent covers regeneration inside the run. A gate verdict persists for the
rest of the run, so every decision uses a gate that has never been approved in that run. Loop caps
exit silently in the runner, so readiness is derived from the final phase outcomes, never from the
loop ending. Shell steps are limited to commands that behave identically under `cmd` and `sh`.
CRITICAL and HIGH findings block readiness.

**Scale/Scope**: One extension skill, one bundled workflow, four existing Spec Kit phases in two
bounded loops, focused packaging/contract tests and a consumer-project validation.

## Constitution Check

**Pre-research gate: PASS**

- **I. Spec-Driven Development**: This work is defined by `spec.md` with independently verifiable
  requirements, including FR-015/FR-016 and SC-006 for the loops.
- **II. Extension Over Modification**: The plan uses the extension manifest, declared skill
  resources and documented workflow step types; it does not modify Spec Kit core files.
- **III. Reuse Before Reinvention**: Clarify, plan, tasks and analyze remain native Spec Kit
  commands, and looping uses the runner's native `do-while` step. The extension adds only the
  missing orchestration, routing and user-facing graduation flow.
- **IV. Deterministic and Recoverable Execution**: The workflow, not the AI, sequences phases,
  counts rounds, evaluates loop conditions and routes remediation. AI is used to produce phase
  content, classify findings by affected artifact and formulate questions. Pauses, limits and
  invalid outcomes are explicit and resumable. Headless auto-approval requires explicit consent
  (FR-014).
- **V. Portability and Isolation**: The workflow is packaged with the skill and needs no
  interpreter beyond Spec Kit and Copilot CLI; shell steps use only `echo` and `exit`. Check
  Copilot identity and skills layout at runtime and document the restriction.
- **VI. Quality by Design**: Validate manifest/resource integrity, gate-pool structure, loop and
  limit cases, failure and interaction cases, and a representative consumer installation.
- **VII. Compatibility and Versioning**: Declare actual Spec Kit compatibility and preserve the
  public skill/workflow contract; release versioning remains SemVer.
- **VIII. Simplicity and Maintainability**: One workflow composes native commands and steps. The
  gate pools add repetition, justified under Complexity Tracking.

No constitutional exception is required.

## Research Decisions

Resolved technical uncertainty is recorded in [research.md](research.md). Notably:

- “Path option” means the supported local YAML path used as the workflow source.
- Spec Kit 1.4.8 `do-while` loops persist each iteration, and a gate paused inside an iteration
  resumes on the same run without replaying completed iterations.
- A gate's verdict input keeps its value for the rest of the run, so a single gate reused across
  rounds passes without pausing after its first approval. Each decision site therefore owns a
  pool of single-use gates selected by a nested `if` chain.
- Reaching `max_iterations` ends a loop as completed, so limits are detected from outcomes.
- `--input` trims leading and trailing whitespace; answers travel as a serialized JSON payload.
- Remediation routes to the earliest artifact named by Analyze's structured outcome.

## Project Structure

### Documentation (this feature)

```text
specs/001-graduate-skill/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── graduate-skill.md
├── checklists/
│   └── requirements.md
└── tasks.md                 # Generated later by /speckit-tasks
```

### Extension Source

```text
src/speckit-factory/
├── extension.yml            # Register skill command, resources and dependencies
├── commands/
│   └── graduate.md          # User-facing graduate skill source
└── workflows/
    └── graduate.yml         # Copied as a resource into the generated skill directory

tests/
├── test_extension.py        # Manifest, resource, package and workflow-structure checks
├── test_graduate_workflow.py # Stub-outcome workflow runs and installation check
├── graduate_harness.py      # Derives the stubbed workflow and drives specify run/resume
└── graduate_dispatch.py     # Test-only fixture dispatcher (per-step queues and log)

requirements-dev.txt         # Development-only test dependency (PyYAML)
```

**Structure Decision**: Keep the installable skill and its workflow source in the extension.
Declare `workflows/graduate.yml` as a resource of the graduate command so Spec Kit copies it
inside that command's generated skill folder. Invoke the copied YAML by its local path as
`specify workflow run <source>`, not by workflow ID and not from any location under `.specify/`.
Before running, the skill checks that the active integration is Copilot installed with skills as
folders and that the workflow file exists in its own skill folder; otherwise it stops with an
unsupported or missing-resource report.

## Phase 0: Research

Completed; see [research.md](research.md). Loop, gate-pool, routing and resume behavior were
probed on Spec Kit 1.4.8 with disposable local workflows that did not run Copilot. The probes
include effective-outcome validation after resume and stale continuation results from an
earlier round. Live native command behavior remains an acceptance obligation.

## Phase 1: Design

### Workflow structure

```text
clarify_loop (do-while, max_iterations 6, while a decision is pending and the pool is not exhausted)
├── clarify_discover            read-only discovery
├── if decision → gate pool clarify_verdict_1..5; pool exhausted → clarify_limit marker
└── if decision and not limit → clarify_apply
if clarify_limit not reached:
  graduate_loop (do-while, max_iterations 6, while CRITICAL or HIGH findings remain)
  ├── if route = clarify → fix_spec_discover → [decision → gate pool fix_spec_verdict_1..5] → fix_spec_apply
  ├── if first pass or route ∈ {clarify, plan} → plan → [decision → plan_verdict_1..6 → plan continuation]
  ├── if first pass or route ∈ {clarify, plan, tasks} → tasks → [decision → tasks_verdict_1..6 → continuation]
  ├── analyze → [decision → analyze_verdict_1..6 → analyze continuation]
  └── validate_analyze (if) → effective Analyze outcome valid? else analyze_invalid: shell `exit 1`
      (last body step: runs before the loop condition and before any next-round route branch)
```

- **Rounds**: the first `graduate_loop` iteration is the initial pass; each later iteration is a
  remediation round, so at most 5 remediation rounds run. The 6th Clarify iteration only
  discovers: if it still finds questions, the exhausted pool marks the limit and Plan never runs.
- **Gate pools**: each decision site has single-use gates; the nested `if` chain selects the
  first whose `choice` is not `approve`. The gate ID equals its verdict input name, declared with
  an empty default. An exhausted pool outside Clarify is unreachable and fails the run.
- **Phase outcomes**: every captured command returns one JSON outcome
  ([contract](contracts/graduate-skill.md#phase-decisions)). Workflow conditions read it with
  `[stdout | from_json] | map('<field>')`; noisy or invalid output raises and fails closed.
  A continuation that requests a second decision fails the run with an actionable message.
- **Analyze outcome validation**: an explicit `validate_analyze` step runs after Analyze, and
  after its continuation if Analyze asked a question. It checks the effective outcome, which is
  the continuation's when Analyze asked a question in this round and Analyze's own result
  otherwise. Guard the two reads on `steps.analyze`'s outcome, not on the presence of the
  continuation result, which persists when a later round skips it. Apply the same selection
  to the loop condition and to next-round routing before that round overwrites `steps.analyze`;
  the initial pass does not look up any prior route. The check requires `phase: analyze` and
  `outcome: complete`. It
  also requires a `route` from `clarify`, `plan`, `tasks` or `none`, and `critical` and `high`
  values that are non-negative JSON integers; any other type, including null, fails. `route` must
  be `none` exactly when both counts are 0. If the check fails, `analyze_invalid` runs
  `exit 1`, which fails the run. The loop condition and route branches therefore never read an
  unvalidated outcome. Without this step, missing counts made the loop condition report blocking
  findings while no route branch ran, so remediation could start without a target phase.
- **Remediation routing**: Analyze reports `critical`, `high`, `medium`, `low` counts and a
  `route` of `clarify`, `plan`, `tasks` or `none`. The route names the earliest artifact affected
  by any CRITICAL or HIGH finding. Route branches and the loop condition read only the effective
  outcome that `validate_analyze` accepted. The findings are passed to the target phase in its
  `input.args`.
- **Readiness**: derived after the run from the last outcomes: ready when the final Analyze
  reports 0 CRITICAL and 0 HIGH; not ready when blocking findings or Clarify questions remain at a
  limit. An invalid Analyze outcome fails the run before routing; readiness for a failed run is
  reported as unknown, never ready.

For each phase, capture and validate the native command result before scheduling dependent
work. Graduate presents each structured request, then resumes the same run with that gate's
verdict and the user's exact answers. Never replay completed steps. Cancelling a question
leaves the gate pending. Missing or unstructured output blocks the run with recovery
instructions; it is not a question for the skill to reconstruct.

Validate both the workflow controls and the real Copilot handoff in an independent project.
For structural tests, run a derived copy of the workflow with the
[round-aware fixture dispatcher](research.md#round-aware-test-fixtures) in place of native
commands. Assert dispatch order and counts as well as final status so a stale continuation
cannot silently trigger another round or mask a bad direct result. Keep the fixture queue,
cursor and platform launcher in development tooling only; verify the fixture transport
under both `cmd` and `sh`.

Do not accept a gate-only simulation as proof of SC-002 or SC-006. If native output cannot be
validated or the continuation cannot receive the answer, block delivery rather than bypass the
check.

- [Data model](data-model.md) defines the feature artifacts, user decision, rounds, analysis
  outcome and run lifecycle.
- [Contract](contracts/graduate-skill.md) defines the skill inputs, bundled workflow path,
  loops, routing and interaction behavior.
- [Quickstart](quickstart.md) defines consumer-project validation scenarios.

**Post-design Constitution Check: PASS (design)**. Native phase logic stays authoritative; loop
control, round limits and routing are deterministic workflow logic; limits and invalid outcomes
stop explicitly with recoverable state. Restricting support to the Copilot integration in the
skills layout is an isolated, documented integration dependency, justified because only
Copilot's headless dispatch has been verified (Principle V: agent independence is a SHOULD,
applied wherever practical). No unresolved constitutional violations remain.
The dispatcher is test-only and does not add an extension dependency (Principles V and VI).

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|--------------------------------------|
| 28 single-use gates in five pools with matching verdict inputs | A verdict persists for the run, so a reused gate would pass later rounds without asking the user (probed) | One gate per site auto-approves rounds 2+; a shell round counter needs a portable interpreter; nested workflow calls require registry installation (FR-003); restarting runs per round breaks same-run resume |
| Analyze returns structured counts and a route in addition to its report | Loop conditions and routing must be evaluated by the workflow, not inferred from prose | Parsing the Markdown report in expressions is not supported; letting the skill decide routing moves control flow into AI reasoning (Principle IV) |
| Long `validate_analyze` expression built only from `from_json`, `map`, `to_json`, `contains`, `join` and list comparison | The expression grammar has no type checks, and missing fields map to `None` rather than raising, so strict validation must be composed from these filters (probed) | Relying on loop and route conditions alone let missing counts start remediation without a route (probed); a shell or Python validator is not portable across `cmd` and `sh` (Principle V) |

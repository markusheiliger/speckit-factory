# Implementation Plan: Graduate Flow Control and Per-Repository Consent

**Branch**: `main` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/014-graduate-flow-control/spec.md`

## Summary

Graduate's loops move out of Spec Kit gates into a deterministic controller,
`workflows/graduate.py`, that decides every transition from a persisted graduation state. The
bundled workflow becomes a short, gate-free loop that asks the controller for the next phase, runs
it and records the outcome, and ends whenever the flow needs answers or reaches a result. The
command asks questions in the user's chat and starts a new workflow run to continue. Consent is
recorded once per OS user per clone, in the git common directory so all worktrees share it, and is
enforced by the workflow's first step. Research: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3 standard library only (`json`, `hashlib`, `os`, `pathlib`,
`secrets`, `ctypes` on Windows, `pwd` on POSIX); YAML for the Spec Kit workflow; Markdown for the
command and documentation.

**Primary Dependencies**: Spec Kit CLI 1.4.8 or later (`specify workflow run`, `do-while`, `if`,
`shell` steps with `output_format: json`, `SPECKIT_WORKFLOW_DIR`); Copilot CLI for phases.

**Storage**: Local JSON files: graduation state per feature in `.specify/factory/local/graduate/`
(self-ignoring folder, per worktree); consent records in `<git common dir>/speckit-factory/consent/`
or `.specify/factory/local/consent/` outside git ([data model](data-model.md)).

**Testing**: `unittest`; controller unit tests without Spec Kit or Copilot; end-to-end tests run
the shipped workflow with the real Spec Kit CLI and the existing fixture dispatcher in place of the
phase step.

**Target Platform**: Consumer projects on Windows and Linux (macOS best effort).

**Project Type**: Spec Kit extension (command, bundled workflow and helper scripts).

**Performance Goals**: Controller calls finish in well under a second; phase time is dominated by
Copilot.

**Constraints**: No Git CLI requirement; no new consumer dependencies; no edits to tracked ignore
rules; Windows environment variable size limits (requests and outcomes travel as files).

**Scale/Scope**: One graduation per feature at a time; at most 6 Clarify loops × 5 answered rounds
and 5 remediation rounds per graduation.

## Constitution Check

*Gate before Phase 0 and re-checked after Phase 1: **pass**, with the justified items in Complexity
Tracking.*

| Principle or gate | Assessment |
|---|---|
| I. Spec-Driven Development | Pass. The plan implements spec 014 and its 3 clarifications only. |
| II. Extension Over Modification | Pass. Uses documented workflow step types and `specify workflow run`; no Spec Kit file is modified. Reading `.git` follows git's documented repository layout. |
| III. Reuse Before Reinvention | Justified exception: a custom controller replaces workflow loops with gates, because v1.4.8 gates cannot pause twice in a run (research R1). Native Clarify, Plan, Tasks and Analyze skills still do all phase work. |
| IV. Deterministic and Recoverable Execution | Pass; this is the feature's purpose. Every transition is executable logic with defined inputs, outputs and failure kinds; interrupted graduations continue from persisted state. |
| V. Portability and Isolation | Pass with a carried-over item: workflow steps invoke `python3`, as the current Graduate and Prepare workflows do, because a shell step needs a command name; `python3` is declared in the manifest. Paths use `pathlib`; no separator, line-ending or case assumptions. |
| VI. Quality by Design | Pass. Tests cover every transition, limit and consent rule; end-to-end runs on Windows and Linux are recorded in [quickstart.md](quickstart.md). |
| VII. Compatibility and Versioning | Pass with migration guidance. The workflow's inputs (`*_verdict_*`, `*_answers`) are removed and old paused runs are not migrated; the help page states this. `/speckit-factory-graduate` gains the `revoke-consent` argument. |
| VIII. Simplicity and Maintainability | Pass. Replaces about 600 lines of gate-pool YAML with a 5-step workflow and one controller module. |
| Documentation currency gate | See the impact assessment below. |
| Development workflow | Pass. Validation happens in disposable consumer projects only. |

### Documentation impact assessment

| File | Affected | Update |
|---|---|---|
| `docs/commands/graduate.md` | Yes | New flow, consent rules, `revoke-consent`, redrawn flowcharts, migration note. |
| `docs/scenarios/ready-to-implement.md` | Yes | Consent once per clone; continuing after questions or failures. |
| `docs/install.md` | Yes | "Verify the result" lists `workflows/graduate.py` in Graduate's skill folder. |
| `CONTRIBUTING.md` | Yes | "Run the tests" describes the controller tests and the end-to-end harness. |
| `docs/README.md` | No | Command and scenario summaries stay accurate. |
| `src/factory/README.md`, `README.md`, `AGENTS.md` | No | They do not describe Graduate's flow or consent. |

## Project Structure

### Documentation (this feature)

```text
specs/014-graduate-flow-control/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── graduate-command.md
│   ├── controller-cli.md
│   ├── phase-exchange.md
│   └── consent-record.md
├── checklists/requirements.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/factory/
├── extension.yml               # graduate resources: graduate.yml, graduate.py, phase.py
├── commands/graduate.md        # rewritten command: consent, ask-and-run loop, revoke-consent
└── workflows/
    ├── graduate.yml            # rewritten: begin, do-while(decide, phase, record), end
    ├── graduate.py             # new: controller (consent, lease, state, transitions, prompts)
    └── phase.py                # reads the request file, writes the outcome file

tests/
├── test_graduate_controller.py # new: transitions, answers, consent, lease, state
├── test_graduate_workflow.py   # rewritten: shipped workflow end to end
├── test_graduate_phase.py      # extended: request and outcome files
├── graduate_harness.py         # rewritten for the new workflow
├── graduate_dispatch.py        # writes the outcome file as well as stdout
├── test_status_consumer.py     # installed launcher test uses the request file
└── test_extension.py           # manifest resources and command instructions

docs/commands/graduate.md, docs/scenarios/ready-to-implement.md, docs/install.md, CONTRIBUTING.md
```

**Structure Decision**: The existing extension layout. The controller lives next to the workflow in
`workflows/` because both are skill resources copied into the Graduate skill folder and located
through `SPECKIT_WORKFLOW_DIR`.

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
|---|---|---|
| Custom controller instead of workflow loops with gates (Principle III) | v1.4.8 gates cannot pause twice in one run, and loops end silently at `max_iterations` (research R1). | Gate pools cap the number of rounds, need about 600 lines of YAML and cannot be unit tested. |
| Consent stored in the git common directory (Principle V isolation) | All worktrees of a clone must share consent, and the record must never reach version control (FR-019, FR-020). | `.specify/factory/local/` is per worktree; a per-user folder is shared across all repositories. |
| `python3` in workflow shell steps (Principle V, carried over) | A shell step needs an interpreter name; the manifest declares `python3`. | Matches the existing Graduate and Prepare workflows; changing it is out of scope. |

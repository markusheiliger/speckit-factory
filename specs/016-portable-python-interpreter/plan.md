# Implementation Plan: Portable Python interpreter for Prepare and Graduate

**Branch**: `016-portable-python-interpreter` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/016-portable-python-interpreter/spec.md`

## Summary

Prepare and Graduate stop hard-coding `python3`. Their command preflight chooses the first working
Python 3 in Spec Kit's order, and the workflows run every helper step with that interpreter:

- **Order**: the `SPECKIT_PYTHON_EXECUTABLE` override (else its alias `SPECKIT_PYTHON`), the
  project `.venv`, `python3`, `python`, and `py -3` on Windows. A candidate counts only after
  running it with `--version`.
- **Workflows** (`prepare.yml`, `graduate.yml`): a new optional input `python` with a fixed
  `enum` and default `python3`. Every shell step's `run` starts with `{{ inputs.python }}`. The
  enum is the security boundary: only literal texts written by Factory can reach the shell. The
  override path reaches the shell only through its environment variable, inside fixed quotes.
- **Commands**: pass the choice as `--input python=<value>`. Graduate also runs its controller
  with the same interpreter. If nothing works, they stop and list every candidate tried and the
  remedies.
- **Manifest and docs**: `extension.yml` stops naming `python3`. The help gains one authoritative
  Python section, with troubleshooting for the Microsoft Store shortcut.

Research found one platform detail that shapes the command contract
([R4](research.md#r4-passing-the-override-through-specify-workflow-run-on-windows)). On Windows,
the CLI framework under Spec Kit expands `%VAR%` and `$VAR` in every argument before Spec Kit
sees it. The commands therefore pass the override reference with doubled percent signs
(`"%%SPECKIT_PYTHON_EXECUTABLE%%"`), which arrives as the allowed text. If this ever changes, the
value no longer matches the enum and the run is refused before it starts.

## Technical Context

**Language/Version**: Python 3 standard library (helpers, tests; helpers need 3.7+); Spec Kit
workflow YAML schema 1.0; Markdown commands and docs.

**Primary Dependencies**: Spec Kit CLI 1.4.8 or later (`specify workflow run`, `inputs` with
`enum`, shell steps). No new dependencies.

**Storage**: N/A. Nothing is persisted; selection happens on every command run.

**Testing**: `unittest`:
- `tests/test_extension.py`: workflow declarations, run lines, command texts, manifest, docs
  references.
- `tests/test_prepare.py` (`WorkflowRunTests`) and `tests/graduate_harness.py`: real Spec Kit
  runs.
- New test-only helper `tests/python_candidates.py`.

No Copilot.

**Target Platform**: Consumer projects on Windows (`cmd.exe` shell steps) and Linux (`/bin/sh`);
macOS best effort.

**Project Type**: Spec Kit extension (commands, bundled workflows, helper scripts).

**Performance Goals**: N/A. Preflight adds at most six `--version` calls.

**Constraints**:
- No arbitrary text in any shell step's command.
- Other inputs reach the helpers only through `env`.
- No automatic venv or Python installation.
- Direct workflow runs without the input behave as today.
- Timestamp and Status stay on Spec Kit's `{SCRIPT}`.

**Scale/Scope**:
- 2 workflows: 7 run lines and 2 inputs.
- 2 command files, plus a one-sentence change in `status.md`.
- 1 manifest entry, 4 docs pages and the tests.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Assessment |
|---|---|
| I. Spec-Driven Development | Pass. Spec 016 is clarified (2 questions). The plan adds no behavior beyond the spec. The `%%` escaping is how FR-004 and FR-007 are carried out on Windows, not new behavior. |
| II. Extension Over Modification | Pass. Uses documented workflow `inputs` with `enum`, shell steps and `env`; no Spec Kit file is touched. The override is Spec Kit's own convention (R3), honored, not redefined. |
| III. Reuse Before Reinvention | Pass with a recorded duplication. Spec Kit's `{SCRIPT}` resolver cannot serve workflow shell steps, and its script helper (`Get-Python3Command`) is not reachable from a command's preflight. So Factory restates that order in two command texts and one enum. Maintenance cost: if Spec Kit changes its order, Factory must follow; the version-pinned evidence in research R3 makes the comparison cheap. Timestamp and Status keep reusing `{SCRIPT}`. |
| IV. Deterministic and Recoverable Execution | Pass. Inputs, allowed values, failure outputs and stop conditions are defined in the [contracts](contracts/). Invalid values fail before any run exists. A missing interpreter stops before any state is created, with actionable remedies. Selection is made fresh on every command run and never stored. |
| V. Portability and Isolation | Pass, and this feature closes a gap in "MUST NOT assume a particular Python interpreter name". Platform-specific values (`py -3`, `.venv\Scripts\python.exe`, `%`-references) are isolated in the enum and documented. Behavior is verified on Windows and Linux (R6). |
| VI. Quality by Design | Pass. Tests cover the declaration, the run lines, the command texts, the absence of other `python3`, runs with selected values, the override, the shipped default (skipped with a reason where `python3` does not work) and a refused value. Consumer-project checks C1–C9 are recorded for both platforms in [quickstart.md](quickstart.md). |
| VII. Compatibility and Versioning | Pass. The new input is optional, and its default keeps today's behavior. Workflow versions: prepare 0.2.0 → 0.3.0, graduate 0.3.0 → 0.4.0. `requires.tools` stays accurate: it now states the real requirement instead of a command name (R7). No migration needed. |
| VIII. Simplicity and Maintainability | Pass. No new runtime module; one small test helper. The Python requirement gets a single authoritative description in `docs/README.md`, and the command pages link to it instead of restating it. |

**Documentation impact assessment** (Development Workflow and Quality Gates):

| File | Impact |
|---|---|
| `docs/README.md` | The Prerequisites bullet "Python 3 as `python3`" becomes a link to a new **Python** subsection. That subsection is the single authoritative text. It covers: the requirement (Python 3, 3.7 or later); the selection order including `SPECKIT_PYTHON_EXECUTABLE`; that Timestamp and Status get their interpreter from Spec Kit when Factory is installed or upgraded (`.venv`, `python3`, `python`, else Spec Kit's own Python; the override does not apply to them); and troubleshooting for the Microsoft Store shortcut with the remedies. |
| `docs/commands/prepare.md` | Prerequisites line links to the Python section; the flowchart's preflight node names the interpreter selection; the report mentions the interpreter line. |
| `docs/commands/graduate.md` | Prerequisites line links to the Python section; the "How the command runs" preflight node names the interpreter selection. |
| `docs/commands/timestamp.md` | Its interpreter sentence is replaced by a link to the Python section (single authoritative description). |
| `src/factory/commands/prepare.md`, `src/factory/commands/graduate.md`, `src/factory/commands/status.md` | Command texts (see contracts). |
| `src/factory/README.md`, `docs/install.md`, `docs/commands/status.md`, `docs/scenarios/*.md`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md` | No change. None states the consumer Python requirement. `CONTRIBUTING.md` uses `python3` only for this repository's own test commands, which is contributor guidance and out of scope. |

## Project Structure

### Documentation (this feature)

```text
specs/016-portable-python-interpreter/
├── plan.md              # This file
├── research.md          # Phase 0 decisions R1–R10
├── data-model.md        # Candidates, allowed values, version check, selection
├── quickstart.md        # Validation guide and recorded results
├── contracts/
│   ├── interpreter-preflight.md   # command preflight, launch, controller, reporting
│   └── workflow-python-input.md   # python input, run lines, versions, manifest entry
└── tasks.md             # Created by /speckit-tasks
```

### Source Code (repository root)

```text
src/factory/
├── extension.yml                # requires.tools: "Python 3" >=3.7 with comment
├── commands/
│   ├── prepare.md               # interpreter preflight, --input python, report line
│   ├── graduate.md              # interpreter preflight, --input python, controller interpreter
│   └── status.md                # check_prerequisites.py fallback uses the Run command's interpreter
└── workflows/
    ├── prepare.yml              # input python (enum), run lines, version 0.3.0
    └── graduate.yml             # input python (enum), run lines, version 0.4.0

tests/
├── python_candidates.py         # new: first working candidate and its --input text (test-only)
├── test_extension.py            # declarations, run lines, command texts, no other python3, manifest
├── test_prepare.py              # WorkflowRunTests: --input python, default run, override, refused value
└── graduate_harness.py          # only the phase step replaced; --input python; override and refusal tests

docs/
├── README.md
└── commands/
    ├── prepare.md
    ├── graduate.md
    └── timestamp.md
```

**Structure Decision**: Change the existing files in place. No new runtime files under
`src/factory/`, so the manifest's resource list is unchanged. The single new file is a test
helper.

## Complexity Tracking

| Deviation | Why needed | Simpler alternative rejected because |
|---|---|---|
| Interpreter order restated in Factory (Principle III) | Workflow shell steps get no interpreter from Spec Kit (R1). The command preflight cannot call Spec Kit's resolver. | Relying on `python3` fails on Windows (the reported defect). Launcher scripts per platform duplicate more and still need a selection. |
| `%%` escaping on Windows in the command contract | Spec Kit's CLI expands variables in arguments on Windows (R4), which would turn the override reference into an arbitrary path that the enum rejects. | Passing the path breaks FR-004's no-arbitrary-text rule. Dropping the override on Windows contradicts the clarified convention. |

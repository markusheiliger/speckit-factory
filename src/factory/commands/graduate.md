---
description: "Drive the selected feature specification to ready-to-implement through Clarify, Plan, Tasks and Analyze."
---

# Graduate

Graduate the currently selected feature. Two files bundled with this skill do the work:

- `workflows/graduate.py`, the controller, decides every step from the graduation state it keeps
  for the feature: Clarify repeats until it has no questions, then Plan → Tasks → Analyze run, and
  CRITICAL or HIGH findings restart the flow at the earliest affected artifact. Each Clarify loop
  allows 5 answered rounds and the graduation allows 5 remediation rounds.
- `workflows/graduate.yml`, the Spec Kit workflow, runs the phases the controller asks for. It never
  pauses: a run ends when the controller stops, and you start a new run to continue.

You check consent, start runs, ask the user the questions a phase raised, record their exact
answers, and report the outcome. Never perform a phase yourself, never answer, reword, translate or
default a question for the user, and never create a feature, implement code, commit, push or
release.

## User Input

```text
$ARGUMENTS
```

The input is optional context, the user's answers to pending questions, or `revoke-consent`.

## 1. Preflight

Stop before running anything if any check fails. Report what is missing or unsupported and how to fix
it. Never fall back to another workflow location.

1. **Integration**: read `.specify/integration.json`. Require `integration` to be `copilot` and
   `integration_settings.copilot.parsed_options.skills` to be `true`. Copilot merely being installed is
   not enough. Otherwise report that Graduate supports only the Copilot integration installed with
   skills (`specify integration install copilot --integration-options="--skills"`).
2. **Skill resources**: the workflow is the file `workflows/graduate.yml` inside this skill's own
   folder, next to this `SKILL.md`. In a standard project that is
   `.github/skills/speckit-factory-graduate/workflows/graduate.yml`. Resolve its absolute
   path from this skill's location, not from the current working directory. Never use a copy under
   `.specify/`. Its siblings `workflows/graduate.py` and `workflows/phase.py` must also exist. If a
   file is missing, report that the extension must be reinstalled or the skill regenerated using the
   documented Factory install checks.
3. **CLIs**: require `specify` on PATH and Copilot CLI (`copilot --version`), because phases run
   through it.
4. **Python 3**: select the interpreter for the bundled controller and the workflow steps as
   described below.
5. **Feature**: run `.specify/scripts/powershell/check-prerequisites.ps1 -Json -PathsOnly` (or
   `.specify/scripts/bash/check-prerequisites.sh --json --paths-only`) from the repository root. Use
   its `FEATURE_DIR`, made relative to the repository root, and require `FEATURE_DIR/spec.md` to
   exist. If no feature is selected, ask the user to select one with Spec Kit's normal mechanism.

### Python 3 interpreter

From the repository root, try these candidates in order and use the first that works:

1. Override: `SPECKIT_PYTHON_EXECUTABLE` when it is set and not empty, otherwise `SPECKIT_PYTHON`
   when it is set and not empty. Only one of the two is tried; check the path it names, quoted for
   your shell (in PowerShell, call it with `&`).
2. Project virtual environment: `.venv\Scripts\python.exe` on Windows, `.venv/bin/python` elsewhere.
3. `python3`.
4. `python`.
5. `py -3`, on Windows only.

A candidate works only when `<candidate> --version` exits 0 and its output starts with `Python 3.`
(on stdout or stderr). Being on `PATH` is not enough: on Windows, `python3` is often the Microsoft
Store shortcut, which fails this check. An override that is set but does not work is reported as
`failed` and the next candidate is tried.

The selected candidate determines the `python` value and its source:

| Candidate | `python` value | Source |
|---|---|---|
| `SPECKIT_PYTHON_EXECUTABLE` | Windows: `"%SPECKIT_PYTHON_EXECUTABLE%"`; elsewhere: `"$SPECKIT_PYTHON_EXECUTABLE"` | `override (SPECKIT_PYTHON_EXECUTABLE)` |
| `SPECKIT_PYTHON` | Windows: `"%SPECKIT_PYTHON%"`; elsewhere: `"$SPECKIT_PYTHON"` | `override (SPECKIT_PYTHON)` |
| Project virtual environment | the path as listed above | `project .venv` |
| `python3`, `python`, `py -3` | the name as listed above | `PATH` |

The workflow input `<python argument>` is `python=<python value>`. Pass it as one argument in single
quotes so your shell does not expand it. On Windows, double every `%` in it, for example
`python="%%SPECKIT_PYTHON_EXECUTABLE%%"`: Spec Kit's command line expands `%VAR%` in arguments on
Windows and passes the workflow the single-`%` value. The workflow refuses any other value before a
run starts.

Never create a virtual environment or install Python.

If no candidate works, stop before running anything or changing any file. List every candidate
tried with its outcome: `not set` (override variable unset or empty), `not found`, `failed`
(non-zero exit, for example the Microsoft Store shortcut) or `not Python 3`. Then name the remedies,
and tell the user to run Graduate again afterwards:

- set `SPECKIT_PYTHON_EXECUTABLE` to the path of a working Python 3;
- on Windows, turn off the `python3.exe` and `python.exe` App execution aliases (Settings > Apps >
  Advanced app settings > App execution aliases);
- install Python, for example with `uv python install`;
- create a project virtual environment with `uv venv .venv` or `<python> -m venv .venv`.

Link to the Factory help:
https://github.com/markusheiliger/speckit-factory/blob/main/docs/README.md#python

### Controller

In the steps below, `<controller>` means the selected interpreter's command (for an override, the
path the variable names, quoted for your shell) followed by
`"<absolute path of workflows/graduate.py>"`, run from the repository root. It is the same
interpreter the workflow steps use. Every controller call prints one JSON object; on exit code 1 it
is `{"error": "...", "kind": "..."}`. Read results only from that JSON, never from prose.

**Revoke consent**: if the input is `revoke-consent`, complete only checks 1, 2 and 4, run
`<controller> consent revoke`, and report whether a record was removed (`removed`). Run no phase
and stop.

## 2. Consent

Run `<controller> consent status`.

- `valid`: continue without asking.
- `missing` or `stale`: Show the consent `text` unchanged and ask the user whether they consent.
  For `stale`, say first that what Graduate asks consent for has changed. Ask once. If the user
  consents, run `<controller> consent grant` and continue. If the user declines, record nothing and
  run nothing; stop.

Consent is recorded for this OS user in this clone and shared by all of its worktrees; it is never
committed. `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` turns off automatic tool approval in the phases but
does not remove the need for consent.

## 3. Graduation state and confirmations

Run `<controller> status --feature <feature dir>` and read `state`:

- `new` or `done` (a new graduation starts): if `artifacts.plan` or `artifacts.tasks` is true,
  ask the user to confirm that Graduate may regenerate them. Remediation rounds may regenerate them
  again; this one confirmation covers the whole graduation. If the user declines, stop without
  changes. If they confirm, pass `--input regenerate=confirmed` to the next run.
- `waiting`: questions are pending; go to step 5.
- `running`: another run holds this feature's lease; report as described under `lease_held` in
  step 7 and stop.
- `ready_to_run`, `failed` or `interrupted`: continue with step 4; the graduation continues where
  it stopped.

## 4. Run the workflow once

Create a new random holder token (for example 32 hexadecimal characters) for this run. From the
repository root, run with empty, non-interactive standard input:

```text
specify workflow run "<absolute workflow path>" --input '<python argument>' --input feature=<feature dir> --input holder=<token> --json
```

Add `--input regenerate=confirmed` when step 3 required it. Each argument value is passed as one
argument, quoted for the shell you use, never interpolated into shell code. Pass the same
`<python argument>` on every run.

If the run's `status` is not `completed`, run `<controller> end --feature <feature dir> --holder <token>`
to release the lease (it is harmless when the run already released it). Then, in every case, run
`<controller> status --feature <feature dir>` and continue by its `state`:

- `waiting`: step 5.
- `done`: step 6.
- `failed` or `interrupted`: step 7.
- `ready_to_run`: run the workflow again (step 4).
- `new` or `running`: the run did not start; step 7.

## 5. Ask the pending questions

`pending` is `{"phase", "round", "questions"}`. Tell the user which phase asks and whether it is a
remediation round (`round` > 0). Show every question's `prompt` and `choices` unchanged. Collect
exactly one answer per question `id`: the exact selected choice when choices exist, otherwise the
user's text exactly as given. Do not trim, rephrase, translate or default any answer. An explicit
"no" or negative answer is a valid answer. Answers are kept in local graduation state, so remind the
user not to include secrets.

Record the answers only when every question has a valid answer:

```text
<controller> answer --feature <feature dir> --payload <payload>
```

`<payload>` is `{"answers":{"<question id>":"<answer>"}}` serialized as JSON and passed as one
argument value. If the controller rejects it (`invalid_answers`), show its error and ask again.

If the user cancels, declines to answer or leaves a question unanswered, record nothing. The same
questions stay pending; tell the user to invoke Graduate again with their answers to continue.

After recording valid answers, run the workflow again (step 4).

## 6. Report readiness

With every result you report (here and in step 7), state the interpreter as
`Python: <python value> (<source>)`.

`result` is the readiness:

- `ready` → **ready**: the final Analyze has no CRITICAL or HIGH findings.
- `not_ready_clarification` → **not ready (clarification)**: Clarify still had questions after 5
  answered rounds in the current loop. List the remaining questions from `pending`.
- `not_ready_findings` → **not ready (findings)**: blocking findings remain after 5 remediation
  rounds. List every finding in `analyze.findings`.

Also report the `analyze.medium` and `analyze.low` counts as non-blocking, the feature artifacts
produced (`spec.md`, `plan.md`, `tasks.md`), and the Analyze `report`.

Then invoke `/speckit-factory-status` with the following explicit context, using the resolved
feature directory from preflight:

```text
Invocation mode: graduate-finalization
Command outcome: completed
Resolved feature directory: "<absolute path>"
```

Keep the readiness report separate from the Status evaluation, and report the final status result
with the Graduate outcome. Do not invoke finalization when the graduation failed or has not
finished. Run finalization outside all captured native command outputs: each captured phase
response must remain exactly one valid JSON object; do not append hook prose to or otherwise alter
those responses.

## 7. Report a failure

Readiness is **unknown**, never ready. Report the phase, the round and the failure kind from
`failure` (or from the controller error), the artifacts already completed, and the corrective
action:

- `invalid_output`: a phase returned missing, malformed, truncated, prose-only or wrongly tagged
  output, or asked again after its answers were applied.
- `inconsistent_analyze`: Analyze returned counts, a route or findings that do not agree.
- `phase_error`: the phase reported an error or Copilot CLI failed. The state `interrupted` is
  reported the same way: the phase did not finish because the run stopped.
- `budget_exhausted`: the run reached its iteration budget; no fix is needed.
- `consent_missing` or `consent_stale`: run Graduate again to give consent (step 2).
- `regenerate_unconfirmed`: run Graduate again and confirm regeneration (step 3).
- `lease_held`: another Graduate run for this feature is in progress. Report when its lease
  expires (`lease.expires_at`), and tell the user to wait for it or stop it; an abandoned lease
  expires on its own.
- `state_invalid`: the graduation state cannot be read; the error names the file to delete to start
  over.

After the cause is fixed, running Graduate again continues without repeating completed phases.
Never infer a question from prose output, assume there were no questions, or continue
automatically without the user's answers.

# Contract: `python` input of the Prepare and Graduate workflows

Applies to `src/factory/workflows/prepare.yml` and `src/factory/workflows/graduate.yml`.

## Input

```yaml
inputs:
  python:
    type: string
    enum: ['python3', 'python', 'py -3', '.venv\Scripts\python.exe', '.venv/bin/python',
           '"%SPECKIT_PYTHON_EXECUTABLE%"', '"%SPECKIT_PYTHON%"',
           '"$SPECKIT_PYTHON_EXECUTABLE"', '"$SPECKIT_PYTHON"']
    default: python3
    description: Python 3 interpreter for the helper steps, chosen by the command's preflight.
```

The values and their order are exactly those of [data-model.md](../data-model.md#interpreter-value-workflow-input-python).
All other inputs (`force`; `feature`, `regenerate`, `holder`) are unchanged.

## Shell steps

- Every shell step's `run` starts with `{{ inputs.python }} ` and then continues exactly as before,
  for example
  `{{ inputs.python }} -c "import os,runpy,sys; sys.argv=['prepare.py','apply']; runpy.run_path(...)"`.
- `{{ inputs.python }}` is the only `{{ … }}` placeholder in any `run`. All other data still
  reaches the helpers only through `env`.
- `strict` is not set (it forbids placeholders in `run`; see
  [research R1](../research.md#r1-how-a-shell-step-runs-its-command)).

## Versions

`prepare.yml` `0.3.0`, `graduate.yml` `0.4.0`.

## Behavior

| Invocation | Result |
|---|---|
| no `python` input | runs every step with `python3`, as before (FR-010) |
| allowed value | runs every step with that interpreter |
| any other value (for example `cmd /c echo`) | `specify` exits 1 with "not in allowed values"; no run directory is created and no step runs (FR-006) |
| override value while the variable is empty or unset | the step's shell runs an empty or unexpanded name and fails; the commands never pass this, because preflight checked the variable |

## Extension manifest

`src/factory/extension.yml` `requires.tools`: the `python3` entry becomes `name: "Python 3"` and
`version: ">=3.7"`, with `required: true` and a comment that any working Python 3 interpreter is
accepted, as described in the help ([research R7](../research.md#r7-requirestools-for-extensions)).

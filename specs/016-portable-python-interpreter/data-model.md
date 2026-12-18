# Data model: Portable Python interpreter

No files or persisted state change. The entities below are the values that the command preflight,
the command line, and the workflows exchange.

## Interpreter candidate

One entry of the fixed selection order (FR-001). Tried top to bottom; the first one that works is
selected.

| # | Candidate | Tried when | Command used for the version check | python input value | Text passed after --input |
|---|---|---|---|---|---|
| 1 | Override `SPECKIT_PYTHON_EXECUTABLE` | the variable is non-empty | the variable's path | Windows: `"%SPECKIT_PYTHON_EXECUTABLE%"`; POSIX: `"$SPECKIT_PYTHON_EXECUTABLE"` | Windows: `python="%%SPECKIT_PYTHON_EXECUTABLE%%"`; POSIX: `python="$SPECKIT_PYTHON_EXECUTABLE"` |
| 1′ | Override alias `SPECKIT_PYTHON` | `SPECKIT_PYTHON_EXECUTABLE` is empty or unset and this one is non-empty | the variable's path | Windows: `"%SPECKIT_PYTHON%"`; POSIX: `"$SPECKIT_PYTHON"` | Windows: `python="%%SPECKIT_PYTHON%%"`; POSIX: `python="$SPECKIT_PYTHON"` |
| 2 | Project venv | always | Windows: `.venv\Scripts\python.exe`; POSIX: `.venv/bin/python` | same as the command | `python=<value>` |
| 3 | `python3` | always | `python3` | `python3` | `python=python3` |
| 4 | `python` | always | `python` | `python` | `python=python` |
| 5 | `py -3` | Windows only | `py -3` | `py -3` | `python=py -3` |

Rules:

- Only one override variable is tried: `SPECKIT_PYTHON_EXECUTABLE` when non-empty, otherwise
  `SPECKIT_PYTHON` (Spec Kit's rule). If it is set but does not work, it is reported as failed and
  the next candidate is tried.
- The text after `--input` is always passed as one argument, quoted so that the caller's shell
  does not expand it. That means single quotes in PowerShell and POSIX shells.
- The doubled `%%` exists only because Spec Kit's CLI framework expands environment variables in
  arguments on Windows ([research R4](research.md#r4-passing-the-override-through-specify-workflow-run-on-windows)).
  Spec Kit receives the single-`%` allowed text.
- Windows means the platform the shell steps run on (`cmd.exe`); POSIX means `/bin/sh`.

## Interpreter value (workflow input `python`)

Declared identically in `prepare.yml` and `graduate.yml`:

| Field | Value |
|---|---|
| `type` | `string` |
| `default` | `python3` |
| `enum` (exact order) | `python3`, `python`, `py -3`, `.venv\Scripts\python.exe`, `.venv/bin/python`, `"%SPECKIT_PYTHON_EXECUTABLE%"`, `"%SPECKIT_PYTHON%"`, `"$SPECKIT_PYTHON_EXECUTABLE"`, `"$SPECKIT_PYTHON"` |

Validation: Spec Kit refuses any other value before a run exists (FR-006). The enum is the whole
security boundary: every allowed text is a literal from Factory's file, and the override path only
ever reaches the shell through its environment variable, inside fixed double quotes.

## Version check result

| Field | Meaning |
|---|---|
| `candidate` | the candidate row (#, label) |
| `outcome` | `works`, or one failure reason: `not set` (override only), `not found`, `failed` (non-zero exit, for example the Store shortcut), `not Python 3` |
| `version` | the reported version text, for `works` and `not Python 3` |

A candidate `works` when `<command> --version` exits 0 and its stdout or stderr starts with
`Python 3.` ([research R9](research.md#r9-minimum-version-and-the-version-check)).

## Selection

| Field | Meaning |
|---|---|
| `interpreter` | the `python` input value of the selected candidate |
| `source` | `override (SPECKIT_PYTHON_EXECUTABLE)`, `override (SPECKIT_PYTHON)`, `project .venv`, or `PATH` |
| `controller command` (Graduate) | how the agent itself runs `graduate.py`: the selected candidate's version-check command (for an override, the variable's path), quoted for the agent's shell |
| `attempts` | every version check result, in order; shown only when nothing works |

State transitions: none. Selection is made fresh on every command run and never stored.

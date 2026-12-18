# Contract: Interpreter preflight and launch (Prepare and Graduate commands)

Applies to `src/factory/commands/prepare.md` and `src/factory/commands/graduate.md`. The
candidates, values and results are defined in [data-model.md](../data-model.md).

## Preflight

The interpreter check replaces the current `python3 --version` check, in the same preflight
position (after the skill-resource check, before anything runs).

1. Try the candidates in the data-model order and stop at the first that works.
   - For each candidate, run its version-check command from the repository root.
   - A candidate works only when the command exits 0 and its output starts with `Python 3.`.
   - Existing on `PATH` is not enough.
2. Use the override only when `SPECKIT_PYTHON_EXECUTABLE`, or else `SPECKIT_PYTHON`, is
   non-empty. Run the path it names, quoted for the shell.
3. If none works, stop before starting a workflow, running the controller or changing any file.
   The stop message contains:
   - each candidate tried, with its outcome (`not set`, `not found`, `failed`, `not Python 3`);
   - the remedies:
     - set `SPECKIT_PYTHON_EXECUTABLE` to a working Python 3;
     - on Windows, turn off the `python3.exe` and `python.exe` App execution aliases
       (Settings > Apps > Advanced app settings > App execution aliases);
     - install a real Python, for example `uv python install`;
     - create a project `.venv` (`uv venv .venv` or `<python> -m venv .venv`);
   - a link to the Python section of the Factory help.

   Never create a virtual environment or install Python.

## Launch

- **Prepare**, no force:
  `specify workflow run "<workflow>" --input <python argument> --json`
- **Prepare**, force mode:
  `specify workflow run "<workflow>" --input <python argument> --input force=true --json`
- **Graduate**:
  `specify workflow run "<workflow>" --input <python argument> --input feature=<dir> --input holder=<token> [--input regenerate=confirmed] --json`

`<python argument>` is the selected candidate's data-model.md `Interpreter candidate.Text passed after --input`. It is
passed as one argument and quoted so that the agent's shell does not expand it (single quotes in
PowerShell and POSIX shells). Prepare may pass only `python` and `force=true`. Graduate's existing
inputs are unchanged.

## Graduate controller

`<controller>` means the selected candidate's version-check command (the override's path, quoted,
for an override) followed by `"<absolute path of workflows/graduate.py>"`, run from the repository
root. This is the same interpreter that the workflow steps run.

## Reporting

On success, both commands state the interpreter used and its source as
`Python: <Selection.interpreter> (<Selection.source>)`, with the source worded exactly as in
data-model.md `Selection.source`. Examples: `Python: py -3 (PATH)`,
`Python: .venv\Scripts\python.exe (project .venv)`, and
`Python: "%SPECKIT_PYTHON_EXECUTABLE%" (override (SPECKIT_PYTHON_EXECUTABLE))`. Prepare states this
before the force-mode line. Graduate states it with its run result.

## Unchanged

- Timestamp and Status keep `scripts: py:` with `{SCRIPT}`.
- When Status itself runs `.specify/scripts/python/check_prerequisites.py`, it starts it with the
  interpreter at the start of its rendered `Run` command (the part before the Factory helper path).

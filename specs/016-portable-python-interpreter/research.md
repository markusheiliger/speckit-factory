# Research: Portable Python interpreter for Prepare and Graduate

All upstream evidence was checked at the Spec Kit `v1.4.8` tag
(`raw.githubusercontent.com/github/spec-kit/v1.4.8/...`). The tagged files named below are
byte-identical to the installed Spec Kit 1.4.8 (`specify-cli` uv tool), which was used for the
runtime probes. Probes ran on Windows 11 (PowerShell 7.7.1, `python3` is the Microsoft Store
shortcut, Python 3.13 as `python` and `py -3`) and on WSL Ubuntu (Python 3.14, Spec Kit 1.4.8).

## R1. How a shell step runs its command

**Decision**: The interpreter must be part of the step's command text. Each shell step's `run`
starts with `{{ inputs.python }}`; nothing else in `run` is a placeholder.

**Evidence** (documented behavior plus implementation, `src/specify_cli/workflows/step/shell/__init__.py`
at `v1.4.8`): the step renders `run` with `evaluate_expression` and executes it with
`subprocess.run(run_cmd, shell=True, cwd=project_root, env={**os.environ, <step env>,
SPECKIT_WORKFLOW_DIR})`. So the text is run by `cmd.exe` on Windows and `/bin/sh` elsewhere, in the
project root, with the caller's environment inherited. No interpreter is chosen. The optional
`strict: true` mode forbids any `{{` in `run` and recommends binding data through `env`. Factory's
steps do not use `strict`, and binding the interpreter through `env` is not possible: something
must start Python, and `cmd` and `sh` expand variables differently, so a single static `run` text
cannot do it.

**Alternatives considered**:
- Static `run` reading an env variable (`%PY%` vs `$PY`): not portable across `cmd` and `sh`.
- Shipping launcher scripts (`.cmd` plus `.sh`): two platform copies of one behavior; the shell
  step would still need to know which to call.
- `strict: true`: rejects the placeholder; not usable.

## R2. Safety of an interpreter placeholder in `run`

**Decision**: Restrict the `python` input with `enum` to fixed texts (data-model "Interpreter
value"). Every value is a literal written in Factory's own workflow file. Any other value is
refused before a run exists.

**Evidence**: `WorkflowEngine` at `v1.4.8` (`workflows/engine.py`, `_coerce_input`) checks
`value not in enum_values` exactly and fails before a run directory is created. Probes:
`--input "python=cmd /c echo"` exits with `Input 'python' value 'cmd /c echo' not in allowed
values` on both platforms, and the run count is unchanged. Whitespace around a value is stripped
first (`_commands.py` `_parse_input_values`), so a padded value maps to the same allowed text.

## R3. Spec Kit's interpreter conventions

**Decision**: Follow Spec Kit's script convention, as clarified: the override
(`SPECKIT_PYTHON_EXECUTABLE`, else the deprecated alias `SPECKIT_PYTHON`, when non-empty) is
tried first. Then come the project `.venv`, `python3`, `python`, and `py -3` on Windows. Every
candidate is verified by running a version check that reports Python 3.

**Evidence**:
- `scripts/powershell/common.ps1` `Get-Python3Command` and `scripts/bash/common.sh` at `v1.4.8`:
  the override, then `python3`, `python`, `py -3`. The override counts only when non-empty
  (`${SPECKIT_PYTHON_EXECUTABLE:-${SPECKIT_PYTHON:-}}`) and when `--version` matches `Python 3`.
  Introduced by github/spec-kit#4445 (CHANGELOG at `v1.4.8`: "honor SPECKIT_PYTHON override").
  Differences from Factory's rule: the PowerShell helper accepts `python3` once it exists on PATH,
  without running it, and it also requires `import yaml` from the override, because it uses the
  override to parse YAML. Factory runs every candidate (FR-002) and needs no third-party module.
- `IntegrationBase.resolve_python_interpreter` (`integrations/base.py` at `v1.4.8`) is used for
  `{SCRIPT}` (Timestamp, Status). Its order is the project `.venv` (`.venv/bin/python`, then
  `.venv/Scripts/python.exe`), `python3`, `python`, and on Windows it skips the Store shortcut by
  running each candidate. Its fallback is the interpreter running Spec Kit. It does **not** read
  the override. Factory keeps this unchanged (FR-012) and documents the difference.
- Documentation: Spec Kit's `v1.4.8` `README.md`, `docs/installation.md`, `docs/upgrade.md` and
  `docs/quickstart.md` do not mention the override. It is an observed implementation convention
  backed by the CHANGELOG, not a documented extension contract. Factory documents it in its own
  help.
- Neither Spec Kit nor Factory creates a virtual environment. An automatic `uv` fallback is only
  proposed, in github/spec-kit#4674, which is unmerged and not part of `v1.4.8`.

## R4. Passing the override through `specify workflow run` on Windows

**Decision**: On Windows the command passes the override value with doubled percent signs:
`--input 'python="%%SPECKIT_PYTHON_EXECUTABLE%%"'`, or the same with `SPECKIT_PYTHON` for the
alias. Spec Kit then receives exactly the allowed text `"%SPECKIT_PYTHON_EXECUTABLE%"`. On POSIX
the value is passed unchanged (`'python="$SPECKIT_PYTHON_EXECUTABLE"'`, single-quoted so the
caller's shell does not expand it).

**Evidence**:
- Spec Kit's CLI runs on Typer 0.29.3 and Click 8.5.1. On Windows, Click's `main` calls
  `_expand_args` (`click/core.py`, `windows_expand_args=True` by default). That applies
  `os.path.expanduser`, `os.path.expandvars` and `glob` to every command-line argument. Spec Kit
  1.4.8 never sets `windows_expand_args=False`.
- `ntpath.expandvars` expands `%VAR%`, `$VAR` and `${VAR}`, and turns `%%` into `%`.
- Probe: PowerShell 7 delivered `python="%SPECKIT_PYTHON_EXECUTABLE%"` unchanged to a plain
  Python process. `specify` instead reported the value as the expanded path and refused it as not
  allowed. With `%%…%%`, the run completed and printed the override interpreter, which was placed
  under a directory containing a space.
- The other allowed values contain no `%`, `$`, `~` or glob characters, so expansion leaves them
  unchanged. `.venv\Scripts\python.exe` also survives `glob` (an existing path matches itself).

**Fail-safe**: if the escaping ever stops matching Click's behavior, the value Spec Kit receives
is not an allowed text, so the run is refused before it starts; it cannot run anything else. The
override workflow-run tests (R8) detect such a change.

**Alternatives considered**:
- Passing the override path itself: forbidden by FR-004, because it would put arbitrary text into
  the command.
- Leaving the override out on Windows: contradicts the clarified convention and leaves the most
  affected platform without it.
- Unquoted references: break for paths with spaces (common under `Program Files`).

## R5. The `.venv` values per shell

**Decision**: Allowed values are `.venv\Scripts\python.exe` (Windows) and `.venv/bin/python`
(POSIX), relative to the project root (the step's working directory).

**Evidence**: Probes: `cmd /c ".venv/Scripts/python.exe …"` fails (`'.venv' is not recognized`):
`cmd` reads `/` as an option marker. The backslash form runs the venv interpreter through a
workflow run. `.venv/bin/python` runs on WSL. Spec Kit's `{SCRIPT}` uses `.venv/Scripts/python.exe`
because agents run it in their own shell, not in `cmd`.

## R6. Verified behavior of each candidate in a real workflow run

Probe workflow with the planned `enum` and `run: '{{ inputs.python }} -c "import sys; print(sys.executable)"'`:

| Value | Windows (`cmd`) | Linux (`sh`) |
|---|---|---|
| `python` | runs Python 3.13 | not tried |
| `py -3` | runs Python 3.13 | n/a |
| `python3` | Store shortcut (not selected) | runs `/usr/bin/python3` |
| `.venv\Scripts\python.exe` | runs the venv | n/a |
| `.venv/bin/python` | n/a | runs the venv |
| `"%SPECKIT_PYTHON_EXECUTABLE%"` (passed as `%%…%%`) | runs the override, path with spaces | n/a |
| `"$SPECKIT_PYTHON_EXECUTABLE"` | n/a | runs the override, path with spaces |
| `cmd /c echo` | refused, no run | refused, no run |

## R7. `requires.tools` for extensions

**Decision**: Replace the `python3` entry with `name: "Python 3"` and `version: ">=3.7"`, and add a
comment: a working Python 3 is required, found as described in the Factory help (the override,
`.venv`, `python3`, `python`, `py -3`).

**Evidence** at `v1.4.8`: the extension manifest validator (`extensions/__init__.py`) checks only
`requires.speckit_version`; `tools` is not validated. `specify extension info`
(`extensions/command_info.py`) only displays each entry as `name: version (required|optional)`.
`shutil.which` checks of `requires.tools` exist only for integrations (`command_check.py`
`_check_external_tools`, `integrations/__init__.py` descriptor validation), not for extensions.
The new entry therefore displays as `Python 3: >=3.7 (required)` and names no command.

**Observed during implementation** (installed 1.4.8, Windows): `_print_extension_info` in
`extensions/command_info.py` prints requirements from catalog data only. For a local or `--dev`
install, `specify extension info factory` shows no requirements at all; the line above appears
only once a catalog entry carries the same `requires.tools`.

**Alternatives considered**: `name: "python"` still implies a command name; removing the entry
hides a real requirement from `specify extension info`. If a future Spec Kit version starts
checking extension tools with `which`, the entry will need revisiting; that is recorded here and
outside `v1.4.8`.

## R8. Tests without rewriting the shipped command text

**Decision**:
- Add `tests/python_candidates.py` (test-only): it picks the first working candidate in the FR-001
  order on the test machine and returns the matching `python` input value. It also returns the
  value to pass on the command line, doubled on Windows for the override (R4).
- `tests/test_prepare.py` `WorkflowRunTests` runs the shipped `prepare.yml` unchanged with
  `--input python=<value>`.
- `tests/graduate_harness.py` keeps replacing only the `phase` step, which is the Copilot test
  double, and that step also starts with `{{ inputs.python }}`. All other steps stay as shipped,
  and the harness passes `--input python=<value>`.
- Additional tests:
  - one run of each shipped workflow without the input, skipped when `python3` does not run
    Python 3;
  - one override run per workflow (`SPECKIT_PYTHON_EXECUTABLE=sys.executable` and the reference
    value);
  - one refused value (`cmd /c echo`) with no run directory created.

**Rationale**: the helpers and `graduate_dispatch.py` use only the standard library (checked with
vermin for the helpers: minimum 3.7), so any working Python 3 can run them.

## R9. Minimum version and the version check

**Decision**: A candidate works when `<candidate> --version` exits 0 and its output (stdout or
stderr) starts with `Python 3.`. Factory enforces no stricter minimum (clarified). The docs state
3.7, the oldest version the helpers support (vermin).

**Rationale**: Python 3.4+ prints the version on stdout; Python 2 prints it on stderr, so both
streams are read and Python 2 is excluded. The Store shortcut exits non-zero, or prints no
`Python 3.` line, so it is rejected.

## R10. Workflow versions

**Decision**: `prepare.yml` 0.2.0 → 0.3.0 and `graduate.yml` 0.3.0 → 0.4.0. Each adds an optional
input with a default, which is backward compatible (Principle VII).

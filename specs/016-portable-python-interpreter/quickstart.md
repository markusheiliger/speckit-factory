# Quickstart: validate the portable Python interpreter

Validation guide for spec 016. Behavior details are in the
[contracts](contracts/) and the [data model](data-model.md).

## Prerequisites

- Spec Kit 1.4.8 or later (`specify version`), Git.
- Windows: a machine where `python3` is the Microsoft Store shortcut and Python 3 works as `python`
  or `py -3`.
- Linux: WSL2 Ubuntu with Python 3, PyYAML and Spec Kit (`~/.local/bin` on `PATH`).
- Repository dev dependencies: `python -m pip install -r requirements-dev.txt`.

## 1. Automated tests (no Copilot)

```powershell
python -m unittest discover -s tests
```

On WSL, copy the repository to `/tmp` (tar without `.git`), then:

```bash
python3 -m unittest discover -s tests
```

Expected:

- all tests pass;
- skips only with a stated reason, for example the shipped-default run on Windows where `python3`
  is the Store shortcut;
- `tests/test_extension.py` covers the declared input, run lines, command texts, no other
  `python3`, and Timestamp and Status unchanged;
- `tests/test_prepare.py` and the Graduate harness cover runs with `--input python=…`, the override
  run, and the refused value.

## 2. Static checks

- `git grep -n "python3" -- src/factory` lists only the enum value and default in both workflows,
  the `#!/usr/bin/env python3` shebang lines, and the `extension.yml` comment.
- The Mermaid flowcharts in `docs/commands/prepare.md` and `docs/commands/graduate.md` render:
  `npx -y @mermaid-js/mermaid-cli -i <extracted .mmd> -o out.svg`.

## 3. Consumer project checks (Windows and Linux)

In a disposable Spec Kit project with the Copilot integration installed with skills, install the
extension from source (`specify extension add --dev <repo>/src/factory`), then:

| # | Setup | Action | Expected |
|---|---|---|---|
| C1 | Windows, `python3` = Store shortcut, `python` works | `/speckit-factory-prepare` | completes; report says `Python: python (PATH)`; workflows installed |
| C2 | as C1, plus `uv venv .venv` | `/speckit-factory-prepare` | completes with `Python: .venv\Scripts\python.exe (project .venv)` |
| C3 | `SPECKIT_PYTHON_EXECUTABLE` = a Python 3 under a path with a space | `/speckit-factory-prepare` | completes with `Python: "%SPECKIT_PYTHON_EXECUTABLE%" (override (SPECKIT_PYTHON_EXECUTABLE))` on Windows, or `Python: "$SPECKIT_PYTHON_EXECUTABLE" (override (SPECKIT_PYTHON_EXECUTABLE))` on Linux |
| C4 | `SPECKIT_PYTHON_EXECUTABLE` = a missing file, no other change | `/speckit-factory-prepare` | the override is skipped; completes with the next working candidate (`Python: python (PATH)`) |
| C5 | `PATH` without any Python, no `.venv`, no override | `/speckit-factory-prepare` | stops before any run; lists all candidates and the remedies; no `.specify/workflows/runs` entry and no file changed |
| C6 | as C1 | `/speckit-factory-graduate` on a selected feature | preflight passes; the controller and the workflow use the same interpreter |
| C7 | Linux, `python3` works | `/speckit-factory-prepare` | completes with `Python: python3 (PATH)`; same outcomes as before |
| C8 | both | `specify workflow run <skill>/workflows/prepare.yml --input "python=cmd /c echo" --json` | refused, no run created |
| C9 | both | `specify extension info factory` | lists `Python 3: >=3.7 (required)` for a catalog install; a local or `--dev` install shows no requirements ([research R7](research.md#r7-requirestools-for-extensions)) |

## Recorded results

| Check | Windows | Linux (WSL) |
|---|---|---|
| Automated tests | 318 tests OK, 15 skipped (Python 3.13 as `python`, `python3` = Store shortcut, so the shipped-default runs skip; Spec Kit 1.4.8) | 314 tests OK, 10 skipped (Python 3.14 as `python3`, Spec Kit 1.4.8; shipped-default runs pass) |
| C1–C7 | open: need an agent running the commands in a consumer project | open |
| C8 | pass: `--dev` install, `python=cmd /c echo` refused with exit 1, no run directory; `python=python` run completed | covered by the automated refused-value tests |
| C9 | `--dev` install shows no requirements (catalog-only display, see research R7) | not run |

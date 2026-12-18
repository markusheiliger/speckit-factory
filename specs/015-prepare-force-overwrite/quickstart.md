# Quickstart: validate Prepare force overwrite

## Prerequisites

- Python 3, PyYAML, and Spec Kit CLI 1.4.8 or later on `PATH`.
- Git, for the manual checks.

## Automated checks

From the repository root:

```sh
python -m unittest discover -s tests -p test_prepare.py
python -m unittest discover -s tests -p test_extension.py
python -m unittest discover -s tests
```

Expected: all pass. Workflow-run tests skip with a reason only when `specify` 1.4.8 or later is
missing; a skip does not count as passing. The force matrix covers every row of the
[decision table](data-model.md#decision-table) with force on and off.

## Manual checks in a disposable consumer project

1. Create a project with `specify init` using the Copilot integration with skills, and install the
   extension from this checkout with `specify extension add --dev <path to src/factory>`.
2. Run `/speckit-factory-prepare` and commit the result.
3. Edit `.github/workflows/speckit-sync.yml`. Run `/speckit-factory-prepare`: it is
   `skipped-modified`.
4. Run `/speckit-factory-prepare force`. Expected:
   - the report states that force mode was used;
   - the file is `overwritten`, and `git diff` shows your edit reverted;
   - the manifest hash matches the file.
5. Run `/speckit-factory-prepare` again: the file is `unchanged`.
6. Run `/speckit-factory-prepare Force`: Prepare stops with the usage `/speckit-factory-prepare [force]`
   and nothing runs.
7. Run `specify workflow run .github/skills/speckit-factory-prepare/workflows/prepare.yml --input force=yes --json`:
   it fails with the allowed values `['true', 'false']`, and no new run appears under
   `.specify/workflows/runs/`.
8. Place your own file at a bundled path that Prepare has not recorded and run with force: it stays
   `skipped-untracked` and byte-for-byte unchanged.

## Recorded results

| Platform | Automated suite | Manual checks | Date | Notes |
|---|---|---|---|---|
| Windows | Pass: 301 tests, 13 skipped (release scripts need bash, zip and unzip; platform-specific cases). `test_prepare.py` 45/45 with none skipped, including the Spec Kit 1.4.8 workflow runs and the symbolic-link case. | Pending | 2026-12-18 | `python -m unittest discover -s tests` |
| Linux (or WSL2) | Pass: 297 tests, 10 skipped (zip and unzip not installed; the v1 baseline commit is missing from the `.git`-less copy). `test_prepare.py` 45/45 with none skipped. | Pending | 2026-12-18 | WSL Ubuntu, Python 3.14, Spec Kit 1.4.8; repository copied to `/tmp` |

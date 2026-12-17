# Quickstart: Validate Prepare

Run this guide after implementing the feature. Use Spec Kit v1.4.8 as the compatibility baseline, with `python3` and Git on `PATH`. Run all installation and failure cases in a disposable consumer repository, not the Factory development checkout. On Windows and POSIX, include a space in the consumer path.

## Validate source and package

From the Factory checkout:

```powershell
python3 -m unittest discover -s tests -p test_prepare.py
python3 -m unittest discover -s tests
```

The fixture suite covers installation, repeated no-op runs, mixed upgrades, retirement, and interrupted publication. The release checks verify that the generated ZIP contains `commands/prepare.md` and the three resources (`workflows/prepare.yml`, `workflows/prepare.py`, and `github/workflows/speckit-sync.yml`) and does not include consumer state. Run package checks on a host with Bash, `zip`, and `unzip` so they do not skip.

## Run from an installed command skill

1. In a fresh consumer directory, initialize a project with an integration that renders command skills. For the existing Factory Copilot skill layout:

   ```powershell
   specify init --here --integration copilot --integration-options="--skills"
   specify extension add --dev "<absolute path to Factory checkout>\src\factory"
   ```

2. Confirm that `.github\skills\speckit-factory-prepare\` contains `workflows\prepare.yml`, `workflows\prepare.py`, and `github\workflows\speckit-sync.yml`. The extension install must not yet create `.github\workflows\speckit-sync.yml`.
3. Run `/speckit-factory-prepare` from the consumer root. Expect `installed`, an exact byte-for-byte match, and a matching digest in `.specify\factory\prepare\manifest.json`. Run again; expect `unchanged` and identical bytes and modification times for the workflow and manifest.
4. Use a disposable fixture for the next bundle revision. Include an untouched managed file with new bundled bytes, a locally edited managed file, an unmanaged destination matching a newly bundled name, and a previously managed file omitted from the revision. Rerun from the regenerated skill. Expect `upgraded`, `skipped-modified`, `skipped-untracked`, and `retired`, with only eligible files and hashes changed. Use differing fixture revisions; do not modify release sources under `src/factory/github/workflows/` in the development checkout.

## Verify the runtime without Copilot

In a second disposable initialized Git project, use `specify init --here --integration none`. Reproduce the generated skill resource layout by copying the three verified archive resources into a local `prepare-skill` directory, preserving relative paths; this check does not claim the `none` integration generates a skill. In PowerShell, with the working directory at the consumer root:

```powershell
$workflow = (Resolve-Path .\prepare-skill\workflows\prepare.yml).Path
$run = python3 -c "import subprocess,sys; sys.exit(subprocess.run(['specify','workflow','run',sys.argv[1],'--json'], stdin=subprocess.DEVNULL).returncode)" "$workflow" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $run.status -ne 'completed') { throw 'Prepare failed' }
$state = Get-Content ".specify\workflows\runs\$($run.run_id)\state.json" -Raw | ConvertFrom-Json
$state.step_results.apply.output.data.files
```

Expect a completed shell-only run and one `installed` entry. With an instrumented fixture that emits a JSON list instead of the report object, expect a failed run, not a success-shaped result. With failure injected after a destination is published but before the manifest replacement, remove the fault and rerun: the newly published file is recognized without rewriting it or adopting an unrelated same-byte file; any unrelated or edited destination remains untouched. See the [contract](contracts/prepare.md) for reporting and the [data model](data-model.md) for retry behavior.

## Recorded results

Recorded on Windows with Spec Kit v1.4.8 and consumer paths that contain a space. Nothing was committed in any consumer project.

| Scenario | Result |
|---|---|
| Validate source and package | `test_prepare.py`: 23 tests passed. Full suite: 122 tests passed, 9 skipped. The 9 skips are the release-package checks, because this host has no `zip` or `unzip`. Run them on a host with Bash, `zip` and `unzip`, as CI does. |
| Steps 1–2: installed command skill | Copilot `--skills` project plus a dev install: the skill contained all three resources, and installing didn't create `.github/workflows/speckit-sync.yml`. |
| Step 3: first run and rerun | First run: `installed`, with bytes and manifest digest matching the source. Rerun: `unchanged`, with identical bytes and modification times for the workflow and the manifest. |
| Step 4: mixed upgrade | Revision 1 bundled `alpha`, `beta` and `gamma` plus `speckit-sync`, and all were `installed`. Then `beta.yml` was edited locally and an untracked `delta.yml` was created. Revision 2 changed `alpha` and `beta`, dropped `gamma` and added `delta`; the skill was regenerated by removing and re-adding the extension. One run reported `alpha` `upgraded`, `beta` `skipped-modified`, `delta` `skipped-untracked`, `gamma` `retired` and `speckit-sync` `unchanged`. Only `alpha`'s bytes and manifest hash changed. A rerun reported `alpha` `unchanged`, with every other entry the same, and changed nothing. Two further runs on the same inputs gave identical outcomes and files. |
| Runtime without Copilot | `--integration none` project with Copilot removed from `PATH`: the run completed and reported one `installed` entry. |
| Invalid report and interrupted publication | Covered by the fixture tests: `test_invalid_report_fails_the_run` (real Spec Kit run), `test_interrupted_install_is_recognized_without_rewriting`, `test_interrupted_upgrade_is_recognized` and `test_replaced_file_with_same_bytes_is_not_adopted_after_interruption`. All passed. |
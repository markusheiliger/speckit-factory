# Quickstart: Verify Factory Skill Naming

**Contract**: [consumer-skills.md](contracts/consumer-skills.md)

## Verify the renamed package in a clean consumer

Use Spec Kit CLI 1.4.8 and a disposable workspace outside the Factory checkout. Set
`$factorySource` to the absolute path of a renamed candidate package (`src/factory/` once
implemented), not the old package still in the repository. This proves naming and packaging,
not collision protection.

```powershell
specify init factory-naming-check --integration copilot --integration-options="--skills" --script ps --non-interactive --ignore-agent-tools
Push-Location .\factory-naming-check
specify extension add --dev $factorySource
specify extension list --json
Get-ChildItem -LiteralPath .github\skills -Directory -Name |
    Where-Object { $_ -like '*speckit-factory-*' }
Pop-Location
```

Expect `factory` with display name `Spec Kit Factory`, exactly the two names in the
[invocation contract](contracts/consumer-skills.md#invocation), Graduate's workflow under its
generated skill folder, and the `before_specify` hook registered for `speckit.factory.timestamp`.

After setup, give a tester only the updated packaged consumer README (`src/factory/README.md`),
not this quickstart, the setup output or the invocation contract. Confirm they can find and
start both skills by their displayed names on the first attempt without any hints.

To reproduce the native limitation, use two other disposable projects. Occupy the Graduate destination in
one, and the Timestamp destination in the other, with a consumer-owned skill. Run the same add
command. On 1.4.8, each add reports success, preserves the occupying skill, adds the other
Factory skill and registers the hook. Do not use this experiment as a supported install path.

## Rehearse the one-time dev reinstall

Start from a disposable copy of a consumer with the old `speckit-factory` development install.
Follow the dev reinstall instructions in the updated packaged README. From the consumer project
root, check both project skill destinations before running any removal:

```powershell
$targets = 'speckit-factory-graduate', 'speckit-factory-timestamp'
$occupied = @(Get-ChildItem -LiteralPath .github\skills -Force -ErrorAction Stop |
    Where-Object { $_.Name -in $targets })
if ($occupied.Count) {
    throw "Factory reinstall blocked: $($occupied.Name -join ', '). Resolve the conflict and retry."
}
```

Also confirm neither target is already visible in Copilot's skill list. Check the old generated
directories and extension files for user changes; if ownership or preservation is uncertain,
stop without removing the old copy. Only after these checks pass, run
`specify extension remove speckit-factory`, confirm the old ID is gone using
`specify extension list --json`, then run `specify extension add --dev $factorySource`.
Compare the skill lists, user-owned files and hooks. Only the new names should invoke Factory,
with no legacy aliases or duplicate Timestamp hook. Repeat with each target occupied and
with both targets free but a user-added file inside an old Factory-generated skill directory.
Use a separate fixture for each case. Record the installed extension, skill files and hook
registrations after setting up the fixture. Verify that the check identifies the occupied name
or unsafe file, does not invoke native remove or add, and leaves the old package, files and
working Timestamp hook intact.

## Verify the documented native release procedure

Run this full validation on Spec Kit 1.4.8, with versioned candidate release ZIPs and Copilot
signed in. Confirm the CLI version with `specify version`; a run on a newer version does not
replace the 1.4.8 run. Follow the updated repository README in disposable consumers using real
native release URLs, not a dev substitute. First verify the candidate ZIP declares ID `factory`,
the intended version and the expected resources. Inspect the skill list and both project skill
destinations. For a fresh install with both destinations free, set `$releaseUrl` to the verified
ZIP URL and run:

```powershell
specify extension add --from $releaseUrl
specify extension list --json
```

For a same-ID upgrade, start with an older `factory` package. Check that the generated files
and affected extension settings contain no user additions, edits or custom state that force-add
would replace. Stop on any uncertainty or conflict. Back up the prior package, registry, hooks,
settings and affected files; do not make concurrent project changes. Set `$priority` to the
recorded prior priority and `$releaseUrl` to the verified newer ZIP, then use:

```powershell
specify extension add --from $releaseUrl --force --priority $priority
specify extension list --json
```

Confirm the installed ID and version, both skill outputs, Graduate's workflow and Timestamp hook.
Compare unrelated files and settings before and after the operation. Force-add is not
transactional: on incomplete output or a failed upgrade, stop and recover from the backup.
Cancellation is not proof of installation even if the command exits successfully.

For each blocked case below, use a separate fixture. Start each upgrade fixture with the older
`factory` release installed. To simulate a name conflict there, put a consumer-owned skill in
place of just the selected generated skill, leaving the other target unchanged. Record the
installed version (or its absence), affected skills and files, and hook registrations after
fixture setup. Follow the documented checks and verify they identify the conflict and stop
before invoking native add or force-add. Compare the recorded state to confirm nothing changed.

| Scenario | Expected result |
|---|---|
| Fresh install | Copilot lists and invokes the two exact [public Factory names](contracts/consumer-skills.md#invocation), with no other Factory names; unrelated skills are unchanged. |
| Graduate | On a disposable feature, the public name starts the existing flow, asks for consent and runs the workflow bundled with the generated skill. |
| Timestamp | Invoking the public skill directly and using native `/speckit-specify` both follow the current UTC naming rules. Repeat with explicit, sequential and default directory choices and verify no override. |
| Same-ID upgrade | Start with a prior `factory` build. The new version replaces it under the same ID; both public names and the Timestamp hook work, and user-owned content survives. |
| Fresh install: `speckit-factory-graduate` occupied | Report the Graduate conflict and stop before native add. |
| Fresh install: `speckit-factory-timestamp` occupied | Report the Timestamp conflict and stop before native add. |
| Same-ID upgrade: `speckit-factory-graduate` occupied | Report the Graduate conflict and stop before force-add. |
| Same-ID upgrade: `speckit-factory-timestamp` occupied | Report the Timestamp conflict and stop before force-add. |
| Same-ID upgrade: user-owned file in a generated skill directory | With both Factory skills still present, report the unsafe file and stop before force-add. |
| Cancel native operation | Decline confirmation. Verify the previously recorded version, skills and hook state did not change; do not infer success from the exit status. |

After implementation, run `python -m unittest discover -s tests` from the Factory checkout.
Naming tests and the local suite do not replace the consumer install, upgrade and live skill checks.

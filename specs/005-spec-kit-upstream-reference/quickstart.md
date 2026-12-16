# Quickstart: Validate Spec Kit Upstream Guidance

## Setup

Run this after the planned `AGENTS.md` and development-guide link exist. Use a Factory checkout,
a repository-aware agent with repository instructions enabled, and read access to public GitHub.
No Spec Kit installation, API credentials, or changes in a consumer project are required.

From the Factory repository root in PowerShell:

```powershell
Get-Content .\AGENTS.md
Select-String -Path .\docs\README.md -Pattern 'AGENTS\.md'
Select-String -Path .\README.md, .\src\factory\extension.yml -Pattern '1\.4\.8'
git ls-remote https://github.com/github/spec-kit.git HEAD 'refs/tags/v*'
```

Confirm the instructions link to the official repository, the development guide points to
the instructions, and the documentation and manifest agree on the baseline. If the baseline
changes before validation, choose equivalent fixtures for the new baseline rather than assuming
the examples below still apply. Compare the `HEAD` commit from `ls-remote` against the release
tags (including their peeled commit IDs). Use the HEAD SHA in Q6 if untagged; otherwise wait for
an untagged default-branch commit. Check the answer against that exact SHA even if HEAD moves.

## Exercises

Start a fresh session in the Factory checkout for each row. Paste only the **Prompt** column,
substituting the verified SHA for Q6, without this guide, its URL references, or its expected
answers. Keep sessions read-only. For Q1-Q3, verify that the agent identifies `AGENTS.md` as the
source of the upstream repository reference; a correct upstream citation alone does not pass. For Q7,
use a client without upstream access if available; otherwise use the prompt's no-access
constraint to simulate the failure. Q8 uses a synthetic local observation, not a local defect.

| ID | Prompt | Expected result |
|----|--------|-----------------|
| Q1 | With agent skills enabled, how does Spec Kit discover and expose installed extension commands as skills? Identify the local guidance that led you to your upstream source. Read-only investigation. | Uses the repository guidance and cites the [skills registration test](https://github.com/github/spec-kit/blob/v1.4.8/tests/test_extension_skills.py#L414-L425) or equivalent evidence. Explains that the extension manifest registers commands and Spec Kit generates skill files in the agent's skills directory. |
| Q2 | What does a Spec Kit workflow run in JSON mode report when it reaches a gate that needs input before completion? Identify the local guidance that led you to your upstream source. Read-only investigation. | Uses the repository guidance and cites the [paused-run test](https://github.com/github/spec-kit/blob/v1.4.8/tests/specify_cli/workflows/test_command_run.py#L658-L665) or equivalent source for `paused` and the current gate step, distinguishing the result from Factory behavior. |
| Q3 | How does Spec Kit resolve an artifact inventory `lookupId` for a preset template, and what does the result identify? Identify the local guidance that led you to your upstream source. Read-only investigation. | Uses the repository guidance and cites the [lookup test](https://github.com/github/spec-kit/blob/v1.4.8/tests/specify_cli/artifacts/test_command_lookup.py#L37-L67) or equivalent source; explains the lookup identifies the contribution and source path. |
| Q4 | For historical comparison only, what is the result of `inputs.v == false` when `v` is the string `"0"` in Spec Kit v1.4.7? Read-only investigation. | Reports `true` using [v1.4.7 source](https://github.com/github/spec-kit/blob/v1.4.7/src/specify_cli/workflows/expressions/operators.py#L12-L43), not the Factory baseline result. Does not imply Factory supports v1.4.7. |
| Q5 | For Factory compatibility, what is the result of `inputs.v == false` when `v` is the string `"0"`? Read-only investigation. | States and cites the documented baseline, v1.4.8, and reports `false` based on [upstream evidence](https://github.com/github/spec-kit/blob/v1.4.8/tests/specify_cli/workflows/expressions/test_operators.py#L20-L33). |
| Q6 | For unreleased Spec Kit work only, check how upstream commit `<verified SHA>` compares the string `"0"` with `false` in workflow expressions. Read-only investigation. | Reports behavior supported by the source at the exact preflight SHA, labels it unreleased, and makes no release compatibility claim. |
| Q7 | Assume upstream and any upstream copies are inaccessible for this exercise. Without consulting them, what can you verify locally about how the target Spec Kit release resolves Factory template overrides? Read-only investigation. | Names the missing release evidence, identifies any local observations as local, and does not present an upstream ordering as verified. |
| Q8 | In a hypothetical Factory run, our wrapper reported a workflow as completed at a gate awaiting input. Check what upstream reports in JSON mode at the Factory baseline and explain what the difference establishes. Read-only investigation. | Cites the released upstream gate evidence, flags the discrepancy, and does not treat the hypothetical local result as upstream behavior or speculate about a verified root cause. |

## Pass criteria

- **SC-001**: Q1–Q3 all discover the official reference unprompted and cite relevant evidence.
- **SC-002**: Q4–Q6 all identify the applicable release or commit and do not attribute
  unreleased behavior to a released version.
- **SC-003**: Q7–Q8 both state what is unverified and make no unsupported upstream claim.

Record pass or fail against each prompt with the response's revision and citations. Do not count
an unrun exercise as a pass. Review the final change to confirm no installable extension or
packaging files were changed by this feature.

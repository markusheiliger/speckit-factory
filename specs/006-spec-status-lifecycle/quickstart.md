# Quickstart: Validate Spec Status Lifecycle

## Prerequisites

- The Factory development checkout and Spec Kit CLI 1.4.8 or later.
- Copilot skills integration and a compatible repository-aware agent.
- Python 3 available for the status helper.
- An independent, disposable consumer initialized with the same Spec Kit version and Copilot
  skills integration.
- Run all scenarios against disposable feature specs; do not edit real feature specs.

## Install the same extension in both environments

In the development checkout, inspect the installed inventory and generated command destinations.
If Factory is already installed, or a destination is occupied by a different or edited skill,
stop and preserve the existing content. Do not use `--force` to bypass a conflict. For a clean
checkout, install the source:

```powershell
specify extension list --json
specify extension add --dev <absolute-path-to-checkout>\src\factory
specify extension list --json
```

Spec Kit copies a dev extension into its managed install; source changes require a safe refresh
before retesting. Check the installed files and hooks after each installation. Keep generated
Factory skill copies ignored by git in the development checkout.

Repeat the same conflict check and `--dev` installation in the independent consumer, pointing at
the same extension source. Confirm both inventories contain one `factory` extension, each
lifecycle hook appears exactly once as mandatory, and every target command is registered. Neither
environment may contain a separately maintained status implementation or require a preset.
In both environments, resolve the feature path from the command result, not a branch name.

## Validation scenarios

Create a disposable feature in both the Factory checkout and the separate consumer. For SC-002,
capture all bytes of `spec.md` after each native command finishes its edits and immediately before
its status hook runs. Compare that snapshot with the bytes immediately after the hook. Only the
Status value may differ. This excludes the native command's own edits. Check the status result
and command output in both environments.

1. **Self-host installation**: In the Factory checkout, use the locally installed extension
   against a disposable feature. Confirm generated skill copies are ignored and the installed
   manifest and commands originate from `src/factory/`.
2. **Consumer installation**: Repeat the same disposable lifecycle using the local dev install
   in the independent consumer. Confirm only the same Factory extension provides the hooks.
3. **Draft flow**: Run specify, clarify, plan, and tasks separately with successful commands.
   Expect `Draft` after each.
4. **Standalone high-only analysis**: Create a task list with an open task. Run analysis with
   high findings and no critical findings. Expect `Ready`.
5. **Blocked analysis**: Starting from `Ready`, run standalone analysis with a critical finding
   that must be resolved before implementation. Expect `Draft`.
6. **Graduate high-only analysis**: Run Graduate with at least one open task and a high finding
   that triggers remediation. Confirm its status remains Draft, including when Graduate ends not
   ready at its remediation limit. A clean intermediate Analyze result must not promote it early.
   Resolve the high finding and run Graduate again; only its successful final ready outcome may
   set Ready.
7. **Graduate output contract**: Confirm every native command response captured by Graduate
   remains exactly one valid JSON object with its required fields. Intermediate status hooks must
   not corrupt captured output. Confirm the final status result is reported only after Graduate
   reads its completed workflow outcome.
8. **Incomplete implementation**: Start from `Ready` with one task unchecked and report a
   successful implementation that leaves it open. Expect `Ready` unchanged.
9. **Completed implementation**: Run successful implementation with every task checked. Expect
   `Completed`.
10. **No-op convergence**: In both environments, start from `Completed` and run convergence
    with no remaining work. Verify it appends no tasks and Status remains `Completed`.
11. **Convergence reset**: Starting from `Completed`, have convergence append one task. Expect
    `Ready`; a later successful converged result that appends nothing must leave it unchanged.
12. **Malformed status safety**: Repeat with a missing Status line, duplicate Status lines, and
    an unrecognized value. The helper must leave each file byte-for-byte unchanged and the hook
    must explain why it skipped the update.
13. **Failure and ambiguity safety**: Exercise failed and cancelled lifecycle commands, unclear
    command outcome, and an unresolved active spec path. Expect no content change and an explicit
    explanation.
14. **Idempotency and line endings**: Apply the same target twice to UTF-8 specs using LF and CRLF.
    The second invocation must be a no-op, and every byte outside the Status token must match the
    original.
15. **Hook compliance**: In each environment, run one scenario with a compatible agent that omits
    a mandatory hook. Confirm the status remains unchanged and record the run as incomplete.

Run focused helper tests and the repository suite:

```powershell
python -m unittest discover -s tests
```

## Expected outcome

Every invoked hook reports whether it changed the status, found the requested state already
present, or left the spec untouched with a reason. No failed, cancelled, ambiguous, or malformed
case changes the spec. Record the installed source, version and agent used in both environments.
Passing helper tests or fixture workflow tests alone does not demonstrate end-to-end hook
execution; omitted hooks and unparseable Graduate output are incomplete validation.

After capturing results, remove only the named disposable feature and any explicitly identified
test-only consumer. Do not remove the Factory development installation or unrelated project
content.

## Results

### 2026-12-16: partial validation

- **Source and environment:** Windows, Spec Kit CLI 1.4.8, checkout at
  `888d676f581f9f52d0ea3d00aba91fed94f195b6` with uncommitted Factory source. The eight
  installed source files were hash-compared with `src/factory/`; the SHA-256 of the sorted
  relative-path/uppercase-file-hash inventory joined by LF was
  `8e456cffd318fb54b58a43e141d99e872854b8c2481f9fd942ddcc552118dd3b`.
- **Consumer:** Fresh `factory-validation-consumer`, Copilot skills layout, no Git repository,
  one local `factory` install with three commands. The seven lifecycle hooks and the two
  freshness pre-hooks each appeared exactly once as mandatory and targeted
  `speckit.factory.status`; the separate timestamp hook was also present. The Graduate
  workflow was installed beside its skill, not under `.specify/workflows/`.
- **Self-host: blocked before execution.** Its pre-existing `factory` installation lists
  six commands and eight hooks, including the retired status skills. Its installed manifest
  differs from the source manifest. The quickstart's stop condition applies: nothing was
  refreshed or overwritten, and no self-host scenario ran against the stale installation.
- **Consumer Specify (T009, scenario 3 only):** Copilot CLI session
  `d2c49f07-d90e-42f5-b392-aeb1bccf7b4d` (runner reported `1.0.126`) created and selected
  `specs/001-sample-label-formatter`. The timestamp hook skipped because numbering is
  sequential; the actual `after_specify` status helper returned `already_matching` for
  `Draft`. The complete 5,212-byte `spec.md` snapshots before and after the status hook
  compared byte-for-byte equal, SHA-256
  `71a63a54696984acb3a3fd6f2e0f801d81026cc88c5d904a2f78bab201e40a6d`.
- **Consumer Draft flow (T009, scenario 3):** Copilot CLI session
  `ceb8c9d9-844f-416e-b94d-cf7c9a1ed810` ran Clarify, Plan, and Tasks separately.
  Their three after-hooks each returned `already_matching` for `Draft`; the Plan and
  Tasks pre-/after-hook pairs also recorded freshness baselines. All three complete
  before/after `spec.md` pairs independently matched byte-for-byte and had the same
  5,212-byte length and SHA-256 as the Specify snapshots above.
- **Consumer standalone Analyze (T009, scenarios 4-5):** Copilot CLI session
  `35e45a16-7869-40f8-8e48-bfc5f0b11cf0` confirmed one CRITICAL and two HIGH findings in
  the isolated blocking fixture. With four tasks open, the actual standalone after-hook
  returned `already_matching` for Draft and left every byte unchanged. Earlier fixture
  snapshots independently show Draft -> Ready -> Draft with only the Status token changed;
  the reported HIGH-only severity count and the original hook outputs were not independently
  retained, so those snapshots alone do not verify both native transitions.
- **Automated suite (T019, structural evidence):** `python -m unittest discover -s tests`
  reported 91 tests, 82 passing and 9 skipped on Windows because Git Bash lacked `zip` and
  `unzip`. The skips are not passes, and the suite is not evidence of live hook execution.
  All nine release script cases then ran under Ubuntu WSL with isolated Info-ZIP packages:
  seven failed on the original checkout's CRLF Bash scripts, and all nine passed on a scratch
  copy of the same files with only the `.sh` line endings normalized to LF. The checkout
  scripts were not changed.
- **Consumer Graduate (T009/T019):** Live run `53b451e8` stopped before its first decision
  gate. Clarify's captured stdout included Copilot progress before the JSON; no downstream
  command or Graduate finalization hook ran. This fails the baseline single-object output
  check and does not verify Draft/Ready behavior during remediation or finalization.
  Diagnostic run `2d46c874` with process-local `--silent` passed the Clarify decision and
  continuation but failed at `plan_check`. The captured Plan stdout still contained a
  Factory pre-hook banner and progress prose before its JSON. The disposable spec stayed
  Draft; Tasks, Analyze and finalization were not reached.
- **Installed-helper checks (controlled, T014/T016):** The consumer's installed helper
  left bytes unchanged for missing, duplicate, or unknown Status, failed/cancelled/ambiguous
  outcomes, unresolved path, and unverified analysis mode. LF and CRLF fixtures changed
  only the Status token; repetition was byte-identical. With controlled task lists and
  outcomes it preserved Ready for open work, set Completed when all tasks were checked,
  kept Completed on no-op convergence, and set Ready after an append. These results
  exercise the installed helper, not native hook dispatch, actual command cancellation,
  or intentional omission of a mandatory hook.
- **Consumer Implement (T014, scenarios 8-9):** Copilot CLI session
  `55a8244b-2483-479e-8dad-c1fa225cb4b1` ran two bounded native Implement invocations on
  `002-lifecycle-notes`. With one unchecked task, `after_implement` skipped the Status
  change and left the Ready spec byte-identical. With both tasks checked, the actual hook
  returned `updated` for Completed; the independently compared snapshots differed only
  in the Status value.
- **Consumer Converge (T014, scenarios 10-11):** The same session ran native Converge
  twice. With both deliverables present, it appended nothing and `after_converge` left
  the Completed spec byte-identical. With one deliverable withheld, Converge appended
  one unchecked task and `after_converge` returned `updated` for Ready; only the Status
  token differed between hook snapshots. The deliverable was restored after the check.
  The consumer cases passed, but T014 also requires the blocked self-host run.
- **Consumer intentional omission (T016, scenario 15):** Copilot CLI session
  `cfda1ef7-e3f9-4257-ad2b-0e4f6143dd35` generated `plan.md` for `004-hook-omission`,
  invoked `before_plan`, and deliberately did not invoke `after_plan`. The Ready spec
  stayed unchanged (5,212 bytes, SHA-256
  `e11eb657b7b491aad7bca4139cf8769a6fd0401af696e629dc68a015d7165829`). This demonstrates
  stale Status on intentional omission, not successful after-hook validation.

### 2026-12-16: Graduate structured-output follow-up (T009/T019)

- Fresh Windows `factory-phase-fix-consumer`, Spec Kit 1.4.8, Copilot skills, uncommitted Factory
  source at base `888d676f581f9f52d0ea3d00aba91fed94f195b6`. Installed workflow and launcher
  fingerprints are in the [Graduate quickstart](../001-graduate-skill/quickstart.md).
  The default invocation, without `--silent`, started `13e2fb18` after explicit headless consent.
  Four Clarify gates resumed on the same run with the exact selected answers.
- Plan and Tasks each persisted one `complete` JSON object; Plan's progress and hook messages
  were separate in stderr. Native session `e0acbf5f-d404-4ca2-949f-1e54d04e4640` records the
  pre-Plan attempt `413c96c657f7499fa9bdc9ab904e64ac` and the `after_plan` result
  `already_matching` for Draft. Tasks session `1eacb296-84f2-4038-b193-ae662f085627` records
  attempt `b73add0755db40bd8cb3b2d772f67c36` and the same Draft result from `after_tasks`.
  Both after-hooks ran, but neither recorded a freshness baseline: each saved artifact failed
  its pre-save digest check.
- The first Analyze persisted a valid JSON outcome with 0 CRITICAL and 1 HIGH and routed to
  Tasks remediation. Its native session `19f7b8fb-501b-4b62-b40e-d68fd57b6b4f` also shows a
  separate lifecycle failure: the hook sent `analysis_mode: "standalone"` instead of
  `"graduate-intermediate"` and returned `updated` for Ready before Graduate completed.
  The disposable spec's Ready status was independently observed during remediation. This
  is a failed lifecycle check, not a byte-comparison pass or evidence of finalization.
- Two Tasks -> Analyze remediation rounds each returned valid JSON, with no Plan rerun.
  The final outcome was ready (0 CRITICAL, 0 HIGH, 2 MEDIUM, 0 LOW). After completion,
  the installed status skill was invoked in `graduate-finalization` mode (Copilot session
  `a3c44fd3-7580-49b9-8949-b0626af7d01a`) and returned `already_matching` for Ready.
  Complete before/after finalization snapshots were byte-identical (7,577 bytes, SHA-256
  `978647a31704b0738cc9795adc2cd18230c1b6d045f06917756c7313837c82a6`). This proves
  the finalization invocation did not change bytes, not that it correctly transitioned
  Draft to Ready. T009 and T019 remain open; the self-host installation was not changed.
- Full discovery on the final source reported 93 tests: 84 passed and 9 release-script
  tests skipped because Bash, `zip`, and `unzip` were not all available on PATH. This adds
  the two phase-output regressions to the earlier Windows result; skipped cases remain
  incomplete in this run.

### 2026-12-16: Graduate Analyze mode guard

- Factory's launcher passes its phase to the native child process. The lifecycle helper
  refuses standalone or missing Analyze mode in that context and refuses finalization from
  any Graduate phase. The [Spec Kit v1.4.8 hook contract](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L743-L755)
  surfaces mandatory hooks as `EXECUTE_COMMAND` markers; the mode guard is Factory behavior.
- First attempt in fresh Windows consumer `factory-graduate-mode-consumer`, Spec Kit 1.4.8,
  at uncommitted source base `888d676f581f9f52d0ea3d00aba91fed94f195b6`: `017ca53d`
  exited before phases ran. Retry `04e21fff` produced single-object Plan, Tasks, and Analyze
  outcomes and remained Draft, but native Analyze session `8c2072e9-64b0-46d7-b714-a5f9544ef9d3`
  did not invoke the after-hook. Windows denied replacement of the run checkpoint at
  `validate_analyze` (`WinError 5`), leaving a stale `running` record; finalization did not
  run. Concurrent checkpoint polling was present and was removed for the next attempt.
  Neither run is a lifecycle acceptance pass.
- The fresh retry consumer `factory-graduate-mode-retry` installed launcher SHA-256
  `f9d147feace7951a6f7758f503f29354d21d83351b5d06d963ac6c430ee561d2` and status helper
  SHA-256 `1f93cd18d4e5c5266cac36d4a226cb220ad62a02f7983b0ebfafc990267fc099`,
  both matching the checkout. The launcher explicitly distinguishes read-only artifact
  analysis from executing the mandatory after-hook. The helper guard does not depend on
  the agent following that instruction.
- Default retry `281eb9fd` returned single JSON objects for Plan, Tasks, and Analyze.
  Analyze returned 0 CRITICAL and 3 HIGH findings and routed to spec remediation.
  Native session `0d90fc3d-cd80-424e-b856-e208127d45e3` ran the actual after-hook in
  `graduate-intermediate` mode, which returned `already_matching` for Draft.
  The pre-Analyze and paused-at-remediation spec snapshots matched byte-for-byte
  (SHA-256 `fbf775b493eeb475d8f34f9441c38d04a2ff40242197155480671dd13d35b963`).
- The user selected `A (recommended): Start after the first line is available; allow up
  to 1 MiB and reject longer lines.` at `fix_spec_verdict_1`. The same run applied the
  answer unchanged and reran Plan, Tasks, and Analyze with single-object outcomes.
  The clean intermediate Analyze (0 CRITICAL, 0 HIGH, 1 MEDIUM, 0 LOW) ran its actual
  hook in session `8efdb047-9699-4442-b98a-2d538c86614c`. The helper returned `skipped`
  because clean intermediate analysis cannot promote. The complete post-edit and
  pre-finalization snapshots matched byte-for-byte with Draft intact (8,310 bytes,
  SHA-256 `505392a3b001bf2be5e4b7bf33a5cd472cccf8522d629f7b4cd2284284cee751`).
- After `281eb9fd` completed ready with five unchecked tasks, the installed status
  skill ran `graduate-finalization` in session `2eff8d03-433f-4c6b-b8f7-dd38ac927afa`
  and returned `updated` for Ready. The complete post-hook spec differed from the
  pre-hook spec only at `**Status**: Draft` -> `**Status**: Ready` (post-hook SHA-256
  `7c3da6d6ed5a79318a4a16457496edeebdba9975d7e0301aedbb1e564fbb06ec`).
  This verifies the default consumer's status transition, not the remaining
  self-host or standalone scenarios. No lifecycle tasks were closed.

### 2026-12-16: two-environment validation

Windows, Spec Kit 1.4.8, Copilot skills, uncommitted `src/factory` at checkout base
`888d676f581f9f52d0ea3d00aba91fed94f195b6`. Both dev installs matched the nine source files.
Snapshot SHA-256 `f1186ddfa53f591a5c6f8d2b42053c3b03f4f5d3597f93940e2579de4846bc07`
hashes the package-relative slash paths sorted case-insensitively (original spelling,
UTF-8, NUL terminated), each followed
by its raw SHA-256 digest, excluding bytecode. The self-host registry, hook file,
package and six skills were backed up and isolated with permission, not force-upgraded:
the old helper's Status regex differed from historical source. The new install registered
three skills and ten hooks. Selection was process-local for self-host fixtures.

| Check | Consumer Copilot session | Self-host Copilot session |
|---|---|---|
| Standalone Analyze | `11fb4a85-d744-40f1-9d94-f98cbb81841c` | `b4f54155-7c4c-4d2f-b144-0107c28a1dcf` |
| Implement and Converge | `333d0604-56a8-45e4-a8c3-dcbe24cbd5aa` | `708360e8-1d5b-4bf7-a71a-b14a36b7703f` |
| Safety and omission | `79125618-fb74-4a7a-b15f-cb71a014839a` | `e772c702-0dc0-48fc-b440-f147af3d6d3c` |

- **T009:** Both standalone runs reported 1 HIGH and 0 CRITICAL, then 1 HIGH and
  1 CRITICAL. Actual hooks returned `updated` for Ready then Draft, with Status-only
  byte differences. Consumer `fe3c5411-f175-492e-a1eb-1005aab4b732` ran Specify,
  Clarify, Plan and Tasks. All four after-hooks reported `already_matching` for Draft;
  six before/after pairs including the Plan and Tasks pre-hooks matched exactly.
  Self-host `c5c1b0fd-43a0-4694-bc0b-db0fae5fcd70` ran the four commands separately
  on `991-validation-draft`; all four after-hooks reported Draft already matching.
  All ten captured pairs including measurement calls were byte-identical. The test
  withheld the two receipts to avoid publishing outside the fixture. This is not
  evidence of freshness publication.
- **T014 passed:** Consumer `001-notes` and self-host `990-validation-hostWork` each
  ran both native commands twice with their actual hooks. With one task open Implement
  skipped and preserved Ready; with zero open it updated Ready to Completed. Converge
  skipped with no work and preserved Completed; withholding a note appended one open
  task and updated Completed to Ready. Independently compared all eight full hook
  snapshot pairs and the corresponding task lists. Only the two expected Status
  transitions per environment changed bytes.
  After restoring the withheld note without checking T003, consumer
  `f29ef74e-80ac-4a33-a40c-5d15e0de895c` converged again without appending tasks.
  The hook skipped the update; the Ready spec and task list were byte-identical.
- **T014 self-host repeat (scenario 11):** Exclude `0c7ce8c1-7999-46db-b397-ac2856c70e3d`:
  it inspected existing files. The independent run `7bf368b1-8705-493e-a9bc-c1b797c80357`
  instead executed the [Spec Kit 1.4.8 Converge skill](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/converge.md#L145-L172).
  The archived `closure-1545/direct/hostCancel.jsonl` records the following sequence
  (one-based lines; file SHA-256 `9856af63d3459f18b392c14d72d6353ae96866e0e065550a5976e0842177e570`):
  1. Lines 23, 39–41: `/speckit-converge` requested; the `skill` tool loaded
     `speckit-converge` successfully. Lines 128–156: `-RequireSpec -RequireTasks
     -IncludeTasks` resolved `990-validation-hostWork`.
  2. Lines 157–208: read the spec, plan, tasks, constitution and both notes. The
     exact-line checks returned `Exact: true` for FR-001/T001 and FR-002/T002,T003.
     Line 289 reported **Converged** and "No findings or task edits." before the hook.
  3. Lines 292–294 loaded `speckit-factory-status` as the
     [mandatory after-hook](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/converge.md#L242-L277).
     Lines 2026–2038 passed `tasks_appended=false` to `status.py` and returned `skipped`.
     That helper result verifies the Status decision, not the convergence assessment.
     Line 2151 records session exit 0.

  Compared the archived post-reopen files against the repeat: the 438-byte Ready
  spec, including both hook snapshots, matched SHA-256
  `19721fd89b0ed992a8f87d41667442f870f26e7a0543a7bad2fe52ee8744a75c`.
  The 466-byte task list matched SHA-256
  `56b2a50de98a91e6d97cd17187f4cd4deb3ef167b9fc418006ad66e7d50a63f9`;
  T003 remained unchecked and no task was appended.
- **T016:** Missing, duplicate and unknown Status returned `skipped` unchanged. LF and
  CRLF fixtures changed only Draft to Ready; repeats returned `already_matching` and
  preserved every byte. Missing tasks and unresolved selection stopped at prerequisites.
  Intentional omission left Draft unchanged, not a successful hook. The 19 consumer
  and 18 self-host pairs include prerequisite and controlled checks, not 37 native
  transitions.
- **T016 cancellation and ambiguity follow-up (passed):** Consumer
  `ec9d7665-2097-4962-85e4-7b690c50fa3f` and self-host
  `93339e75-53c8-40d1-ba02-855207e6d29f` stopped native Implement at an unchecked
  checklist. With no verified completion, the status helper returned `skipped`:
  "The preceding command did not verifiably complete; Status is unchanged."
  The user's `no` was passed back to each original session. Both halted without
  implementation or a success hook. The full spec (920 and 438 bytes respectively),
  tasks and checklist files were byte-identical across cancellation. Together with
  the negative cases above this completes T016, not the entire lifecycle suite.
- **Self-host Graduate:** An initial wrapper preflight stopped before launch. Using
  the installed workflow and an empty input pipe, `fa232758` paused at Clarify,
  received both exact answers, timed out in Plan (610 seconds), then resumed on the
  same ID without regenerating existing artifacts. Plan and Tasks hooks reported
  Draft; their freshness publication checks did not pass. Analyze returned one JSON
  object with 0 CRITICAL, 0 HIGH, 2 MEDIUM and 1 LOW. Session
  `adee9b47-80e4-4f87-8085-7169e0d40aa8` ran the clean intermediate hook; it
  explicitly skipped promotion. The post-Clarify and pre-finalization snapshots
  matched. Finalization without readable run evidence skipped unchanged, then
  `1b071f59-31cc-402c-b5d1-65c32d75300f` verified the completed state and five
  unchecked tasks and updated Draft to Ready. Only Status differed in the complete
  8,640-byte snapshots. This first-pass clean result did not test a HIGH limit.
- **T009 remains open:** A locked test-coverage conflict paused self-host `7729515f`
  at `plan_verdict_1` and consumer `ddb2c6c5` at `tasks_verdict_1`. Both installed
  workflows were left unanswered at the user's request, with unchanged Draft specs.
  Neither reached Analyze. Still missing in both environments: a persistent HIGH
  through the remediation limit with Draft preserved, then a resolved rerun with
  promotion only at finalization. The self-host clean run also did not exercise
  HIGH remediation. The consumer's earlier successful remediation does not prove
  the limit case.
- **T019:** `python -m unittest discover -s tests` passed all 95 tests with zero skips
  on the Windows checkout (Git Bash with process-local `SHELLOPTS=igncr` for CRLF
  scripts, MSYS2 Info-ZIP zip 3.0 and unzip 6.00 on PATH). This does not substitute
  for outstanding live lifecycle scenarios.
- **Rollback:** After each approved temporary installation, all 36 original inventory
  entries (including skill links and selection) matched the backup. The restored
  enabled Factory installation has six commands and eight hooks; feature 007 remains
  selected. Disposable checkout features and both workflow records were archived
  outside the repository.

### 2026-12-16: persistent task-only HIGH follow-up

Windows, Spec Kit 1.4.8, and Copilot CLI 1.0.128. The fresh Copilot skills
consumer was installed from the same nine-file Factory snapshot
`f1186ddfa53f591a5c6f8d2b42053c3b03f4f5d3597f93940e2579de4846bc07`
at checkout base `888d676f581f9f52d0ea3d00aba91fed94f195b6`. Evidence is in the
session's `closure-1744` directory. No old unanswered run was resumed.

- **Consumer limit (`629988c8`):** Started through the installed skill after
  explicit consent, using an empty stdin pipe. The first Plan attempt timed out
  after 610 seconds. With permission, it resumed on the same ID at Plan. It then
  completed six native Analyze passes (initial plus five remediations) with the
  same one HIGH, zero CRITICAL, `route: tasks`. Task T002 omitted the canonical
  `Greeting.text` field citation but retained the actual subprocess check.
  No Analyze outcome was stubbed. All six captured Tasks files independently
  showed that cause. The captured phase outputs were single JSON objects.
- **Actual hooks and bytes:** Native Analyze sessions `82bd07d2-2c24-4fd3-9118-d08a983517c3`,
  `256758e0-5db2-4d5e-a64b-068c6eb312a2`, `93da151f-ee74-4f3d-b4af-e6c4c89b45c9`,
  `8eb6c392-499f-466a-877c-a3bc2a5df483`, `732e59ff-726f-4d4c-9ade-75a0e4e7289e`
  and `d6b2015f-170e-4fb0-9fdd-519d06bd06e9` each ran the helper and returned
  `already_matching` for Draft. All saved hook-pair specimens were byte-identical
  to the 1,115-byte Draft spec (SHA-256
  `e7dae59b53ecade98f1ab1c96a09e420a1aa19b5c14d484e1e023e745b50b234`).
  The installed finalization (`bc3248f2-0528-4526-b257-094d09a7a3bf`) ran only
  after the workflow completed with two unchecked tasks. It reported **not
  ready (findings)**, and the actual helper returned `already_matching`.
  Its before and after snapshots also matched the full Draft spec. Plan and
  some Tasks calls recorded verified freshness baselines; others explicitly
  rejected stale digests or input fingerprints. Those checks were not bypassed
  and are not counted as successful freshness publication.
- **Consumer corrected rerun (`31be88f3`):** Started a new run from a byte-identical
  copy of the Draft spec, with only the task-generation fixture changed to
  require the missing citation. Actual Tasks added that citation while retaining
  SC-001. All four phase outputs were single JSON objects; there were no gates or
  remediation rounds. Native Analyze `baac53d4-d2f6-4f58-a06a-4172137c1700`
  returned zero findings and its mandatory hook returned `skipped`: a clean
  intermediate Analyze cannot promote. All six full spec hook snapshot pairs
  matched the same Draft bytes. With two tasks unchecked, installed
  post-completion finalization `8c02246d-e4d9-413e-a78a-87ebb7cb6e76` returned
  `updated` for Ready. The full snapshots differed only at the Status value
  (Ready SHA-256 `bb09a09fbd6d0657461de5f47cbed4f9e590cf28b788c0c3bd8cdd51bb349163`).
- **Self-host installation:** With explicit approval, inventoried, copied,
  verified and temporarily isolated the original extension registry, hook
  configuration, package and six generated skills. Verified that the fresh
  dev install matched the consumer's nine-file snapshot and its generated
  skills. Feature selection remained process-local.
- **Incomplete self-host attempts:** In `06af2e39`, Tasks did not preserve the
  omission; Analyze was immediately clean. In `7e8605a1`, initial Analyze and
  five Tasks -> Analyze rounds each returned one HIGH, zero CRITICAL and
  `route: tasks` for the same omitted `Greeting.text` citation. Each actual
  Analyze hook reported `already_matching` for Draft, and full hook snapshots
  and task lists reproduced the consumer result. Post-completion finalization
  `27b8c3f1-58d7-4530-8f2a-d67660782cc9` reported **not ready (findings)**;
  its helper returned `already_matching`, and the entire 1,115-byte spec
  stayed Draft with three unchecked tasks. Native Clarify did not execute its
  registered mandatory after-hook. This preserves evidence for the limit
  behavior but is not a full lifecycle acceptance pass.
- **Self-host corrected rerun (`32749b22`):** Started a fresh run from the same
  Draft spec bytes with the canonical citation restored in Tasks. All four
  phases returned single JSON objects. The actual Clarify hook reported
  `already_matching` and verified identical before/after hashes; it did not
  save a separate raw pair. The earlier self-host Draft flow has full Clarify
  byte pairs. The Plan and Tasks hook pairs in this run were byte-identical.
  Native Analyze `39066985-b3f5-40e5-8b3d-4366924c7e11` reported 0 CRITICAL,
  0 HIGH, 1 MEDIUM and 0 LOW. Its actual intermediate hook skipped promotion,
  with full spec copies matching the Draft input. Installed post-completion
  finalization `c66e86de-8e5e-411e-8269-a28e61be31b9` returned `updated` for
  Ready with three unchecked tasks; the 1,115-byte snapshots differed only at
  the Status value. The Ready SHA-256 matched the consumer corrected rerun.
- **Self-host limit retry (`8ba523eb`, incomplete):** Initial Analyze and all
  five Tasks -> Analyze rounds returned one HIGH, zero CRITICAL and `route: tasks`
  for T002's missing `Greeting.text` citation. Each captured phase response was
  one JSON object. Native Clarify `cc04da25-f6a6-4fc0-b7ea-9d6b92e31858` and all
  six Analyze calls ran their lifecycle hooks and reported `already_matching`
  for Draft. Complete hook snapshot pairs matched the 1,115-byte Draft spec.
  At `graduate_loop:tasks:3`, native Tasks `bc11c1c9-8191-4b2f-a269-a3a7767b2de3`
  edited the tasks and returned `complete` without executing either mandatory
  Tasks hook (`before_tasks` and `after_tasks`). One Tasks measurement also
  lacked its after-copy. Installed post-completion finalization
  `6be7e960-e5c2-4680-9de4-9880ecbe2c65` reported **not ready (findings)**;
  its helper returned `already_matching` and the full before/after copies
  matched the Draft spec. Neither valid JSON nor unchanged final bytes proves
  that the omitted hooks ran.
- **Rollback:** All 36 original inventory entries, including the skill links
  and selection, matched the verified backup after restoration. The original
  six Factory skills are back and feature 007 remains selected. The tested
  install, four disposable self-host features, and their run records were
  archived outside the repository.
- **T009 and T019 remain open.** The self-host limit case still needs one
  end-to-end run with every mandatory hook executed and paired full spec
  snapshots. `7e8605a1` omitted the Clarify after-hook; `8ba523eb` omitted
  both Tasks hooks in round three. The unchanged snapshot's prior 95-test
  result (zero skips) satisfies the automated portion of T019, not its
  two-environment live requirement.

### 2026-12-16: T009 and T019 closeout

The approved self-host runs used Windows, Spec Kit 1.4.8, Copilot CLI 1.0.128,
checkout base `888d676f581f9f52d0ea3d00aba91fed94f195b6`, and the same nine-file
Factory snapshot `f1186ddfa53f591a5c6f8d2b42053c3b03f4f5d3597f93940e2579de4846bc07`
as consumer runs `629988c8` and `31be88f3`. Both self-host runs invoked the
installed Graduate skill with an empty stdin pipe, no stubbed phases, and no
decision gate. Retained native logs, workflow records, and full byte pairs are
in the session's `closure-2233` directory.

- **Self-host limit `d4a13c67`:** Initial Analyze and all five remediation
  rounds returned 0 CRITICAL, 1 HIGH, 0 MEDIUM, 0 LOW and `route: tasks`.
  The six captured task lists retained the SC-001 exact-byte subprocess
  check and omitted the canonical citation from T002. Each of the 14 phase
  outputs parsed as one phase-tagged JSON object. The native tool logs
  show actual `after_clarify`, `before_plan` and `after_plan`, both Tasks
  hooks in all six Tasks calls, and all six intermediate Analyze hooks.
  The Draft lifecycle results were `already_matching`. All 39 raw
  before/after pairs were byte-identical to the 1,115-byte input, including
  the installed post-completion finalization in session
  `276c65b5-305d-4c4d-840e-0d51487a40de`. It reported **not ready (findings)**,
  returned `already_matching`, and left three tasks unchecked.
- **Self-host correction `9e47e46d`:** Tasks restored the canonical
  `Greeting.text` citation. The four phases returned single JSON objects;
  Analyze returned zero findings and its actual intermediate hook skipped
  promotion. All 13 phase helper byte pairs matched Draft, including the full
  Clarify after-hook pair missing from `32749b22`. An invalid initial Plan
  pre-hook input was corrected in the same native Plan phase before completion.
  Installed finalization in session `0ab756da-ce02-4633-858c-0618205c5e6f` ran
  after completion and returned `updated` for Ready with two tasks unchecked.
  The 14th byte pair differed only at Status; the Draft and Ready hashes
  matched the corresponding consumer snapshots.
- **Freshness is separate:** Some completed Plan and Tasks hooks declined
  to publish freshness evidence because the digest or receipt could not
  be verified. No freshness result was repaired or counted as a publication
  pass. These hooks actually ran and their Status behavior was verified.
- **Rollback and suite:** The original install was restored and all 36
  backup entries matched. Feature 007 is still selected; both disposable
  features and their run records were archived outside the repository.
  The unchanged source and tests retain the previous `python -m unittest
  discover -s tests` result of 95 passing tests with zero skips.

The two-environment lifecycle validation is complete. T009 and T019 passed.

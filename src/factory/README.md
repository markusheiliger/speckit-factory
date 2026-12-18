# Spec Kit Factory extension

This directory is the installable Spec Kit extension. Add commands under `commands/` and register them in `extension.yml`.

Install this directory during development after confirming the project has no existing Factory
installation or conflicts at the four generated skill names (Graduate, Timestamp, Status, and Prepare):

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/factory
```

See the [repository README](https://github.com/markusheiliger/speckit-factory#install-in-a-spec-kit-project)
for release installation and upgrade checks.

## Replace an old dev install

Only the legacy `speckit-factory` **`--dev`** copy needs this one-time reinstall. It is not a
release upgrade. Before removing it:

1. Check all four names in Copilot's skill list and check for files or folders at
   `.github/skills/speckit-factory-graduate`, `.github/skills/speckit-factory-timestamp`,
   `.github/skills/speckit-factory-status`, and `.github/skills/speckit-factory-prepare`.
   Also check that `factory` is not already registered and has no leftovers under
   `.specify/extensions/factory/` or in `.specify/extensions.yml`. If either name is occupied
   or the add would replace existing content, stop before running remove or add. Identify
   the conflict and resolve it with its owner; do not overwrite or delete it.
2. Check the old generated skill directories and the old extension files and configuration.
   Compare them with a clean copy of the old dev installation. If removal would delete any
   user-added file, edit or custom configuration, or you cannot verify that removal is safe,
   stop and leave the old copy and its hook intact.
3. If both checks pass, remove the old copy and verify that the old ID and generated entries
   are gone before adding the new source:

   ```sh
   specify extension remove speckit-factory
   specify extension list --json
   # Continue only after verifying removal.
   specify extension add --dev /absolute/path/to/speckit-factory/src/factory
   specify extension list --json
   ```

Verify the `factory` ID, all four generated skills, Graduate's and Prepare's bundled workflows, the
`before_specify` hook for `speckit.factory.timestamp`, and all ten Status hooks: the seven
after-hooks and the Plan, Tasks, and Analyze pre-hooks (`before_plan`, `before_tasks`, and
`before_analyze`). Confirm no old Factory entries, duplicate hooks or changes to unrelated content.
A native add can skip a skill and still report success; if any output is missing, stop and
investigate before retrying.

Update saved references; the old names are not aliases:

| Old invocation | Replacement |
|---|---|
| `/speckit-speckit-factory-graduate` | `/speckit-factory-graduate` |
| `/speckit-speckit-factory-timestamp` | `/speckit-factory-timestamp` |

## Graduate

`/speckit-factory-graduate` drives the selected feature's existing `spec.md` to a ready-to-implement state.

**Requirements**

- Spec Kit 1.4.8 or later.
- The Copilot integration installed with skills (`specify integration install copilot --integration-options="--skills"`). Other integrations and the Copilot commands layout are not supported, and Graduate stops before running anything.
- Copilot CLI (`copilot`, or native `copilot.exe` on Windows) and Python 3 (`python3` on
  PATH), because the bundled phase launcher runs Copilot headlessly and validates its output.

**How it runs**

- The workflow `workflows/graduate.yml` is copied into the generated skill folder and run from there with `specify workflow run <path>`. It is never installed in `.specify/workflows/`.
- The phase launcher invokes the native skills with Copilot CLI JSONL output and reads the
  terminal assistant response, not the last JSON-looking substring of a text transcript.
  Earlier progress and hook messages are kept separate from the phase outcome. Spec Kit
  v1.4.8 [disables structured output for captured command steps](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/command/__init__.py#L356-L361);
  Graduate uses the bundled launcher rather than that text capture path.
  The launcher preserves Spec Kit's tool-approval opt-out and selects JSONL itself;
  it does not apply `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS` to these phase calls.
- Graduate asks for consent first, because steps run headless with automatic tool approval. If `plan.md` or `tasks.md` already exists, it also asks before regenerating them.
- **Clarify loop**: Clarify repeats until it finds no questions, for at most 5 answered rounds plus a final check. If questions still remain after that, the run ends as not ready (clarification).
- **Remediation loop**: Plan, Tasks and Analyze run once. While Analyze reports CRITICAL or HIGH findings, a remediation round restarts at the earliest affected artifact: a Clarify fix round for the specification, Plan for the plan, or Tasks for the task list, followed by the remaining phases and Analyze. At most 5 remediation rounds run. MEDIUM and LOW findings are reported but do not block.

**Decisions**

Each phase returns one JSON outcome. When a phase needs a user decision, the run pauses at an unused gate, Graduate shows the phase's questions and choices unchanged, and resumes the same run with the user's exact answers. Cancelling or leaving a question unanswered leaves the run paused at the same gate; invoke Graduate again with the answers to continue.

**Failures**

Missing, malformed, prose-only or inconsistent phase output, including invalid Analyze counts or routes, fails the run before any dependent phase. Graduate reports the phase, round, run ID and corrective action.

**Readiness**

Graduate reports one of:

- **ready**: the final Analyze reports no CRITICAL or HIGH findings;
- **not ready (findings)**: findings remain after the remediation limit;
- **not ready (clarification)**: questions remain after the Clarify limit;
- **unknown**: the run failed or did not finish.

**Privacy**

Captured phase output and answers persist in local run state under `.specify/workflows/runs/`. Do not enter secrets as answers.

## Spec status lifecycle

The Factory extension maintains the existing `**Status**` field in each feature's `spec.md`.
Install the published Factory package using the [repository installation guide](https://github.com/markusheiliger/speckit-factory#install-in-a-spec-kit-project), or use the development install above; verify the `factory` extension and its registered commands and hooks with `specify extension list --json`. The same extension provides status lifecycle behavior in consumer projects; it is not a separate preset and does not modify Spec Kit core.

Status, native completion hooks, Converge, and Graduate finalization use the same evaluator.
A nonempty, fully checked task list takes precedence and yields Completed. A recorded Ready
or Completed spec with both checked and unchecked tasks is Ready without rechecking
pre-implementation evidence. Otherwise, Ready requires current Plan, Tasks, and clean Analyze
evidence, unchecked tasks, verified prerequisites, and no unresolved clarification markers.
Definite failures, including missing evidence in this readiness pass, yield Draft; evidence
that cannot be verified makes the decision inconclusive unless a definite failure also exists.

[Spec Kit v1.4.8 surfaces hooks for the agent to execute](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L743-L755).
An early exit can occur [before the after-hook](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L65-L74);
it is not a `finally` handler. Factory evaluates failures reported by the native command or
observed by the Graduate launcher without publishing evidence or replacing the original failure.
Unmanaged exits that Factory cannot observe are not covered. Converge only evaluates; it records
no evidence. Graduate's captured phase result excludes evidence and Status diagnostics.

### Check and correct a spec's Status

Run `/speckit-factory-status` to check the selected feature, or name the exact
project-relative feature directories to check instead:

```text
/speckit-factory-status specs/012-billing product/features/tax
```

The command returns one result per distinct target in the order requested:

| Result | Meaning |
|---|---|
| `unchanged` | The recorded Status matches the verdict. |
| `corrected` | Factory confirmed a write in either direction and reports the previous and resulting Status. |
| `inconclusive` | Factory could not verify the target, its readiness, or the write. Fix the reported problem before retrying. |

Only the designated Status value in an evaluated `spec.md` can change. Factory checks unnamed
prerequisites without writing them and re-evaluates transitive dependents of confirmed changes.
Corrected unnamed dependents are reported separately. A failed write does not undo a confirmed
correction to another spec. Direct Status does not publish evidence, analyze or regenerate artifacts,
prompt, or perform Git or remote operations.

**Migration from the former Status modes:** Remove the public `revalidate` argument
and name the specs you intend to check; there is no implicit all-spec scan. Bare Status
now validates and can correct the selected feature, not produce a read-only freshness
report. The former direct `status.py revalidate` runner and its versioned JSON and exit
codes are no longer supported. Use the Spec Kit command; there is no replacement public
runner or machine-readable contract. Evidence recording and Status evaluation still run
in their normal hook and internal workflow contexts.

### Portable readiness evidence

V2 evidence is stored under `.specify/factory/freshness-v2/` using portable project-relative
feature identities and CRLF-normalized fingerprints for UTF-8 text. Commit these records with
the project so fresh checkouts can reuse them. The Plan and Tasks pre-hooks still bind evidence
to the measured inputs and the confirmed final save of the measured text. A save that differs
only in CRLF/LF line endings still matches; any other difference publishes no evidence. A
status-only edit does not affect artifact freshness, but a substantive edit can invalidate
verified evidence. Analyze records its measured spec, plan, and tasks fingerprints and verified
critical and high finding counts. Existing v1 records are retained and are converted only by the supported
Factory upgrade when their original checkout binding and complete evidence can be verified.
The upgrade result lists each v1 record it finds as `migrated`, `already_migrated`,
`unverifiable` or `error`, and counts v1 record groups bound to another checkout as unbound. Absent, malformed,
foreign-checkout or since-edited records are never converted; those artifacts report `unknown`
until a normal Plan or Tasks run records new evidence. Do not commit the legacy, machine-local
`.specify/factory/freshness/` directory. When a record is not converted, the upgrade prints on
stderr whether to rerun it in the original checkout or rerun `/speckit-plan` or `/speckit-tasks`.

Replace former JSON dependency arrays with a Markdown bullet list in the spec header.
Link targets are relative to the declaring spec folder and point to a feature folder or its `spec.md`:

```markdown
**Depends on**:

- [Prepare workflows](../008-prepare-workflows/spec.md)
```

Configure extra roots in the version-controlled
`.specify/factory/spec-locations.json`, for example
`{"additional_roots":["product/features"]}`. Missing, ambiguous, cyclic, Draft or otherwise
unverified dependencies block readiness when the dependency rules run. A malformed declaration
is diagnosed only in the readiness pass, not when task completion or implementation progress
already determines the verdict.

The four former skills (`/speckit-factory-status-draft`, `/speckit-factory-status-analyze`,
`/speckit-factory-status-implement`, and `/speckit-factory-status-converge`) are removed without
aliases. Use `/speckit-factory-status` to check and correct status and the native commands for lifecycle
updates. Custom callers should pass the actual command context to `speckit.factory.status`, not
a requested target value. Use the repository upgrade guide to refresh an existing installation.

## Prepare

`/speckit-factory-prepare` installs the GitHub Actions workflows bundled with Factory into the
project's `.github/workflows/` folder and safely upgrades them in later runs. Installing or upgrading
the extension does not change `.github/workflows/`; run Prepare when you want the bundled workflows.
The initial release bundles one placeholder, `speckit-sync.yml`: it runs only when started manually,
requests no repository permissions and performs no synchronization or deployment.

**Requirements**

- Spec Kit 1.4.8 or later with `specify` on `PATH`, Python 3 as `python3`, and Git.
- Run from the repository root of an initialized Spec Kit project. Copilot CLI is not needed.
- A skills layout that copies command resources into the generated skill, such as Copilot with
  `--skills`. Spec Kit gives Markdown, TOML and other non-skill outputs no resource copies, so
  Prepare cannot find its workflow there.

**How it runs**

- Bundled sources live in the extension's `github/` folder, which mirrors the consumer's `.github/`.
  Prepare processes only `github/workflows/`; other `github/` content is reserved for future features.
- The command checks prerequisites, runs the skill's own `workflows/prepare.yml` once with
  `specify workflow run <path> --json`, and reports the outcome recorded in
  `.specify/workflows/runs/<run_id>/state.json`. It never inspects or writes workflow files itself.
- The workflow has two shell steps and no agent steps. `apply` runs the bundled `prepare.py`, which
  makes every decision and file change and prints one JSON report. `validate` checks that report; an
  invalid report or a non-zero exit fails the run.

**Outcomes**

Each bundled or previously managed path is reported once, sorted by path, with a reason:

| Action | Meaning |
|---|---|
| `installed` | The destination was missing; the bundled file was written and recorded. |
| `upgraded` | The file still matched what Prepare last wrote and the bundle changed; it was replaced. |
| `unchanged` | The file already matches the bundle; nothing was written. |
| `skipped-modified` | The file was changed locally after Prepare wrote it, or is not a regular file; it was kept. |
| `skipped-untracked` | A file Prepare did not write already exists there, even with identical content; it was kept and is not managed. |
| `retired` | Prepare wrote it earlier but the bundle no longer ships it; it was neither deleted nor recreated. |

**Ownership and recovery**

- `.specify/factory/prepare/manifest.json` records each written workflow's repository-relative path
  and SHA-256 hash. It lives in the project, not the installed extension, so it survives extension
  upgrades. Commit it together with the workflows. A malformed manifest stops the run before any
  workflow is written.
- Files are written atomically, one at a time, and the manifest is updated after each successful
  write. While a file is being written, `pending.json` describes it. If a run is interrupted, the next
  run recognizes a file it had already published (same file, intended hash) and records it; anything
  else is discarded and classified normally. A replaced file is never adopted only because its bytes
  match.
- `prepare.lock` prevents two Prepare runs at once. Prepare cannot stop other tools from editing the
  same files during a run.
- Prepare needs a local file system with hard links and atomic replacement; otherwise it stops with
  an explicit error.

Prepare only changes local files. It never commits, pushes or changes GitHub settings, and it takes
no input and asks no questions.

## Timestamp

In Copilot's skills layout, invoke `/speckit-factory-timestamp` directly. Native `/speckit-specify`
also runs it automatically through the mandatory `before_specify` hook
(`speckit.factory.timestamp`). In projects whose `.specify/init-options.json` selects timestamp
numbering, it uses UTC for the spec directory's `YYYYMMDD-HHMMSS` prefix. The format is unchanged.

**When it acts**

- It supplies `SPECIFY_FEATURE_DIRECTORY` only when the effective numbering mode is timestamp and no directory was provided explicitly.
- Explicit directories, sequential numbering and projects without a numbering setting are left to native Spec Kit.
- It never creates the spec directory or files, writes `.specify/feature.json`, or touches branches. Branch names created by other hooks (such as the git extension) keep their own timestamps.

**How it builds the directory**

The bundled helper `scripts/timestamp.py` reports the UTC timestamp, the numbering settings and the file that currently supplies `speckit.specify`. It finds that file with `specify artifact info speckit.specify`, which reflects presets and overrides, and falls back to the default integration's manifest under `.specify/integrations/`. The hook then follows that file's own rules for the directory name and only replaces the timestamp. It never copies those rules.

**Requirements**

- Spec Kit 1.4.8 or later, with the `specify` CLI on `PATH`.
- A Python 3 interpreter available to the agent's shell. Spec Kit fixes the interpreter when the extension is installed: the project's `.venv`, then `python3` or `python` on `PATH`, otherwise the interpreter running Spec Kit.

**Failures**

If the project uses timestamp numbering but the specify skill file cannot be found, the hook reports `TIMESTAMP_OUTCOME=error` with the reason and supplies no directory, rather than guessing or falling back to local time.

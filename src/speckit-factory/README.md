# Spec Kit Factory extension

This directory is the installable Spec Kit extension. Add commands under `commands/` and register them in `extension.yml`.

Install this directory during development with:

```sh
specify extension add --dev /absolute/path/to/speckit-factory/src/speckit-factory
```

See the repository [README](../../README.md) for release installation and [`docs/README.md`](../../docs/README.md) for development and publishing guidance.

## Graduate

`/speckit-speckit-factory-graduate` drives the selected feature's existing `spec.md` to a ready-to-implement state.

**Requirements**

- Spec Kit 1.4.8 or later.
- The Copilot integration installed with skills (`specify integration install copilot --integration-options="--skills"`). Other integrations and the Copilot commands layout are not supported, and Graduate stops before running anything.
- Copilot CLI (`copilot`), because workflow steps run through it headless.

**How it runs**

- The workflow `workflows/graduate.yml` is copied into the generated skill folder and run from there with `specify workflow run <path>`. It is never installed in `.specify/workflows/`.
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

## Timestamp

The `speckit.speckit-factory.timestamp` command is registered as a mandatory `before_specify` hook, so the native specify command runs it automatically. In projects whose `.specify/init-options.json` sets timestamp numbering, it makes the new spec directory's `YYYYMMDD-HHMMSS` prefix use UTC instead of local time. The format is unchanged.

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

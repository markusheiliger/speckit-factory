# `/speckit-factory-graduate`

Back to the [help overview](../README.md). Used in the scenario
[Get a spec ready for implementation](../scenarios/ready-to-implement.md).

Graduate drives the selected feature's existing `spec.md` to a ready-to-implement state. It runs
Spec Kit's Clarify, Plan, Tasks and Analyze in a bundled Spec Kit workflow and fixes CRITICAL and
HIGH findings from the earliest affected artifact. It never creates a feature, implements code,
commits or pushes.

## Invocation

```text
/speckit-factory-graduate
```

Graduate works on the currently selected feature. It takes no parameters; text you add is used as
context or, for a paused run, as your answers to its questions.

## Prerequisites

- Spec Kit 1.4.8 or later.
- The Copilot integration installed with skills
  (`specify integration install copilot --integration-options="--skills"`). Other integrations
  and the Copilot commands layout are not supported; Graduate stops before running anything.
- Copilot CLI (`copilot`, or native `copilot.exe` on Windows) and Python 3 as `python3`.
- A selected feature whose `spec.md` exists.

## How it runs

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start(["/speckit-factory-graduate"]) --> preflight["Preflight: integration, CLIs, selected feature"]
    preflight -->|check fails| stopped(["Stopped: nothing run"])
    preflight --> consent{"Consent to headless run?<br/>Regenerate existing plan and tasks?"}
    consent -->|declined| declined(["Stopped: no changes"])
    consent -->|confirmed| discover["Clarify: find questions"]
    discover -->|questions| answer["Paused: you answer"]
    answer --> apply["Clarify: apply answers"]
    apply -->|next round| discover
    discover -->|questions after 5 answered rounds| notReadyClarify(["Not ready: clarification"])
    discover -->|no questions| plan["Plan"]
    plan --> tasks["Tasks"]
    tasks --> analyze["Analyze"]
    analyze -->|no CRITICAL or HIGH findings| ready(["Ready"])
    analyze -->|findings after 5 remediation rounds| notReadyFindings(["Not ready: findings"])
    analyze -->|findings| route{"Earliest affected artifact"}
    route -->|spec| fixSpec["Clarify fix round"]
    route -->|plan| plan
    route -->|tasks| tasks
    fixSpec --> plan
```

- Graduate first checks its prerequisites and asks for your consent, because workflow steps run
  headless through Copilot CLI with automatic tool approval. If `plan.md` or `tasks.md` already
  exists, it also asks before regenerating them; that one confirmation covers later remediation
  rounds.
- **Clarify loop**: Clarify repeats until it finds no questions, for at most 5 answered rounds
  plus a final check.
- **Remediation loop**: Plan, Tasks and Analyze run once. While Analyze reports CRITICAL or HIGH
  findings, a remediation round restarts at the earliest affected artifact and runs the remaining
  phases and Analyze again, for at most 5 rounds. MEDIUM and LOW findings are reported but do not
  block.
- The workflow `workflows/graduate.yml` runs from the generated skill folder with
  `specify workflow run <path>`; it is never installed in `.specify/workflows/`. Its phase
  launcher runs each native skill with Copilot CLI JSONL output and reads only the final
  assistant response as the phase outcome, because Spec Kit v1.4.8
  [disables structured output for captured command steps](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/command/__init__.py#L356-L361).
  The launcher keeps Spec Kit's tool-approval opt-out and does not apply
  `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS`.
- After a completed run, Graduate runs [Status](status.md) for the feature and reports the
  resulting `Status` separately from readiness.

## Decisions

Clarify, Plan, Tasks and Analyze can each pause the run for a decision. Graduate shows the phase's
questions and choices unchanged and resumes the same run with your exact answers. If you cancel
or leave a question unanswered, the run stays paused at the same question; invoke Graduate again
with your answers to continue.

## Results

| Readiness | Meaning |
|---|---|
| **ready** | The final Analyze reports no CRITICAL or HIGH findings. |
| **not ready (findings)** | Findings remain after the remediation limit. Graduate lists them. |
| **not ready (clarification)** | Questions remain after the Clarify limit. Graduate lists them. |
| **unknown** | The run failed or did not finish. |

Graduate also reports the MEDIUM and LOW counts, the artifacts produced and the Analyze report.

## Failures

Missing, malformed, prose-only or inconsistent phase output, including invalid Analyze counts or
routes, fails the run before any dependent phase. Graduate reports the phase, round, run ID and
the corrective action. After fixing the cause, resume with `specify workflow resume <run_id>` or
start a new run.

## Privacy

Captured phase output and your answers are kept in local run state under
`.specify/workflows/runs/`. Don't enter secrets as answers.

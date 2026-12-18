# `/speckit-factory-graduate`

Back to the [help overview](../README.md). Used in the scenario
[Get a spec ready for implementation](../scenarios/ready-to-implement.md).

Graduate drives the selected feature's existing `spec.md` to a ready-to-implement state. It runs
Spec Kit's Clarify, Plan, Tasks and Analyze and fixes CRITICAL and HIGH findings starting from the
earliest affected artifact. It never creates a feature, implements code, commits or pushes.

## Invocation

```text
/speckit-factory-graduate
/speckit-factory-graduate revoke-consent
```

Graduate works on the currently selected feature. Text you add is used as context or as your
answers to pending questions. `revoke-consent` removes your [consent](#consent) for this clone and
runs nothing.

## Prerequisites

- Spec Kit 1.4.8 or later.
- The Copilot integration installed with skills
  (`specify integration install copilot --integration-options="--skills"`). Other integrations
  and the Copilot commands layout are not supported; Graduate stops before running anything.
- Copilot CLI (`copilot`, or native `copilot.exe` on Windows) and a working Python 3; see
  [Python](../README.md#python).
- A selected feature whose `spec.md` exists.

## Consent

Each phase runs in its own Copilot CLI process that you can't see or type into, so it can't ask
you to approve individual tools: every tool call, including shell commands and file writes, is
approved automatically. Graduate therefore needs your consent before it runs anything.

- You give consent once per OS user and clone. Graduate shows what you consent to and asks the
  first time; later runs don't ask again. Another OS user, or another clone of the same repository,
  must give their own consent. Worktrees of one clone share it.
- The record is stored inside the clone's Git directory (`.git/speckit-factory/consent/`), so it is
  never committed and needs no `.gitignore` change. Outside a Git repository it is stored in
  `.specify/factory/local/`, a folder that ignores itself.
- If you decline, nothing is recorded and nothing runs.
- If what Graduate asks consent for changes in a later version, it asks again.
- `/speckit-factory-graduate revoke-consent` removes your record; the next run asks again.
- The workflow itself refuses to run without your consent, even when started directly with
  `specify workflow run`; it fails with a missing-consent error that names this command.
- `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` turns automatic approval off; phases whose tools need
  approval then fail. Consent is still required.

## How the command runs

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start(["/speckit-factory-graduate"]) --> preflight["Preflight: integration, files, CLIs,<br/>Python 3 selection, selected feature"]
    preflight -->|fails| stopped(["Stopped: nothing run"])
    preflight --> consent{"Consent recorded for<br/>this user and clone?"}
    consent -->|no| ask["Explain automatic tool approval<br/>and ask once"]
    ask -->|declined| declined(["Stopped: nothing recorded or run"])
    ask -->|given| grant["Record consent"]
    grant --> pending
    consent -->|yes| pending{"Questions pending?"}
    pending -->|yes| answers["Show questions unchanged,<br/>collect your answers"]
    answers -->|cancelled or unanswered| paused(["Paused: same questions"])
    answers -->|valid| record["Record answers"]
    record --> run
    pending -->|no| regen{"New graduation and<br/>plan or tasks exist?"}
    regen -->|declined| declined
    regen -->|confirmed or not needed| run["Run the workflow once"]
    run -->|another run holds the feature| busy(["Report run in progress<br/>and when its lease expires"])
    run -->|ended abnormally| release["Release the lease"]
    release --> outcome
    run --> outcome{"Graduation state"}
    outcome -->|interrupted| failed
    outcome -->|questions| pending
    outcome -->|failure| failed(["Report failure; run again to continue"])
    outcome -->|result| status["Evaluate Status"]
    status --> report(["Report readiness and Status"])
```

Within one invocation Graduate alternates between running the workflow and asking you the
questions a phase raised, until the graduation reaches a result, fails, or you stop answering. If
`plan.md` or `tasks.md` already exists when a new graduation starts, it asks once before
regenerating them; that confirmation covers later remediation rounds.

## Phase loop

A bundled controller, `workflows/graduate.py`, decides which phase runs next from the graduation
state it keeps for the feature. The Spec Kit workflow `workflows/graduate.yml` asks the controller
for the next phase, runs it and records the outcome, until the controller stops.

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    clarify["Clarify"] -->|questions| askClarify(["You answer"])
    askClarify -->|answers applied| clarify
    clarify -->|questions after 5 answered rounds| notReadyClarify(["Not ready: clarification"])
    clarify -->|no questions| plan["Plan"]
    plan --> tasks["Tasks"]
    tasks --> analyze["Analyze"]
    analyze -->|no CRITICAL or HIGH findings| ready(["Ready"])
    analyze -->|findings after 5 remediation rounds| notReadyFindings(["Not ready: findings"])
    analyze -->|findings| route{"Earliest affected artifact"}
    route -->|spec.md| clarify
    route -->|plan.md| plan
    route -->|tasks.md| tasks
```

- **Clarify loop**: Clarify repeats until it has no questions, for at most 5 answered rounds. Each
  time a remediation round restarts at Clarify, its loop gets 5 rounds again.
- **Questions from any phase**: Plan, Tasks and Analyze may also ask. After your answers are
  applied, the flow continues from the phase that asked.
- **Remediation**: while Analyze reports CRITICAL or HIGH findings, a remediation round restarts
  at the earliest affected artifact, for at most 5 rounds. Findings in `spec.md` restart at Clarify,
  in `plan.md` at Plan, and in `tasks.md` only at Tasks. MEDIUM and LOW findings are reported but
  do not block.
- The workflow runs from the generated skill folder with `specify workflow run <path>`; it is never
  installed in `.specify/workflows/` and never pauses. Graduate passes it the selected Python
  interpreter as the input `python` and runs its controller with the same interpreter; the report
  names it, for example `Python: python (PATH)`. Its phase launcher, `workflows/phase.py`,
  runs each native skill with Copilot CLI JSONL output and reads only the final assistant response
  as the phase outcome, because Spec Kit v1.4.8
  [disables structured output for captured command steps](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/command/__init__.py#L356-L361).
  The launcher keeps Spec Kit's tool-approval opt-out and does not apply
  `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS`.
- After a result, Graduate runs [Status](status.md) for the feature and reports the resulting
  `Status` separately from readiness.

## Questions

Graduate shows each phase's questions and choices unchanged and records your exact answers. If you
cancel or leave a question unanswered, nothing is recorded and the same questions stay pending;
invoke Graduate again with your answers to continue.

## Results

| Readiness | Meaning |
|---|---|
| **ready** | The final Analyze reports no CRITICAL or HIGH findings. |
| **not ready (clarification)** | Clarify still asks after 5 answered rounds in the current loop. Graduate lists the questions. |
| **not ready (findings)** | Blocking findings remain after 5 remediation rounds. Graduate lists them. |
| **unknown** | The graduation failed or has not finished. |

Graduate also reports the MEDIUM and LOW counts, the artifacts produced and the Analyze report.

## Failures and continuing

Missing, malformed, truncated, prose-only or inconsistent phase output, including invalid Analyze
counts or routes, stops the graduation before any dependent phase. So does a Copilot CLI failure or
an interrupted run. Graduate reports the phase, the round, the failure kind and the corrective
action. After fixing the cause, run Graduate again: it continues where it stopped without repeating
completed phases.

Only one run per feature can be active. If another run is in progress, Graduate says so and when
that run's lease expires; wait for it or stop it. An abandoned run's lease expires after 20 minutes.

Runs paused by the earlier gate-based Graduate workflow (workflow version 0.2.0) are not
continued; run Graduate to start a new graduation instead.

## Privacy

The graduation state, including your answers, is kept in `.specify/factory/local/graduate/`, which
Git ignores. Each run's results are kept in Spec Kit's run storage under
`.specify/workflows/runs/`. Don't enter secrets as answers.

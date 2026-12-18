# Contract: `/speckit-factory-graduate`

The user-facing command. It replaces the spec 001 command contract
([graduate-skill.md](../../001-graduate-skill/contracts/graduate-skill.md)).

## Invocation

| Input | Effect |
|---|---|
| (none) or free text | Start or continue graduating the selected feature. Free text is context, or answers to pending questions. |
| `revoke-consent` | Remove the current OS user's consent record for this clone, run no phase, and report whether a record was removed (FR-023). |

## Prerequisites

Unchanged from spec 001: the Copilot integration installed with skills, Copilot CLI, Python 3 as
`python3`, Spec Kit 1.4.8 or later, and a selected feature with `spec.md`. The skill folder must
contain `workflows/graduate.yml`, `workflows/graduate.py` and `workflows/phase.py`.

## Sequence

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start(["/speckit-factory-graduate"]) --> preflight["Preflight"]
    preflight -->|fails| stopped(["Stopped: nothing run"])
    preflight --> consent{"Consent recorded for<br/>this user and clone?"}
    consent -->|no| ask["Explain automatic tool approval<br/>and ask once"]
    ask -->|declined| declined(["Stopped: nothing recorded or run"])
    ask -->|given| grant["Record consent"]
    grant --> pending
    consent -->|yes| pending{"Questions pending?"}
    pending -->|yes| answers["Show questions unchanged,<br/>collect answers"]
    answers -->|cancelled or invalid| paused(["Paused: same questions"])
    answers -->|valid| record["Record answers"]
    record --> run
    pending -->|no| regen{"New graduation and<br/>plan or tasks exist?"}
    regen -->|declined| declined
    regen -->|confirmed or not needed| run["Run the workflow once<br/>with a new holder token"]
    run -->|lease held by another run| busy(["Report run in progress<br/>and when its lease expires"])
    run -->|ended abnormally| release["Release the lease with end"]
    release --> outcome
    run --> outcome{"Graduation state"}
    outcome -->|interrupted| failed
    outcome -->|questions| pending
    outcome -->|failure| failed(["Report failure; run again to continue"])
    outcome -->|result| status["Evaluate Status"]
    status --> report(["Report readiness and Status"])
```

- The command loops between asking and running within one invocation until the graduation reaches
  a result, fails, or the user does not answer.
- For each workflow run it creates a new random holder token and passes it as
  `--input holder=<token>`. If the run ends without reaching `end` (a crashed step or an
  interrupted process), it calls the controller's `end` with that token to release the lease, then
  reports from `status`.
- When `begin` refuses with `lease_held`, it reports that another run is in progress for this
  feature and when its lease expires, and tells the user to wait for it or stop it.
- It reads everything it reports from the controller's `status` output, never from prose.
- After a result, it runs Status finalization exactly as spec 001 did (FR-016).

## Reported results

| Readiness | When |
|---|---|
| **ready** | The final Analyze has no CRITICAL or HIGH findings. |
| **not ready (clarification)** | Clarify still asks after 5 answered rounds in the current loop. |
| **not ready (findings)** | Blocking findings remain after 5 remediation rounds. |
| **unknown** | The graduation failed or has not finished. |

A failure report names the phase, the round, the failure kind and the corrective action, and says
that running Graduate again continues without repeating completed phases.

## Never

- Answer, reword, translate or default a question for the user.
- Run a phase itself, or start the workflow without recorded consent.
- Commit, push, implement or release.

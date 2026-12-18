# Contract: `/speckit-factory-prepare`

Extends the spec 008 command contract. Only the changes are listed here.

## Invocation

| Input (after trimming the whole argument text) | Effect |
|---|---|
| empty | Run as today: `specify workflow run "<absolute workflow path>" --json`. |
| `force` | Run with force mode: `specify workflow run "<absolute workflow path>" --input force=true --json`. |
| anything else (for example `Force`, `--force`, `force now`) | Stop before running anything. Report that the argument is not supported and show the usage `/speckit-factory-prepare [force]`. |

The `force` argument is the user's confirmation. Prepare asks no questions in either mode.

## Sequence

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart TD
    start(["/speckit-factory-prepare [force]"]) --> args{"Argument"}
    args -->|other text| usage(["Stopped: usage shown, nothing run"])
    args -->|none or force| preflight["Preflight: skill resources, specify, python3, repository root"]
    preflight -->|check fails| stopped(["Stopped: nothing run"])
    preflight --> run["Run the workflow once<br/>force adds --input force=true"]
    run -->|failed| failed(["Failed: run ID and error"])
    run -->|completed| report(["Report force mode and one result per file"])
```

## Reporting

- State whether force mode was used, from `step_results.apply.output.data.force`.
- Present `overwritten` as: the file had local changes, they were replaced with the bundled
  version, and Prepare kept no copy. Point to version control (`git diff`, or the commit or stash
  made beforehand) to recover them.
- An `unchanged` entry whose file had been edited to match the bundle needs no action.
- All other actions are reported as today.

## Never

- Pass any input other than `force=true`, or retry automatically.
- Inspect, back up or restore workflow files itself.

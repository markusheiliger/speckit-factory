# Contract: Factory sync Spec Kit workflow and helper

Shipped in the extension package under `workflows/` and installed with it to
`.specify/extensions/factory/workflows/`. They are **not** resources of `speckit.factory.status`
([R13](../research.md#r13-how-the-helper-logic-reaches-projects)):

- `workflows/sync.yml`
- `workflows/sync.py`

## `workflows/sync.yml` (Spec Kit workflow)

```yaml
schema_version: "1.0"
workflow:
  id: "speckit-factory-sync"
  name: "Spec Kit Factory sync"
  version: "0.1.0"
  integration: copilot
requires:
  speckit_version: ">=1.4.8"
  integrations:
    - copilot
inputs:
  spec_ids:
    type: string
    required: true
steps:
  - id: status
    command: speckit.factory.status
    input:
      args: "{{ inputs.spec_ids }}"
    capture: true
    timeout: 900
```

- **Step**: exactly one, of type `command` (the default). There is no `shell` step, so no spec ID
  ever reaches a shell.
- **Dispatch**: Spec Kit runs `copilot -p "/speckit-factory-status <spec_ids>" --yolo` plus the
  flags from `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS`. A captured step requests Copilot's normal
  text output, not JSON ([R1](../research.md#r1-running-the-status-command-headlessly)).
- **Direct runs**: running it directly with `specify workflow run` is supported. Its result is the
  Status command's own report in the captured plain-text output.

## `workflows/sync.py` (helper run by the GitHub workflow)

```text
python3 sync.py --ids-file <path> --out <dir>
```

### Input

`--ids-file` is UTF-8 JSON:

```json
{"spec_ids": ["…"], "unsafe_ids": ["…"],
 "versions": {"speckit": "…", "speckit_from": "…", "factory": "…", "factory_from": "committed|installed"},
 "sources": {"speckit": "…", "factory": "…"}}
```

`versions` and `sources` are optional. The GitHub workflow fills them from the `detect` outputs
and the `factory` step, and `sync.py` copies them unchanged into `results.json` and the summary.
The arguments are paths only; the IDs themselves are never passed as arguments.

### Behavior

1. **Paths and baseline**: resolve the project root as the current directory, which must contain
   `.specify`. Locate `sync.yml` next to `sync.py`. Read every spec's Status with
   `status.discover_specs` (imported from `../scripts/status.py`).
2. **Run the batches**: for each batch of up to 50 IDs, in order:
   - Run `specify workflow run <sync.yml> --json --input spec_ids=<ids joined by single spaces>`.
     It runs as a subprocess with an argument list, `shell=False`, with
     `SPECKIT_INTEGRATION_COPILOT_EXTRA_ARGS` set to `--silent --no-ask-user`, appended to any value
     already in the environment.
   - The JSON outcome must have `status == "completed"`. Otherwise, stop with the run's `error`.
   - Read `.specify/workflows/runs/<run_id>/state.json` → `step_results.status.output`. If it or
     its `stdout` is missing → stop with `Cannot read the Status output of run <run_id>: <field>`.
     `exit_code` must be `0`, and `stdout_truncated` and `timed_out` must not be `true`;
     otherwise → stop with `The Status output of run <run_id> is incomplete: <field>`.
   - Treat `stdout` as plain text. An empty report → stop.
   - Read every spec's Status again. Classify each ID in the batch, and every other spec whose
     Status changed, as described in data-model.md
     [Spec result](../data-model.md#spec-result-resultsjson).
3. **Write the outputs**: add a result for every unsafe ID. Then write to `--out`:
   - `results.json`;
   - `summary.md`;
   - `corrections.patch`: `git diff --binary HEAD --` for each spec location; it may be empty.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | All batches ran. Results may include `inconclusive`. |
| 1 | A batch failed: Spec Kit, Copilot, a missing output, or an unreadable report. `results.json` and `corrections.patch` aren't written, but `summary.md` names the failed batch and the error. |
| 2 | Usage error: a bad argument, a missing ids file, or not a project root. |

### Report line matching

The captured text is split into lines. A line matches a spec when it
contains the ID as a whole token, and it names a result when it contains `inconclusive`,
`corrected` or `unchanged` (case-insensitive). A token is delimited by start or end of line,
whitespace, a backtick, `*`, `|`, `(`, `)`, `,` or `:`. For each ID, the **last** line that
matches and names a result decides; within that line, the first result word decides. Earlier
lines, such as progress text that names the ID, are ignored when a later line matches. Markdown
emphasis (`*`) and table pipes (`|`) act only as delimiters; no text is rewritten.
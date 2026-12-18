# Research: Prepare force overwrite

Target: Spec Kit v1.4.8, the compatibility baseline in [docs/README.md](../../docs/README.md#prerequisites).
Upstream evidence is cited at the `v1.4.8` tag. Local observations were made with the installed
`specify` 1.4.8 CLI on Windows on 2026-12-18.

## R1 Input type and validation

**Decision**: declare `force` in `prepare.yml` as

```yaml
inputs:
  force:
    type: string
    enum: ["true", "false"]
    default: "false"
```

and pass it to both shell steps as `PREPARE_FORCE: '{{ inputs.force }}'`. The helper checks
`PREPARE_FORCE` again and accepts only `true` or `false`, and an unset variable means `false`.

**Rationale**:
- **Documented contract**: workflow inputs may declare an `enum`
  ([types.md, Gate Verdict Inputs](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#gate-verdict-inputs)),
  and invalid types or `enum` values fail the call
  ([types.md, Workflow composition](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflow-steps/types.md#workflow-composition)).
- **Implementation detail**: membership is an exact, case-sensitive `value not in enum_values`
  test after type coercion
  ([engine.py L1494–L1570](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/engine.py#L1494-L1570)),
  done by `_resolve_inputs`
  ([L1391](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/engine.py#L1391))
  before any step runs.
- **Local observation** with a probe workflow and the same input declaration:
  - `force=True`, `force=yes` and `force=` (empty) exit 1 with
    `Error: Input 'force' value 'True' not in allowed values: ['true', 'false'].`
  - No run directory is created, so no step runs and no file is touched (FR-004, SC-005).
  - Omitting the input runs with `false`.
- The helper's second check covers direct helper runs and a hand-edited workflow copy. It fails
  before the lock, the manifest or any workflow file is read.

**Alternatives considered**:
- `type: boolean`: rejected. Spec Kit's coercion also accepts `True`, `TRUE`, `1`, `yes`, `0`
  and `no` (engine.py L1545–L1557), which FR-003 forbids.
- A string input without `enum`, validated only in the helper: rejected. Spec Kit would create a
  run that fails in `apply`, and the error would be less direct. Native validation is preferred
  (Principle III).

## R2 Whitespace around input values

**Finding**: `specify workflow run --input key=value` strips whitespace around both key and value
([_commands.py L194–L195](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/_commands.py#L194-L195),
an implementation detail). In the local probe, `--input "force= true"` completed with
`force=true`.

**Decision**: accept this as Spec Kit's behavior. The spec was updated during planning (FR-003,
FR-004, US3 scenario 3, FR-014, Assumptions), so whitespace is no longer listed as a rejected value.
Nothing else trims or normalizes the value.

**Alternatives considered**: working around the CLI is impossible without modifying Spec Kit
(Principle II).

## R3 Classification in force mode

**Decision**: in `Prepare.apply`, change only the branch where the destination is a regular file
whose hash differs from its recorded hash:

- Force off: `skipped-modified`, reason `modified` (unchanged).
- Force on, current content equals the bundle: no write. Update the record to the bundle hash,
  save the manifest atomically, and report `unchanged` with reason `realigned` (clarification
  2026-12-18).
- Force on, otherwise: `publish(..., expected=<current hash>)` and report `overwritten` with reason
  `overwritten`.

All earlier checks keep their order: missing file, untracked file, then non-regular path. So
untracked and non-regular paths can never reach the force branch (FR-007–FR-009).

**Rationale**: `publish` already replaces a file only if its hash still equals `expected` at swap
time; otherwise it returns `changed-during-run`. Passing the hash observed during the decision as
`expected` keeps that protection for forced writes (FR-007, FR-010).

**Report reasons**: each report entry carries a human-readable reason text. The existing `modified`
text says the file was "left unchanged", which would be wrong for a replaced file, so forced
replacements get their own text stating the cause and the consequence (FR-011). New `REASONS`
entries:

| Key | Text |
|---|---|
| `overwritten` | `Managed file was changed locally; replaced with the bundled content because force was used.` |
| `realigned` | `Managed file was changed locally to match the bundled content; record updated.` |

## R4 Interruption and recovery

**Decision**: no change to `pending.json` or `recover()`.

**Rationale**:
- A forced publication writes the same pending record as an upgrade. `expected` holds the
  user's hash instead of the recorded one; the schema already allows any digest.
- Interrupted after publication: `recover()` finds the destination hard-linked to the stage with
  the intended hash and records it. The rerun then reports `unchanged` (US4 scenario 1).
- Interrupted before publication: the user's file is untouched. Recovery discards the scratch
  files. The rerun classifies normally: `overwritten` with force, `skipped-modified` without
  (US4 scenario 2).
- The `realigned` case performs one atomic manifest write and needs no pending record.

## R5 Report shape and validation

**Decision**: the report becomes `{"force": <bool>, "files": [...]}`. The `validate` step also
receives `PREPARE_FORCE` and fails unless:

- the keys are exactly `force` and `files`;
- `force` is a JSON boolean equal to `PREPARE_FORCE`;
- `overwritten` appears only when `force` is `true` (FR-012).

**Rationale**: the report itself states whether force mode was used (FR-011). Checking it against
the workflow input means a stale or forged report can't claim a different mode. The command reads
the flag from `step_results.apply.output.data.force`.

**Alternatives considered**: a per-entry force marker was rejected as redundant.

## R6 Race-case test hooks

**Finding**: no existing test covers `changed-during-run` or `appeared-during-run`. The only
test-only fault injection, `PREPARE_TEST_FAULT=<point>:<name>`, either exits the process or raises
a link error.

**Decision**: add one test-only fault point, `race:<name>`, at the existing `before-publish`
location. It changes the destination (appending a byte, or creating the file when it is missing)
and lets the run continue. This exercises both race reasons with force on and off.

**Alternatives considered**: running a second process to change the file concurrently was rejected
because it is timing-dependent and flaky.

## R7 Workflow-run tests on Windows

**Finding**: `WorkflowRunTests` run the shipped `prepare.yml`, whose steps call `python3`. On
Windows machines where `python3` is the Microsoft Store alias, both existing tests fail. This was
observed while implementing spec 014, and the Linux run passed.

**Decision**: the workflow-run tests copy `prepare.yml` into the test skill folder with only
`python3` replaced by the quoted test interpreter, as `tests/graduate_harness.py` does for
Graduate. `tests/test_extension.py` keeps checking the shipped file's structure.

**Rationale**: FR-014 and SC-006 require the force workflow tests to pass on Windows. The test
must exercise Spec Kit's input handling, not the machine's `python3` alias.

## R8 Command argument handling

**Decision**: the command trims the whole `$ARGUMENTS` text.
- Empty: run without inputs.
- Exactly `force`: add `--input force=true`.
- Anything else: stop before preflight side effects and report the usage
  `/speckit-factory-prepare [force]`.

**Rationale**: FR-001 and FR-002. The command never builds other input values, so the plain-text
input error (R1) can only come from direct workflow runs.

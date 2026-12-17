# Contract: `speckit.factory.prepare`

## Command and workflow

- **Input**: No arguments or prompts. Run from an initialized repository root with `specify` and `python3` on `PATH`. Confirm the working directory is Git's repository root and reject a conflicting `SPECIFY_INIT_DIR` or a redirected Spec Kit run-state path before launch.
- **Dispatch**: From the command's own installed skill folder resolve `workflows/prepare.yml`. From the repository root invoke `specify workflow run "<absolute path>" --json` once with closed or empty stdin. Missing skill resources are an installation error, not permission to fall back to `.specify/`.
- **Execution**: Only shell steps. `apply` runs the mutating helper relative to `SPECKIT_WORKFLOW_DIR`; `validate` runs the same helper in validation-only mode with the raw `apply` stdout provided through the environment. Validation mode never inspects or mutates workflows. Nonzero exit, invalid JSON, or schema violation fails the run.
- **Reporting**: Treat CLI `run_id` and `status` as the run summary. Validate the run ID as a single safe path component before reading `.specify/workflows/runs/<run_id>/state.json`. Report success only when the CLI and saved run identify the expected completed run and both steps completed. The per-file report comes from `step_results.apply.output.data` in saved state. Do not recover a result by inspecting destinations. For absent or inconsistent state, a nonzero exit, or a non-completed run, report failure and the available diagnostic and run ID; do not claim no writes occurred or retry automatically.

## Helper outcome

On success the apply helper emits exactly one JSON object on stdout, encoded in UTF-8. Its `files` array is sorted by repository-relative path, with each path appearing exactly once. Destinations use `/` separators. Action names are the six listed in the [data model](../data-model.md#outcomes-and-transitions); reasons are non-empty stable explanations and do not contain timestamps or machine-specific absolute paths.

```json
{
  "files": [
    {
      "path": ".github/workflows/speckit-sync.yml",
      "action": "installed",
      "reason": "Destination did not exist."
    }
  ]
}
```

Reject wrong top-level or entry shapes, malformed or duplicate paths, unsupported actions, missing or blank reasons, invalid JSON, and out-of-order entries. An operational failure exits nonzero with actionable stderr; no success report is emitted for a partially applied run. Any published files remain recoverable according to the ownership protocol. No GitHub operation, Git mutation, or agent invocation is performed by either shell step.

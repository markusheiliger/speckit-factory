# Contract: Factory Status Revalidation

## Invocation

- `/speckit-factory-status` retains the read-only, selected-feature report and existing
  diagnostics for `plan.md` and `tasks.md`. It does not scan the project or migrate evidence.
- `/speckit-factory-status revalidate` is explicit and non-interactive. It does not accept a
  feature selection or arbitrary target Status. The skill calls the direct runner and
  presents its result, including actionable diagnostics.
- From the initialized project's root, call
  `python .specify/extensions/factory/scripts/status.py revalidate` for the same operation
  without an agent. This mode takes no stdin payload. Existing internal modes and their
  JSON input conventions are unchanged. Revalidation fails explicitly if the working
  directory is not the initialized root.
- The direct runner is usable in a Spec Kit workflow shell step or any local automation.
  Capture stdout even when the process exits nonzero; consumers must not infer the result
  from the outer workflow's run status. The command performs no staging, commit, push,
  issue, network, analysis, migration, or generation operation.

## Discovery and dependency declaration

By default scan for `spec.md` under `specs/`. A nonexistent default folder is an empty
default scope. Optional `.specify/factory/spec-locations.json` is version-controlled:

```json
{"additional_roots":["product/features","experiments/approved"]}
```

Additional roots are project-relative directories. Exclude out-of-scope examples and nested
initialized projects; do not follow link aliases. The full project-relative `feature` ID is
the same form used by evidence and results. Write canonical directory paths with `/` separators;
reject absolute or drive-relative paths, empty components, `.` and `..` segments, and `\` separators.

An unreadable, malformed, or invalid configuration file makes the run `failed` before any
Status writes. A syntactically valid configured root that is missing or cannot be inspected,
or an uninspected subtree, makes the run `incomplete` with a `discovery_failed` issue for its
portable location. The same applies if all configured locations fail inspection. Keep
independently verified decisions in inspected locations. A dependency that could be hidden
by the discovery gap is unverified, not missing. The absent default `specs/` alone remains
an empty scope, not a discovery failure.

Declare required dependencies in the spec header, alongside (but distinct from) Status:

```markdown
**Depends on**: ["specs/008-prepare-workflows", "product/features/shared-sign-in"]
```

Use one JSON array of directory IDs; omit the line or use `[]` for no dependencies.
Ignore mentions outside the canonical metadata region. A malformed or repeated declaration
is inconclusive. Exact IDs identify targets; no short-name/number lookup. Portability
collisions are ambiguous even on a case-sensitive filesystem. Required dependencies must
resolve uniquely, be acyclic, and have Ready or Completed Status. During revalidation an
otherwise eligible dependent cannot be verified if a Ready prerequisite cannot be verified;
an independent blocker still applies.

Use the [task inventory rules](../data-model.md#task-inventory) to count unchecked work.
Example checkboxes in fenced code, HTML comments, or quoted text do not count as tasks.

## Version 1 result

Stdout is one UTF-8 JSON object, including on an empty scan, incomplete run, or fatal failure.
Stderr may include human-readable reasons and suggested remedies; it is not a consumer API.

```json
{
  "schema_version": 1,
  "status": "incomplete",
  "specs": [
    {
      "feature": "specs/012-billing",
      "outcome": "demoted",
      "reasons": [{"code": "artifact_stale", "artifact": "tasks.md", "inputs": ["plan.md"]}]
    },
    {
      "feature": "specs/013-invoice",
      "outcome": "inconclusive",
      "reasons": [{"code": "dependency_unverified", "dependency": "specs/014-tax"}]
    }
  ],
  "issues": []
}
```

| Run `status` | Exit | Meaning |
|---|---:|---|
| `complete` | 0 | All outcomes were determined and applicable writes confirmed. A fully inspected scope with every Status verified and no Ready specs returns empty `specs` and `issues` arrays. Demotions are successful work, not errors. |
| `incomplete` | 1 | A candidate is inconclusive or errored, discovery is partial, a spec is unreadable, or a Status is unverified. This applies even when `specs` is empty. Some changes may already be confirmed. |
| `failed` | 2 | The project root or scope configuration could not be established. Populate `issues`; no writes were attempted. A valid scope with one or more failed directory reads instead returns `incomplete`. |

| Per-spec `outcome` | Recorded effect |
|---|---|
| `retained` | Ready was verified; no write, no reasons. |
| `demoted` | Factory confirmed its Status write to Draft. Include the confirmed cause(s). |
| `inconclusive` | No definite blocker and evidence or dependency readiness could not be established; no Status change. |
| `error` | An operational failure blocked a verified outcome or a write; do not claim a change. |

Stable spec reason codes: `artifact_missing`, `artifact_stale`, `artifact_unknown`,
`artifact_read_failed`, `no_unchecked_tasks`, `tasks_unverified`, `dependency_missing`,
`dependency_ambiguous`, `dependency_cycle`, `dependency_draft`, `dependency_unverified`,
`invalid_dependency_declaration`, `spec_changed`, `status_write_failed`,
`readiness_inputs_changed` (artifacts, evidence or tasks changed while being evaluated), and
`readiness_inputs_unverified` (they could not be read for the guarded snapshot).
Stable run issue codes: `invalid_project`, `invalid_spec_locations`, `discovery_failed`,
`spec_unreadable`, `status_unverified`, `ambiguous_spec_identity`.

Every reason/issue includes `code`; use `feature`, `dependency`, `artifact`, portable discovery
`location`, and sorted `inputs` only where applicable. Sort specs by feature ID and
deduplicate and sort reasons/issues by code then their portable details. No absolute paths,
system exception text, timestamps, or run IDs appear in stdout. Use stderr for platform-specific
error details. For a discovered `spec.md` that cannot be read, emit `spec_unreadable`;
for a readable spec whose Status cannot be verified, emit `status_unverified`. Include
the portable `feature` in `issues`, leave that spec unchanged, and omit it from `specs`.
Continue evaluating independently identified Ready candidates.

To act on changes, consume only entries with `outcome: "demoted"`, and handle nonzero run
status separately. A repeat run will not list previously demoted specs as Ready candidates;
an interrupted consumer should use its existing working-tree review procedure to reconcile
previously persisted changes.

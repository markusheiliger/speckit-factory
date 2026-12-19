# Data Model: Spec Kit sync keeps spec Status current

Plain data passed between the jobs of `speckit-sync.yml` and the steps of `sync.py`. Nothing is
stored beyond the run, except the committed corrections.

## Trigger context

| Field | Source | Rules |
|---|---|---|
| `event` | `github.event_name` | `push` or `workflow_dispatch`; nothing else triggers the workflow. |
| `ref_name` | `github.ref_name` | Must equal `default_branch`. A push to another branch skips every job. A manual start from another branch fails in `detect` (FR-005a). |
| `default_branch` | `github.event.repository.default_branch` | |
| `before`, `after` | push payload | `after` is the pushed commit. A `before` of all zeros means the first push. |
| `requested_ids` | `workflow_dispatch` input `spec_ids` (string, required) | Split on whitespace; duplicates removed, keeping the first occurrence. Never treated as paths. Empty after splitting → `detect` fails with the usage. |

## Spec locations

`["specs", *additional_roots]`. `additional_roots` comes from
`.specify/factory/spec-locations.json` and is validated like `status.py` `_configured_roots`:
- A missing file means there are no additional roots.
- A symlink, a non-regular file, invalid JSON, a missing `additional_roots` array, or a
  non-relative root fails `detect`.
- Roots are normalized with NFC and deduplicated.

## Base commit (push)

Chosen in this order ([R8](research.md#r8-which-commits-a-push-run-compares)):

1. `last_success`: the `head_sha` of the latest successful run of this workflow on
   `default_branch`, if it is an ancestor of `after`.
2. `before`: if it isn't all zeros and the commit exists or can be fetched.
3. None: all specs are affected (`mode = all`).

Also `mode = all` when `.specify/factory/spec-locations.json` is among the changed paths.

## Affected set

| Field | Type | Rules |
|---|---|---|
| `mode` | `changed` \| `all` \| `requested` | `requested` for manual starts. |
| `base` | commit SHA or empty | Empty for `all` and `requested`. |
| `spec_ids` | list of strings | **push**: each changed path is mapped to the nearest enclosing directory inside a location with `spec.md` at `after`, stopping at a nested `.specify`. Paths outside every spec add nothing. Specs that no longer exist are dropped. IDs are deduplicated and sorted by `(casefold, id)`. **requested**: `requested_ids` as given. |
| `unsafe_ids` | list of strings | IDs containing whitespace or control characters. They aren't passed to Status and are reported as `inconclusive`. |
| `count` | integer | `len(spec_ids) + len(unsafe_ids)`. `0` ends the run after `detect` (FR-007). |

## Recorded versions

| Field | Source | Rules |
|---|---|---|
| `speckit_version` | `.specify/integration.json` `version`, else `.specify/init-options.json` `speckit_version` | Must be a non-empty string; otherwise `detect` fails, naming both files. |
| `speckit_version_source` | the file it came from | Shown in the summary. |
| `factory_version` | `.specify/extensions/.registry` → `extensions.factory.version` | Must be a non-empty string. If `.specify/extensions/factory/extension.yml` exists, its `extension.version` must be equal (FR-009). |
| `factory_committed` | `.specify/extensions/factory/extension.yml` exists | `true` → reinstall from a copy of the committed files. `false` with `factory_version == "0.0.0"` → `detect` fails (FR-012). |
| `factory_from` | the evaluate job's `factory` step | `committed` or `installed`; what actually happened, reported in the summary and in `results.json` `versions.factory_from` (FR-014). |

## Install sources

| Field | Template (workflow `env`) | Override |
|---|---|---|
| `speckit_source` | `SPECKIT_SOURCE: git+https://github.com/github/spec-kit.git@v{version}` | Repository variable `SPECKIT_SOURCE` |
| `factory_source` | `FACTORY_SOURCE: https://github.com/markusheiliger/speckit-factory/releases/download/v{version}/speckit-factory.zip` | Repository variable `FACTORY_SOURCE` |

- **Override**: a non-empty repository variable wins over the template.
- **Substitution**: every `{version}` is replaced with the matching recorded version. A template
  without `{version}` is used as is.
- **Not needed**: the resolved `factory_source` is only used, and only shown as "not needed", when
  `factory_committed` is `false`.

## Batch

Consecutive slices of up to **50** `spec_ids`, kept in order, with one `specify workflow run` each
([R10](research.md#r10-batches-and-timeouts)).

| Field | Rules |
|---|---|
| `batches` | `ceil(len(spec_ids) / 50)`; `0` when only unsafe IDs remain. |
| `timeout_minutes` | `min(360, 15 + 15 × batches)`, computed by `detect` and used as the evaluate job's `timeout-minutes`. |

## Spec result (`results.json`)

```json
{
  "versions": {"speckit": "1.4.8", "speckit_from": ".specify/integration.json",
               "factory": "0.9.0", "factory_from": "committed"},
  "sources": {"speckit": "git+https://…@v1.4.8", "factory": "not needed"},
  "results": [
    {"id": "specs/012-billing", "outcome": "corrected", "role": "requested",
     "previous": "Ready", "resulting": "Completed", "detail": ""},
    {"id": "specs/013-tax", "outcome": "corrected", "role": "dependent",
     "previous": "Completed", "resulting": "Ready", "detail": ""},
    {"id": "specs/014-api", "outcome": "inconclusive", "role": "requested",
     "previous": "Draft", "resulting": "Draft", "detail": "<report line or reason>"}
  ],
  "corrections": ["specs/012-billing/spec.md", "specs/013-tax/spec.md"]
}
```

| Field | Rules |
|---|---|
| `outcome` | `corrected` when the spec's Status read before the batch differs from the one read after it ([R3](research.md#r3-telling-unchanged-corrected-and-inconclusive-apart)). Otherwise `inconclusive` or `unchanged`, from the **last** line of the captured plain-text report that names the ID and a result word ([report line matching](contracts/sync-speckit-workflow.md#report-line-matching)). With no such line: `inconclusive`, detail "The Status report has no result for this spec". Unsafe IDs: `inconclusive`, detail "Spec ID contains whitespace or control characters". |
| `role` | `requested` for IDs in the affected set; `dependent` for other specs whose Status changed. |
| `previous`, `resulting` | Status values (`Draft`, `Ready`, `Completed`) or `null` when unreadable. |
| `corrections` | Files under spec locations that changed in the working tree, sorted. Exactly the files in `corrections.patch`. |

## Correction set (`corrections.patch`)

`git diff --binary HEAD -- <spec locations>`, taken after the last batch.
- **Empty**: nothing to apply, so `apply` doesn't run (FR-024).
- **Scope**: changes outside spec locations (Spec Kit run state, reinstalled extension or skills)
  are never in the patch (FR-021).

## Apply attempt

| State | Next |
|---|---|
| `pushed` | Done. The summary names the commit. |
| `moved` (`[rejected]` fetch first/non-fast-forward) | Fetch, `git apply --check` on the new head, and push again (once). A second `moved`, or a patch that doesn't apply → **failed** with "re-run the workflow". |
| `refused` (`[remote rejected]`) | Rebuild the commit on the current head and force-push it to `speckit-sync/status-corrections`. Then update the open pull request from that branch into `default_branch`, or create one. PR creation fails → **failed** with the repository-setting hint. |

## Corrections pull request

- **Branch**: `speckit-sync/status-corrections`.
- **Title**: `Status corrections (Spec Kit sync)`. The commit inside it keeps the message
  `Update spec Status (Spec Kit sync)`.
- **Body**: the results table.
- **Limit**: at most one is open. Later runs force-push the branch and edit the body.

## Workflow unit (Prepare)

| Field | Meaning | Rules |
|---|---|---|
| `workflow` | Bundle key of the workflow, e.g. `speckit-sync.yml` | Regular `.yml`/`.yaml` file with a portable name |
| `folder` | Bundle key prefix `<stem>/`, e.g. `speckit-sync/` | Optional; only regular files with portable names; no nested folders or links (FR-034) |
| `files` | The workflow, every bundled folder file, and every manifest path in the folder | Sorted; reported one entry each |
| `blocker` | First file (sorted) deciding `skipped-modified` or `skipped-untracked` | When set, no file of the unit is written (FR-033) |

State per run: **decided** → **blocked** (nothing written; files reported with the blocker) or
**written** (each file published atomically; an interruption leaves it partly written until the
next run completes it). Details: [contracts/prepare-workflow-units.md](contracts/prepare-workflow-units.md).

## Companion page

`speckit-sync/README.md` in the workflow folder; installed and upgraded with the unit. Required
content: [contracts/sync-github-workflow.md](contracts/sync-github-workflow.md#companion-page-speckit-syncreadmemd).

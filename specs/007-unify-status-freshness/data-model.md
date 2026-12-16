# Data Model: Unified Status Updates and Artifact Freshness

## Designated lifecycle status

The status value lives in the unique canonical `**Status**: <value>` field of the spec's
header metadata, before its first content section. Body text, headings and code examples are
not metadata. Only `Draft`, `Ready`, and `Completed` are valid targets and recognized current
values for the writer. Preserve the existing failure, ambiguity, invalid-value and matching-value
guards. Successful transitions follow the table in [FR-002](spec.md#functional-requirements).

For comparison, omit only the bytes of that field's value from the spec digest, preserving
prefix, suffix whitespace, line endings, and every other byte. Value recognition for writes
is separate from projection: a uniquely located canonical field is still metadata when a
manual value is unrecognized. If no unambiguous canonical field exists, hash the full spec
without masking anything; never ignore an apparent Status field in body text.

## Generation receipt

The receipt is built in the native agent's context for one attempt and is not persisted.
The pre-hook sets `attempt_id` and `operation`; native setup resolves the feature before input
measurement. A before/after pair alone is insufficient.

| Field | Rule |
|---|---|
| `attempt_id` | A new Factory-generated ID from the matching pre-hook; not an upstream run ID. A resumed or restarted attempt gets a new ID. |
| `feature_key` | Identity derived from the canonical feature directory returned by this attempt's native setup. Bind it before the input read and require it to match the after-hook target. |
| `operation` | `plan` or `tasks`; determines the only permitted output path, `plan.md` or `tasks.md`. |
| `consumed_inputs` | Tracked input IDs and fingerprints from the same buffers delivered to and used by native generation, including confirmed absence of optional inputs. Use the designated Status projection for the spec. Missing required reads, unmeasured rereads used in generation, or incomplete delivery make the receipt invalid. |
| `expected_output_sha256` | SHA-256 from the exact complete output buffer presented to the normal authoring save, computed before that save. Never derive it from a later read of the saved path. |
| `save_confirmation` | A record of the observed successful final write, with `attempt_id`, canonical `output_path`, and `output_sha256` for the submitted buffer. Bind these to the current tool call and its successful result; a template seed, bare completion message, or result from another write is not a confirmation. |

Validate that the measurement and save result belong to the same attempt and feature, that the
native command completed successfully, and that measured inputs and expected output agree
with current disk fingerprints. An input read as B and restored to A fails that comparison even
if A was on disk at the start and end. If any evidence is missing, ambiguous, or mismatched,
publish no record. These checks rely on the current agent using the measured buffers; they do
not claim cryptographic proof of what an agent reasoned about or of activity outside that context.

## Artifact baseline

Each selected feature has independent records for `plan.md` and `tasks.md`. Store each in
an extension-owned JSON file under `.specify/factory/freshness/<feature-key>/` (a key derived
from the canonical resolved feature directory). Persist no source content or user arguments.

| Field | Rule |
|---|---|
| `version` | Required schema and fingerprint projection version; unsupported means unknown. |
| `artifact` | `plan.md` or `tasks.md`; must match the record's expected artifact. |
| `inputs` | Map of stable relative input IDs to SHA-256 digests or explicit `missing` for optional inputs, taken from verified `consumed_inputs`. |
| `output_sha256` | Verified `expected_output_sha256`, matching the completed artifact's exact bytes on disk. |

- Plan tracks `spec.md` (required) and the project constitution (when present).
- Tasks tracks the same inputs plus `plan.md` (required) and optional `research.md`,
  `data-model.md`, `quickstart.md`, and files under `contracts/`. Compare contract paths
  and fingerprints in stable order, detecting additions and removals. Do not follow links
  outside resolved inputs or claim freshness when required inputs cannot be read.
- The records describe tracked file inputs, not the contents of an agent prompt, its
  environment, or semantic consistency. Freshness of one artifact does not decide the other.
- Validate the current output identity and recheck tracked inputs before writing evidence.
  Update only the matching record with an atomic replacement. A known concurrent mutation
  or write failure leaves the prior baseline intact and emits a diagnostic.

## Freshness result

Evaluate separately for each artifact, without creating, changing, or touching any file.

| State | Derivation |
|---|---|
| `missing` | The output does not exist. |
| `unknown` | The output exists (or availability cannot be verified), but matching valid evidence or readable required inputs are unavailable. Include a reason. This includes an independently edited output whose current digest no longer matches the record. |
| `stale` | A valid record still identifies the existing output, and at least one tracked input is known to differ. |
| `fresh` | A valid record identifies the existing output, and all tracked input fingerprints match. |

Once the output is bound to valid evidence, a verified input difference establishes `stale`
even if another input cannot be checked. With no verified difference, an unreadable input
prevents `fresh`. Do not treat a read error as absence. A successful report may contain
`unknown` or `missing`; failure to resolve a target feature is a report error, not a
synthesized two-artifact result. Neither stale nor unknown is a new condition for lifecycle
transitions or permission to regenerate.

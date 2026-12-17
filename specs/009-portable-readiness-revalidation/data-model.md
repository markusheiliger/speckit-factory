# Data Model: Portable Freshness and Readiness Revalidation

## Spec index

| Entity | Fields and invariants |
|---|---|
| Project scope | The initialized project root plus default `specs/` and optional additional directory roots from `.specify/factory/spec-locations.json`. No feature selection or branch input. |
| Discovery issue | A `location` identifies an uninspected root or subtree by its portable project-relative path. Such paths bound unresolved identity and absence checks and do not erase results from successfully scanned locations. |
| Spec identity | Project-relative feature directory, `/` separators, canonical Unicode NFC, original letter case. Use the actual discovered path for reads and writes. Compare identities exactly but detect distinct candidates with the same case-folded canonical name as a portability collision. |
| Spec snapshot | Identity, file path, exact bytes, canonical Status outcome, declared dependency identities or parse issue. Distinguish complete discovery, confirmed absence, ambiguity, and unreadable or incomplete inventory. |
| Dependency | One directed edge to a full directory ID. Optional explicit `Depends on` header metadata; no declaration means no dependencies. Repeated identical edges are collapsed. A declaration that cannot be parsed is inconclusive, not absent. |

Normalize configuration and references as documented in the [command contract](contracts/status-revalidation.md).
Deduplicate overlapping discoveries of the same physical entry. Do not follow symlinks/junctions
in the scan or trust paths outside the initialized project; report rejected discoveries.
Record malformed, inaccessible, or unrecognized spec metadata rather than treating it as Draft.
If a discovered spec cannot be read or its Status cannot be verified, leave it unchanged
and record a run issue rather than a candidate outcome. Such an issue makes the run
incomplete regardless of the number of identified Ready candidates.
Invalid project or scope configuration prevents discovery and writes. With valid configuration,
retain coverage gaps for configured roots that are missing, unavailable, or rejected by
path safety checks, and for subtrees that cannot be inspected. Match a gap against the
referenced directory using the same canonical and collision rules as identity lookup.
A target that might be hidden by that gap, including a possible conflicting identity, is
unverified. A reference with no candidate in completely inspected scope is missing. An
unrelated successfully read candidate can still receive an independent result.

## Freshness baseline

The path is `.specify/factory/freshness-v2/<feature-key>/<operation>.json`, where `feature-key`
is the lowercase hexadecimal SHA-256 of the UTF-8 spec identity and `operation` is `plan` or
`tasks`. Verify the stored identity matches the path lookup. V2 coexists with the old
`.specify/factory/freshness/` location; ignore rules for v1 do not cover v2.

| Field | Validation |
|---|---|
| `version` | Integer `2`. |
| `feature` | Canonical project-relative spec directory. |
| `artifact` | `plan.md` or `tasks.md`, matching the operation. |
| `inputs` | Existing v1 input identifiers and required/optional membership rules; values are lowercase SHA-256 strings or the existing `missing` sentinel for optional entries. Contract paths use portable spellings, and membership is fingerprinted from a sorted list; reject path collisions. |
| `output_sha256` | Lowercase SHA-256 of the saved artifact under the v2 fingerprint rule. |

For tracked UTF-8 text without NUL bytes, normalize only CRLF to LF before fingerprinting;
keep BOMs, trailing whitespace, lone CR, and final newlines significant. For other file
contents, use raw bytes without normalization. Strip only the recognized Status value from
spec bytes with the existing parser before fingerprinting. File I/O and delivery of measured
authoring buffers still use original bytes, not a rewritten file. The final-save receipt
continues to require the same invocation/feature/operation, and its digest uses the same v2
fingerprint rule, so a save that differs from the measured buffer only by CRLF line endings is
accepted while any other difference is rejected. Compute
portable evidence from the verified snapshot; no idle, reporting, or revalidation path
publishes records.

Report `missing` when the required output is confirmed absent, `unknown` when the output or
evidence cannot be verified (including an output no longer matching its recorded save), `stale`
when a matching saved output has a confirmed change to a tracked input, and `fresh` only when
all tracked inputs and the output are verified. Preserve independent plan and tasks judgments
and known changed-input IDs. Classify operational problems separately inside the helper so
revalidation can distinguish an error from ordinary missing or unverified evidence without
parsing diagnostic prose.

## Legacy migration

V1 uses the old normalized absolute path key, does not store a spec ID, and records raw
fingerprints. Look up only the record bound to the current checkout by the existing v1 key
algorithm. Match every fingerprint, optional input, and contract membership. For a tracked
text file, raw live bytes are tried first; the all-LF or all-CRLF form may prove equivalence
only by reproducing the exact v1 digest. Never manufacture a baseline from current content
without that proof. Validate the candidate again at publication; use the existing guarded
atomic replacement with no prior destination and never replace an existing v2 record during
migration. Existing valid v2 wins; invalid v2 is an explicit conflict. Do not remove v1.
Unbound v1 entries are reported in aggregate without attaching them to a guessed feature.

## Readiness decision

### Task inventory

| Field | Validation |
|---|---|
| `entries` | Actual nonempty `- [ ]`, `- [x]`, or `- [X]` task list items in top-level Markdown and nested lists. Do not count rows in backtick or tilde fences, HTML comments, or blockquotes. A `T` identifier is not required. |
| `verified` | True only if the task list can be read as UTF-8 text without NUL bytes and its literal regions can be reliably delimited. An unreadable list or unterminated literal region cannot establish a zero-open count. Artifact absence is handled separately by freshness. |

Use the same inventory for revalidation and the existing lifecycle branches that count tasks.
Ready still requires an unchecked task when the caller uses a task count; Completed still
requires at least one task and none unchecked. Converge keeps its verified append rule.

### Outcome rules

| Finding | Rule |
|---|---|
| Definite local blocker | Required plan/tasks is stale or missing, or a verified task inventory has no unchecked entries. |
| Definite dependency blocker | A required target is missing, ambiguous, cyclic, Draft, or confirmed changed to Draft in this run. Check declared edges through Ready and Completed nodes. |
| Inconclusive | Evidence is unknown, the declaration or relevant metadata is unverified, or an applicable Ready prerequisite is itself inconclusive. An inconclusive dependency is not a pass. |
| Operational error | A relevant discovery/read/validation/write operation failed. Preserve the affected Status unless an independent violation is confirmed and the guarded write succeeds. |

Revalidation applies only to initial Ready candidates. Evaluate local evidence and graph
structure independently, confirm independently definite blockers first, and propagate along
the graph after each confirmed Draft. Stop when no further changes can be confirmed. A failed
write is not a Draft; otherwise-valid Ready dependents are inconclusive. Report retained Ready
only after all applicable checks pass, and preserve non-Ready specs. A successfully demoted
spec can still carry diagnostics for independently observed uncertainty.

For a Ready-setting hook, keep its existing eligibility requirements and use the same
structural and recorded dependency gate before writing. A definite dependency violation
blocks promotion or demotes an already-Ready target; an inconclusive gate leaves Status
alone. The hook does not perform project-wide freshness revalidation or change other specs.

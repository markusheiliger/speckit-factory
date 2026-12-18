# Data Model: Unified Spec Status Evaluation

The names below are canonical design citations for tasks, not new wire keys. Existing
Plan and Tasks evidence remains readable without schema changes.

| Canonical field (`Entity.field`) | Type and validation |
|---|---|
| `Spec.Portable feature identity` | Project-relative directory identity within Factory discovery scope. |
| `Spec.Status` | Exactly one recorded value: `Draft`, `Ready`, or `Completed`. Missing, unreadable, or ambiguous values do not pass P1. |
| `Task inventory.verifiable` | Boolean; whether the inventory could be read and counted reliably. |
| `Task inventory.checked` | Non-negative integer count when verifiable; ignore fenced code, HTML comments, and quotations. |
| `Task inventory.unchecked` | Non-negative integer count when verifiable; same excluded regions as `Task inventory.checked`. |
| `Generation baseline.version` | Supported integer evidence format version; retain the existing legacy reader. |
| `Generation baseline.feature identity` | Portable identity matching the spec for portable records; legacy association follows existing readers. |
| `Generation baseline.operation` | `plan` or `tasks`, corresponding to the saved output artifact. |
| `Generation baseline.saved output fingerprint` | Fingerprint of the verified saved `plan.md` or `tasks.md` output. |
| `Generation baseline.consumed input fingerprints` | Map of required inputs and tracked optional inputs for R2 or R4, using the existing baseline format, including its missing-input markers. |
| `Analyze record.version` | Supported integer Analyze evidence format version. |
| `Analyze record.feature identity` | Portable identity matching the analyzed spec. |
| `Analyze record.operation` | Exactly `analyze`. |
| `Analyze record.consumed fingerprints` | Map containing fingerprints for the consumed `spec.md`, `plan.md`, and `tasks.md`. |
| `Analyze record.critical` | Verified non-negative integer finding count; zero is required for R6 to pass. |
| `Analyze record.high` | Verified non-negative integer finding count; zero is required for R6 to pass. |
| `Dependency edge.dependent identity` | Portable identity of the spec that declares the link. |
| `Dependency edge.prerequisite identity` | Portable identity resolved from the relative link target within discovery scope. A link that fails to resolve uniquely cannot satisfy R8. |
| `Evaluation result.identity` | Target or dependent identity; retain the requested ID for an unresolved target. |
| `Evaluation result.previous Status` | Verified Status before evaluation; unknown if it cannot be read or verified. |
| `Evaluation result.resulting Status` | Verified unchanged or confirmed new Status; unknown if not verifiable. Never report an intended write as confirmed. |
| `Evaluation result.role` | `target` or `dependent`; report a named target once, even if it is also a dependent. |
| `Evaluation result.outcome` | `unchanged`, `corrected`, or `inconclusive`; `corrected` requires a confirmed write. |
| `Evaluation result.reasons` | List of rule or guard identifiers with explanatory details and an actionable diagnostic when inconclusive. |

Plan, Tasks and Analyze records use `.specify/factory/freshness-v2/<feature-hash>/` as the
storage bucket. Keep the existing baseline readers. Missing, stale, or mismatched evidence
fails its rule; evidence that exists but cannot be read is inconclusive. An Analyze record
passes R6 only when fresh and both counts are zero.

For R2, R4, and R6, fingerprint `spec.md` with the Status value excluded when recording
or comparing evidence. The write guard still checks the recorded Status for concurrent edits.

The attempt receipt binds evidence to the consumed inputs. Failed commands do not update
records. A successful Graduate Analyze records the same evidence as standalone Analyze
without changing the captured phase result. Converge creates no evidence.

## State transitions

| Condition, checked in order | Result |
|---|---|
| Spec unreadable or Status not uniquely recognized (P1) | Inconclusive, no write |
| Verifiable nonempty inventory, all checked (P2) | Completed from any recorded Status |
| Ready or Completed, with verifiable checked and unchecked tasks (FR-004a) | Ready; skip R1–R9 |
| Otherwise, any definite failure in R1–R9, including missing required evidence (FR-015) | Draft |
| Otherwise, one or more unverifiable readiness rules (FR-007) | Inconclusive, no write |
| Otherwise, all R1–R9 pass | Ready |

An input change during evaluation prevents writing the affected spec. That change or an
unconfirmed Status write is inconclusive for that spec; report the cause without claiming
a correction. Keep and report earlier confirmed corrections to other specs (FR-012).

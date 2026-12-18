# Data Model: Development Status Skill

| Entity.field | Constraint |
|---|---|
| `Spec ID.value` | A project-relative path such as `specs/011-unified-status-evaluation`. A bare folder name or numeric prefix is expanded only when exactly one folder under `specs/` matches; otherwise it is passed unchanged. |
| `Invocation.spec IDs` | A nonempty, ordered list. Duplicates are removed, keeping the first occurrence. If empty, the skill shows usage and stops without running the evaluator. |
| `Evaluation result.feature` | The spec ID returned by the evaluator. |
| `Evaluation result.outcome` | `unchanged`, `corrected`, or `inconclusive`. `corrected` means the evaluator confirmed its write. |
| `Evaluation result.previous` | The Status recorded before evaluation. |
| `Evaluation result.status` | The Status after evaluation. For an `inconclusive` result it is the recorded Status, or `null` when the write failed or discovery failed (nothing was written). |
| `Evaluation result.role` | `target` for a named spec. `dependent` is presented as a dependent correction when `outcome` is `corrected`, or as an inconclusive dependent write otherwise. |
| `Evaluation result.reasons` | Rule IDs from the evaluator. Presented verbatim. |
| `Evaluation result.diagnostics` | Codes plus the evaluator's actionable text. Presented verbatim. |
| `Helper failure.message` | Present when the helper's top-level `status` is `error` or `skipped`. In that case no result is presented as a correction. |
| `Spec Kit configuration.installed` | `[]` in `.specify/extensions.yml`. It contains no `factory` value. |
| `Spec Kit configuration.settings` | Preserved byte-for-byte from the current file. |
| `Spec Kit configuration.hooks` | `{}`. No Factory hook registration remains. |

## Status outcomes without evidence

Factory evidence is never recorded in this repository. Status is evaluated as follows:

| Repository state | Resulting Status |
|---|---|
| Spec text unreadable, or not exactly one recognized Status | Inconclusive; the spec file is not written |
| Every task checked, with at least one task | `Completed` (P2) |
| Recorded `Ready` or `Completed`, with both checked and unchecked tasks | `Ready` (FR-004a) |
| Anything else, including a pre-implementation author-set `Ready` | `Draft`; missing evidence fails the readiness rules |

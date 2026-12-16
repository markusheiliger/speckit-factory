# Data Model: Spec Kit Upstream Reference

No persisted data model, migration, or state machine is introduced. These are the information
elements an agent uses to ground a claim, not a required output schema.

| Element | Information | Validation rule |
|---------|-------------|-----------------|
| Target revision | Explicit release, documented Factory compatibility baseline, or inspected commit for explicitly unreleased work | Use the applicable target, state what was checked, and label unreleased work. |
| Upstream evidence | Official documentation, source, or test location associated with a target revision | Cite the relevant official location; for version-sensitive claims, the citation must match the target revision. |
| Behavior claim | Conclusion and basis: supported upstream contract, observed upstream internals, or local Factory behavior | Do not present an implementation observation or a local result as a supported upstream contract. |
| Verification gap | Unavailable or inconclusive evidence, or a discrepancy between upstream evidence and local behavior | State what is unverified and attribute any local observations separately. |

A version-sensitive claim refers to a target revision and supporting evidence. If that evidence
is missing or insufficient, report the gap rather than a verified upstream conclusion.

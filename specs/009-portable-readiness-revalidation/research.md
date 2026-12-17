# Research: Portable Freshness and Readiness Revalidation

## R1. Separate portable evidence from the live authoring attempt

**Decision**: Store each v2 baseline by a hash of the exact project-relative feature directory
and store that directory in the record. Apply the same fingerprint rules for measurement,
publication, and evaluation. Normalize CRLF to LF for UTF-8 text and keep other content
significant. Remove only the existing canonical Status value from the spec fingerprint.
Keep the attempt binding and final-save proof local; canonicalizing persisted evidence
does not relax the receipt's attempt, feature, operation, or content checks. The save digest uses
the same fingerprint rule, because native authoring tools on Windows can save the measured buffer
with CRLF line endings (observed with Copilot CLI during implementation validation).

**Rationale**: Factory's [existing helper](../../src/factory/scripts/status.py) hashes a
checkout-specific absolute feature path and raw file bytes. Its attempt/receipt mechanism already
proves that evidence refers to what was used and saved. The persisted record is the only
thing that must move between machines. Use a new version-controlled sibling of the v1
directory, which is intentionally [ignored in Factory's development checkout](../../.gitignore).

**Alternatives considered**: Absolute paths and modification times fail on relocation; normalizing
all whitespace would hide meaningful edits; changing Git attributes would not solve existing
consumer checkout policy or non-Git use. A readiness receipt would duplicate existing evidence.

## R2. Convert evidence as part of Factory's supported upgrade

**Decision**: Make Factory's supported upgrade a single executable that delegates install to the
native CLI, verifies the installed package and the required Status command/hooks, and then
automatically converts provable v1 records. Use the same native release-URL and local development
installation routes already documented by Factory. For recovery from a migration-only failure,
verify the already-installed target and continue migration without force-reinstalling it.

**Rationale**: [Spec Kit v1.4.8 documents native force-add and update](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/cli.md#update-extensions).
Its documented [extension hooks](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#hook-events)
are Spec Kit command events and [runtime events](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#extension-runtime-events)
are coding-agent events, supported in different subsets by different integrations. Neither
documented extension contract offers an install-time migration callback. Factory's
[current upgrade instructions](../../README.md#upgrade-an-existing-factory-install) already call
for collision checks, a backup, preservation of priority, and verification beyond the exit code.
The Factory-managed procedure can retain those safeguards without altering the native installer.

**Observed behavior at v1.4.8**: The tagged
[directory installer registers commands and hooks](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3200-L3237)
and [archive installation delegates to it](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3457-L3464).
Native [add refreshes integration events](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/command_add.py#L310-L316);
[update reinstalls](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/_command_update_transaction.py#L578-L598)
and [refreshes event configuration](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/_command_update_transaction.py#L944-L949).
None of these inspected paths invokes a Factory migration. Distribute the entry point in
the target package for bootstrapping from an older install; no new native callback is assumed.

**Alternatives considered**: A `session_start` event would depend on the adapter and would not cover
headless upgrades. Migrating during bare status or revalidation would violate their write
boundaries. A separate manual migration command would not meet the accepted upgrade behavior.

## R3. Fail closed when legacy provenance cannot be established

**Decision**: Resolve v1 evidence only using the old checkout key for each in-scope feature.
Accept only a valid v1 record whose output digest, entire input digest map, and optional
membership match measured evidence. For text whose line endings differ, a candidate legacy
byte representation is usable only if it reproduces the stored raw hash; do not assume any
normalization retroactively. Derive v2 from those same verified buffers and publish it with the
existing guarded write. Keep legacy inputs and valid v2 records intact.

**Rationale**: An opaque v1 directory hash does not identify a feature in another checkout.
A full match shows the v2 transformation is applied to material already verified by v1.
Unmatched or malformed records cannot establish a v2 baseline; the diagnostic should direct
consumers to upgrade in the original checkout or rerun the normal verified authoring there
or in the new checkout. A new complete Plan/Tasks generation can publish evidence without
requiring successful migration.

**Alternatives considered**: Searching orphaned v1 entries for similar content could attach evidence
to the wrong spec; hashing current files alone would certify unverified artifacts; rewriting
or deleting v1 would remove recovery material without improving the result.

## R4. Use a deterministic project index and one dependency gate

**Decision**: Discover specs under `specs/` and an explicitly configured set of additional roots,
using the same index for dependencies and migration. Resolve full project-relative references
without branch, suffix, or prefix guessing. Honor exact names and reject portability collisions
instead of selecting a candidate by host case folding. Check transitive dependencies including
those declared by Completed specs. Evaluate local evidence independently; propagate only
confirmed Draft transitions but propagate uncertainty as well.

**Rationale**: [The Spec Kit v1.4.8 specify template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/specify.md#outline)
documents the default folder and an explicit per-feature override. The
[tagged PowerShell resolver](https://github.com/github/spec-kit/blob/v1.4.8/scripts/powershell/common.ps1)
shows one selected path via `SPECIFY_FEATURE_DIRECTORY` or `.specify/feature.json`; this is not
a discovery registry. Factory's explicit, tracked roots let a clean checkout discover the
same set without mutating unrelated `spec.md` files. The bare command can keep native
single-feature resolution.

**Alternatives considered**: Scanning the repository might include fixtures and archived material.
Assuming the active feature lists all custom locations is incorrect. Checking only direct
dependencies would miss a transitive Draft or cycle. Treating every failed read as missing
could cause an incorrect demotion.

## R5. Expose result data directly, not through agent prose

**Decision**: Make the Status helper's `revalidate` mode a documented installed-script interface.
Emit one versioned JSON object to stdout, separate actionable diagnostics, sorted portable IDs,
and stable exit behavior. The skill renders the same outcomes; it does not make lifecycle
decisions. Automation uses the direct runner, not the skill transcript.

**Rationale**: The [Spec Kit v1.4.8 workflow CLI](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/cli.md#run-a-workflow)
documents its own `--json` envelope for workflow *run state*, not Factory's domain result.
Workflow shell steps and external callers can capture the Factory result directly without
a new agent invocation, workflow requirement, or GitHub Actions dependency.

**Alternatives considered**: Workflow state is not the readiness result, parsing agent prose is
unstable, and a persisted readiness file would duplicate state and need its own invalidation.

## R6. Count implementation task rows, not examples (analysis U2)

**Decision**: For Status operations that inspect tasks, keep the existing checked/unchecked
list convention and count only actual task rows with a description, outside fenced code,
HTML comments, and quoted examples. Use one reader for the lifecycle checks and revalidation.
Treat an unreadable file or an unterminated literal region that could hide tasks as unverified
rather than claiming the task list has no remaining work. Preserve Converge's successful
append signal and the existing eligibility rules for other lifecycle operations.

**Rationale**: The [Spec Kit v1.4.8 tasks template](https://github.com/github/spec-kit/blob/v1.4.8/templates/tasks-template.md)
shows the canonical checklist rows and separately allows fenced usage examples. Factory's
[existing task reader](../../src/factory/scripts/status.py) matches raw checkbox lines and does
not distinguish those contexts. Example checkboxes should neither keep a spec Ready nor block
a valid Completed transition. Support ordinary custom task lists without requiring numeric IDs.

**Alternatives considered**: Filtering by `T`-prefixed IDs would still match native
examples and would reject compatible custom task lists. A separate parser only for revalidation
would allow lifecycle commands to disagree. Adding a full Markdown package is unnecessary for
the documented task-list convention.

## R7. Separate invalid scope from incomplete discovery (analysis U3)

**Decision**: Parse and validate the scope configuration before any readiness writes. An
invalid project or an unreadable, malformed, or invalid configuration is fatal. Once the
scope is valid, a configured root or discovered subtree that cannot be inspected is an
incomplete scan with a portable location diagnostic; a missing default `specs/` alone
still means empty default scope. Continue with independently established outcomes.
Use affected prefixes to distinguish a provably missing dependency from a dependency that
might be in the uninspected portion.

**Rationale**: A configuration failure leaves Factory without a trustworthy authorized scope.
An inaccessible path inside an otherwise valid scope is bounded uncertainty. Neither
condition can be treated as an empty successful scan, but only the former requires stopping
before all writes.

**Candidate identification**: Even if every directory was enumerated, an unreadable spec
or unverified Status could hide a Ready candidate. Return `incomplete` (exit 1) rather
than inferring a successful empty run from the candidate count. Retain independent results
so callers can distinguish confirmed work from the need to repair and retry.

**Alternatives considered**: Failing the whole run on one inaccessible configured root would
discard independent outcomes. Treating the failed subtree as empty could cause a false
dependency demotion.

## R8. Verify effective registration before conversion (analysis U1)

**Decision**: Before migration or resumption, verify the installed target, read the active
integration, check its actual generated Status invocation against the verified target, and
check the project's effective hook routes and the active core commands' hook handoffs.
Support validated Copilot skills and generic layouts; stop before conversion if readback
cannot establish the required registrations.

**Documented contract at v1.4.8**: [Extension info](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/cli.md#L98-L130)
reports extension metadata; [integration status](https://github.com/github/spec-kit/blob/v1.4.8/docs/integrations/cli.md#L302-L321)
identifies the default integration, not the current Factory invocation. The
[Copilot](https://github.com/github/spec-kit/blob/v1.4.8/docs/integrations/copilot.md#L20-L26)
and [generic](https://github.com/github/spec-kit/blob/v1.4.8/docs/integrations/generic.md#L27-L49)
guides document their output layouts; generic does not guarantee discovery by a host agent.
The [HookExecutor API](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L433-L469)
exposes hook readback and invocation formatting, not proof of dispatch.

**Observed behavior at v1.4.8**: [URL install cancellation](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/command_add.py#L108-L120)
can exit zero. [Skill registration](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L1648-L1719)
can skip individual outputs, and [hook registration happens separately](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3196-L3237).
The [hook reader](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L5972-L6019)
can normalize unreadable or malformed YAML to an empty configuration. Factory therefore
verifies its [expected routes](../../src/factory/extension.yml) against the actual project
configuration and inspects the generated core handoffs, following the pattern in the
[tagged Plan template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/plan.md#L27-L57).

**Alternatives considered**: Exit code and manifest checks alone can accept a partial upgrade.
File presence alone can accept a stale invocation. Running the skill through an agent is
not deterministic readback and can have side effects. An unsupported layout must not
be treated as verified simply because its installer reported success.

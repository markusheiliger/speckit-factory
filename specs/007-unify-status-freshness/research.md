# Research: Unified Status Updates and Artifact Freshness

Upstream verification used the Factory compatibility baseline **Spec Kit v1.4.8**.

## 1. One supported command, with the caller supplying context

**Decision**: Declare `speckit.factory.status` in the Factory manifest. Retarget all existing
status hooks, and supply explicit event and outcome context from the current invocation. The
Copilot chat entry point is `/speckit-factory-status`, which reports freshness when called
outside a hook with no arguments.

**Rationale**: The [documented command and hook format](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/developing.md#2-create-extensionyml-manifest)
permits this namespace and lets multiple hooks name one command. The implementation of
[HookExecutor](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L6488-L6511)
returns invocation information for the agent; it does not supply a documented native execution
ID, consumed-input snapshot, or structured success payload. In Factory, the existing
[manifest](../../src/factory/extension.yml) and [Graduate finalizer](../../src/factory/commands/graduate.md)
already rely on the current invocation context. Preserve that boundary and keep Graduate's
captured phase output a single JSON object.

**Alternatives considered**: Four public aliases would retain the interface the spec retires.
Deriving the status from filenames, timestamps, or task existence would lose the distinction
between successful authoring, standalone analysis, Graduate's intermediate and final outcomes,
successful implementation, and convergence.

## 2. Establish a per-artifact baseline around verified generation

**Decision**: Use the same `status` skill at `before_plan`/`after_plan` and
`before_tasks`/`after_tasks`. The pre-hook establishes an attempt identity; bind it to the
feature once native setup returns its directory. In that attempt, the private helper hashes the input
buffers it delivers for generation and the exact final output buffer submitted before the
normal authoring save. Carry those measurements and the successful native save result into
the after-hook. Compare the actually consumed input fingerprints and the pre-save output
digest to current disk bytes before recording a baseline.

**Rationale**: The released [Plan template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/plan.md#L25-L95)
and [Tasks template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/tasks.md#L26-L117)
place hooks around agent-mediated authoring and direct the agent to invoke mandatory hooks
in the same session. Both run the pre-hook before setup resolves the feature. They do not
supply a transaction or verified I/O receipt. The
[extension hook API](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L743-L755)
describes invocation metadata. The native
[PowerShell Plan setup](https://github.com/github/spec-kit/blob/v1.4.8/scripts/powershell/setup-plan.ps1)
can create a plan template before any design is generated; existence alone proves nothing.
The [Tasks input list](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/tasks.md#L61-L83)
requires spec and plan and calls out optional design inputs. We found no freshness contract
in the released [prerequisite script](https://github.com/github/spec-kit/blob/v1.4.8/scripts/powershell/check-prerequisites.ps1)
or [Analyze command](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L63-L110):
the former validates prerequisites, the latter checks semantic consistency. Neither binds an
output to historical input bytes. The buffer convention is Factory-owned and depends on a
cooperative authoring agent. It needs no edits to native templates or save operations. The
agent must use the delivered tracked inputs, including for delegates that read tracked content,
and retain the result of saving that buffer. If the environment cannot do that, continue
without producing evidence. A new or resumed attempt cannot inherit an old receipt. Runtime
[tool events](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L793-L818)
are integration-dependent notifications, not a portable byte-accurate receipt.

**Alternatives considered**: Neither post-hook-only nor paired start/end snapshots can show
which input was consumed. For example, an author could load B and produce output from B while
A is on disk at both endpoints. A digest of the ambient output at completion could also bind
an unrelated write. Keeping measured buffers and comparing them at completion avoids these
inferences. Timestamps cannot distinguish Status edits from requirements changes. Patching
core, replacing the native writer, or reimplementing Plan or Tasks is unnecessary. Missing
evidence leaves matching prior records usable; an existing artifact with no verifiable record
reports unknown.

## 3. Compare exact inputs without touching artifacts

**Decision**: Use SHA-256 over the tracked bytes, with a versioned projection only for
`spec.md`. Omit the captured value of its designated Status field, not the whole field or
any mention of Status in the body. Have reporting compare current inputs and output to a local
per-artifact baseline, using read-only feature lookup. Do not mask changes to other files.

**Rationale**: Factory's [existing writer](../../src/factory/scripts/status.py) already matches
and replaces a Status value at byte granularity, preserves line endings and whitespace, and
declines unsafe edits. Share the locator, narrow it to the designated header field, keep write
guards, and preserve the original bytes beyond the value. A local baseline can include
uncommitted source without changing the user artifacts and is independent of Status values.
[PowerShell `-PathsOnly`](https://github.com/github/spec-kit/blob/v1.4.8/scripts/powershell/check-prerequisites.ps1)
uses no-persist feature resolution in v1.4.8. Verify the equivalent installed script for
each supported platform before using it in report mode. Python 3.11+ is consistent with the
[released CLI's Python baseline](https://github.com/github/spec-kit/blob/v1.4.8/pyproject.toml).

**Alternatives considered**: A semantic diff adds ambiguous formatting rules and might ignore
content changes the spec does not exempt. Embedding the evidence in plan or tasks, or setting
the files' times, changes the very outputs the feature must leave alone. A stale report should
not regenerate artifacts, and an unverifiable report should not guess based on file dates.

## 4. Safely move existing installs and document limits

**Decision**: Remove the four Factory registrations and document the new entry point. Use the
existing verified upgrade/reinstall procedure; inspect registrations and generated skills after
the upgrade. Start without evidence for pre-existing artifacts unless they have a compatible,
verifiable Factory record; do not bulk rewrite or retroactively bless them.

**Rationale**: The v1.4.8 source for [force-add](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L2665-L2683)
and [registered command cleanup](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3650-L3699)
shows that the prior installation is removed and recorded outputs are eligible for cleanup.
That is not a promise to remove untracked copies or to preserve customizations. Factory's
[upgrade checklist](../../README.md#upgrade-an-existing-factory-install) already requires
checking ownership and backups. Verify the actual installed hooks and skills instead of relying
on the return code alone. No release or generated skill is changed by planning this feature.

**Alternatives considered**: Deleting generated folders indiscriminately could erase
user-owned content; retaining legacy registrations would preserve the behavior the spec
explicitly removes.

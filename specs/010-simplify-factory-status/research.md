# Research: Simplify Factory Status

## Extension command and hook integration

**Decision**: Keep `speckit.factory.status` registered once and retain the existing
Factory hook registrations and workflow callbacks. Separate the direct user path
from the verified hook path in the command instructions. Use the existing injected
helper and private structured inputs; do not treat free-text arguments as hook context.

**Rationale**: Spec Kit v1.4.8 documents
[hooks targeting registered commands](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#L708-L755)
and [argument and script placeholders](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/developing.md#L399-L405).
Its tagged [native Plan template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/plan.md)
requires agent dispatch, and its [registration source](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L6190-L6210)
records hook command metadata, not authenticated invocation origin. Factory's
[manifest](../../src/factory/extension.yml) and [Status command](../../src/factory/commands/status.md)
own the event/outcome mapping and evidence handoff. Use the actual calling context,
not the hook marker or command string by itself. This is a supported-use boundary,
not a local process authorization or sandbox boundary.

**Alternatives considered**: Separate public commands would bring back multiple
user-facing modes; patching native templates or expecting a new Spec Kit hook API
would introduce unnecessary compatibility risk.

## Selection and identity

**Decision**: Use native paths-only prerequisite resolution for bare Status and
009's index for the exact explicit relative IDs and dependency lookup. Explicit
arguments bypass native feature selection and never persist or change it.

**Rationale**: The tagged
[PowerShell paths-only implementation](https://github.com/github/spec-kit/blob/v1.4.8/scripts/powershell/check-prerequisites.ps1#L65-L93)
and [Bash counterpart](https://github.com/github/spec-kit/blob/v1.4.8/scripts/bash/check-prerequisites.sh)
expose the resolved `FEATURE_DIR` without validating the artifact. The native
helpers, not Factory, own the selection precedence; Factory still has to verify
the resolved target. Configured discovery, collision detection and canonical
IDs are [Factory behavior](../009-portable-readiness-revalidation/contracts/status-revalidation.md#discovery-and-dependency-declaration).

**Alternatives considered**: Reimplementing branch/pointer resolution risks drift;
guessing short IDs or collecting all Ready specs makes the write scope unpredictable.

## Targeted decisions and writes

**Decision**: Refactor [Factory's Status helper](../../src/factory/scripts/status.py)
around the explicit target set and reuse its 009 index, local readiness evaluator,
dependency evaluation, reason classification, and guarded Status replacement.
Apply the spec's separate policies for named and unnamed Ready prerequisites.

**Rationale**: The existing scan enumerates all Ready specs, tracks successful
demotions, and runs guards before replacing `spec.md`. Keeping those decision
primitives preserves portable evidence, uncertainty semantics, and lifecycle
dependency behavior. A confirmed unnamed blocker needs its own verified evidence,
not a synthetic Draft state. Guard only the observations relevant to each correction
so a failure unrelated to that decision does not invalidate independent targets.

**Alternatives considered**: Filtering the output of an all-project run would
still write unnamed specs. A parallel evaluator or new evidence format would
duplicate 009 without adding a capability this feature needs.

## Compatibility and rollout

**Decision**: Retire the public runner, versioned result and exit-code contract,
and old public modes. Document migration in the live READMEs. Preserve the upgrade
command and installed-rendering verification.

**Rationale**: These are intentional compatibility breaks, not aliases.
Existing `status.py` consumers in the test suite must migrate to the private
validation adapter or supported skill boundary as appropriate. The
[Factory upgrade verifier](../../src/factory/scripts/upgrade.py) checks generated
Status content against the target package, including a helper invocation anchor.
Preserve that protection. The official v1.4.8
[extension installation contract](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/cli.md#install-an-extension)
describes installation; Factory owns the evidence upgrade and readback behavior.

**Alternatives considered**: Keeping compatibility aliases or a replacement
public structured runner would contradict the clarified scope. Removing upgrade
verification or evidence migration would break a separate, still-supported feature.

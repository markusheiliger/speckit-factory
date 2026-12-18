# Declare dependencies between specs

Back to the [help overview](../README.md).

When one spec builds on another, declare the dependency so the dependent spec becomes `Ready`
only when its dependencies are in order.

## Declare a dependency

Add a Markdown bullet list to the spec header. Link targets are relative to the declaring spec
folder and point to a feature folder or its `spec.md`:

```markdown
**Depends on**:

- [Prepare workflows](../008-prepare-workflows/spec.md)
```

This replaces the former JSON dependency arrays.

## Keep specs outside `specs/`

If some features live in other folders, list those roots in the version-controlled
`.specify/factory/spec-locations.json`:

```json
{"additional_roots": ["product/features"]}
```

## How dependencies affect Status

Missing, ambiguous, cyclic, `Draft` or otherwise unverified dependencies keep a spec from becoming
`Ready` when the readiness rules run; see
[how Status is decided](track-spec-status.md#how-status-is-decided). A malformed declaration is
reported only in that readiness check, not when task completion already determines the Status.

The [Status command](../commands/status.md) checks dependencies you didn't name without changing
them, and re-evaluates specs that depend on a spec it corrected.

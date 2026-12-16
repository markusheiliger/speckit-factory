# Research: Spec Kit Upstream Reference

## Use the repository's agent instruction entry point

**Decision**: Add a root `AGENTS.md` and link to it from the development guide.

**Rationale**: [GitHub's repository instruction documentation](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions#creating-custom-instructions)
documents `AGENTS.md` discovery and nearest-file precedence. This repository has no root agent
instructions or nested `AGENTS.md` files at planning time. The root file keeps this guidance
separate from the packaged extension.

**Alternatives considered**: A README-only link does not establish automatic agent discovery.
Copilot-specific or path-scoped instructions would narrow the audience or require the right file
context. A new research skill would require explicit invocation and offer no benefit for this
small set of instructions.

## Ground behavior claims in versioned upstream evidence

**Decision**: Start from the [official repository](https://github.com/github/spec-kit). For
version-sensitive claims, check the explicitly targeted release or the compatibility baseline
in the [root README](../../README.md); for explicitly unreleased work, cite the upstream
commit inspected. Prefer official documentation for supported behavior and fall back to source
or tests at the same revision for internals. Separate Factory observations and unverified claims
from upstream evidence.

**Rationale**: Factory's [manifest](../../src/factory/extension.yml) and root README agree on
1.4.8. The baseline needs no second copy in agent instructions. Version matters: the
[v1.4.7 expression implementation](https://github.com/github/spec-kit/blob/v1.4.7/src/specify_cli/workflows/expressions/operators.py#L12-L43)
and [v1.4.8 regression test](https://github.com/github/spec-kit/blob/v1.4.8/tests/specify_cli/workflows/expressions/test_operators.py#L20-L33)
give different results for comparing string `"0"` with `false`.

**Alternatives considered**: Defaulting to `main` can conflate unreleased behavior with
supported releases. A copied upstream reference or a local Git submodule would add drift or
maintenance. Treating Factory's local behavior as an upstream guarantee would misstate the
evidence when they differ.

## Validate by observing fresh agent responses

**Decision**: Run fresh-session exercises with prompts that omit the upstream URL and expected
answers. Compare responses against the spec and source fixtures in the quickstart.

**Rationale**: A link check shows a link exists, not that an agent uses the right revision or
reports uncertainty. The public fixtures cover extension registration, workflow gates,
artifact lookup, and a release-specific behavioral difference without changing the workspace.

**Alternatives considered**: Static review alone misses agent behavior. An automated agent
evaluation harness is unnecessary for this documentation-only feature.

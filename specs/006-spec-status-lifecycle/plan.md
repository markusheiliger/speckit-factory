# Implementation Plan: Spec Status Lifecycle

**Branch**: `main` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification in `specs/006-spec-status-lifecycle/spec.md`

## Summary

Implement lifecycle transitions once in the distributable Factory extension under `src/factory/`.
Register mandatory after-command hooks in `extension.yml`; hook commands make the contextual
decision and call one byte-preserving Python helper. Use the same extension in the development
checkout via `specify extension add --dev <repo-root>\src\factory` and in independent consumer
projects. Do not copy lifecycle code into `.specify/`, tests, a preset, or a consumer-specific
implementation.

Standalone analysis uses the no-critical-findings threshold. When analysis runs inside Graduate,
status becomes/remains Draft when high or critical findings block readiness; a clean intermediate
analysis does not promote the status. After Graduate completes, its command passes the final
readiness result to the same status-analysis instruction and helper: successful `ready` plus open
tasks sets Ready, successful not-ready sets Draft, and failed/unknown runs leave status unchanged.
If a hook cannot reliably determine whether analysis is standalone or part of Graduate, it must
leave the status unchanged and explain why.

## Technical Context

**Language/Version**: Markdown extension command instructions; Python 3 standard library for
the shared status helper and unit tests.

**Primary Dependencies**: Spec Kit >=1.4.8; Copilot skills integration; `specify` CLI; Python 3.
No new runtime package dependencies. Spec Kit's `--dev` install copies extension files into its
managed project install; it is not a live link to `src/factory/`.

**Storage**: Existing feature `spec.md` and `tasks.md`; no status database or history.

**Testing**: `python -m unittest discover -s tests` for helper and manifest contracts. Exercise a
disposable feature using a local development install in this repository and the same extension
source in a separate consumer. Compare spec bytes around each hook. Exercise standalone and
Graduate analysis separately, including high-only findings.

Keep lifecycle hook assertions in `tests/test_status_hooks.py`. Update only the expected full
command list in `tests/test_extension.py` as each set of lifecycle commands is registered. Its
existing assertion checks the entire Factory command roster, not just lifecycle hook targets.

**Target Platform**: Windows, macOS and Linux supported by Spec Kit and Python 3.

**Project Type**: Packaged, cross-platform Spec Kit extension; development checkout also consumes
its own local extension installation.

**Performance Goals**: Status update completes in the after-command operation without noticeable
delay; no measurable service-level target is necessary for a local file write.

**Constraints**:

- The only lifecycle implementation is shipped from `src/factory/`. Do not modify Spec Kit core
  or add an independent preset.
- Use only mandatory hooks available at the declared `>=1.4.8` baseline.
- Spec Kit surfaces mandatory hooks as agent commands; it does not itself execute them or provide
  structured prior-command results. Success depends on the configured agent executing the hook.
- Graduate invokes native Spec Kit commands through a workflow and requires structured JSON
  output. Intermediate status hooks must not alter captured output. Graduate's command applies
  status from its final workflow result after successful completion. Real headless-agent execution
  must verify the interaction, since fixture workflow tests alone cannot.
- Use the command's resolved feature path and visible outcome; never infer a path from the branch
  name or repository layout.
- Preserve existing user files and settings during local dev installation. Treat generated Factory
  skill directories and install state as local development output, not a second source of truth.
  Refresh the managed copy after changing `src/factory/`; do not assume `--dev` tracks live edits.
- If outcome, path, invocation mode or readiness decision is ambiguous, do not write the spec.

**Scale/Scope**: One status writer, four outcome-specific Factory command instructions, seven
after-command registrations, structural and unit tests, local self-host validation, an isolated
consumer validation, and contributor documentation.

## Constitution Check

| Principle | Planning gate |
|---|---|
| I. Spec-Driven Development | Each transition and validation case maps to the clarified requirements and scenarios. |
| II. Extension Over Modification | Register supported hooks and commands in Factory's manifest; do not patch Spec Kit or its templates. |
| III. Reuse Before Reinvention | Use one distributable extension and one status writer in both environments; a preset or duplicate dev implementation is unnecessary. |
| IV. Deterministic and Recoverable Execution | Keep file parsing/writing deterministic and idempotent; fail closed on missing evidence and explain skipped updates. |
| V. Portability and Isolation | Keep runtime resources in `src/factory/`; use the standard library and explicit paths. Local self-host state must not become a consumer dependency. |
| VI. Quality by Design | Test state transitions, malformed inputs, failure paths, hook wiring, high-only Graduate behavior, byte preservation, and both installation contexts. |
| VII. Compatibility and Versioning | Declare the `>=1.4.8` baseline and verify every event and manifest target at that baseline. |
| VIII. Simplicity and Maintainability | Shared status mutation and the same manifest serve self-host and consumer use; keep only distinct decision instructions. |

**Pre-research result**: Pass; the supported lifecycle event set, agent-mediated execution
semantics, local development installation and preset capabilities were checked against Spec Kit
v1.4.8. **Post-design result**: Pass with implementation-time self-host and consumer gates.
Nested Graduate hook execution and JSON compatibility remain real-agent validation requirements;
an omitted mandatory hook is incomplete validation, not a passing transition. No constitution
exception is planned.

## Project Structure

### Documentation (this feature)

```text
specs/006-spec-status-lifecycle/
  spec.md
  plan.md
  research.md
  data-model.md
  contracts/hook-contract.md
  quickstart.md
  tasks.md
```

### Runtime and validation

```text
src/factory/
  extension.yml
  commands/
    status-draft.md
    status-analyze.md
    status-implement.md
    status-converge.md
    graduate.md                 # Extend to finalize status after a completed workflow
  workflows/graduate.yml        # Existing workflow; no status logic duplicated here
  scripts/status.py
tests/
  test_status.py
  test_status_hooks.py
  test_extension.py                # Update existing full command-list expectation only
docs/README.md                     # Development and validation guidance
src/factory/README.md              # Consumer lifecycle documentation
.gitignore                         # Ignore generated local Factory skill copies
```

**Structure Decision**: The Factory manifest, hook instructions and sole status writer live in
`src/factory/`. Unit and manifest tests live in the development repository. For self-host
validation, install the completed source locally, verify the managed copy and hooks, then run a
disposable feature through them. Reinstall safely after source changes; `--dev` copies rather than
live-links its source. Use a separate consumer initialized with Spec Kit and install the same
extension source there. Ignore only the generated Factory skill directories in this checkout so
they cannot become a second source of truth; never package `.specify/` or generated skills.
Graduate's nested command invocations must be checked with a compatible real agent for hook
execution and preservation of exact JSON results. Its completed outcome is applied after workflow
success through the same status-analysis command and helper; an intermediate hook cannot promote
the status. Structural fixture tests do not prove this behavior.

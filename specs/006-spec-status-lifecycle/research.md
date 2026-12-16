# Research: Spec Status Lifecycle

## Use supported Spec Kit after-command extension hooks

**Decision**: Declare mandatory `after_<command>` hooks in the extension manifest for
`specify`, `clarify`, `plan`, `tasks`, `analyze`, `implement`, and `converge`. Map hook events to
Factory command templates. Use only lifecycle event names documented by the minimum supported
Spec Kit version.

**Rationale**: Spec Kit v1.4.8 documents the required events and extension manifest shape in its
[extension API hook configuration](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#hook-configuration)
and [extension development guide](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/developing.md#hooks).
The repository's [`src/factory/extension.yml`](../../src/factory/extension.yml) already registers
a mandatory `before_specify` hook, so this uses the established extension mechanism and does not
patch native Spec Kit.

**Alternatives considered**: Editing Spec Kit command templates would violate the extension-only
constitution. A standalone polling process would add dependencies, race with agent work, and
cannot know semantic analysis or convergence results.

## Treat hook invocation as agent-mediated, not a native callback

**Decision**: Each mandatory after-hook points to a Factory instruction that reads the successful
command's result from the agent conversation, determines whether its status preconditions are
met, then invokes the shared helper with the resolved spec path and target status. If the event
result, feature path, invocation mode or decision is unclear, the instruction reports that no
update was made. Standalone analysis uses the critical threshold. Analysis inside Graduate uses
Graduate's stricter high-and-critical readiness outcome.

**Rationale**: In v1.4.8, the [extension overview](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/overview.md#extension-hooks)
describes mandatory hooks as automatic commands surfaced to the agent. The [Analyze template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/analyze.md#L227-L253)
and [Plan template](https://github.com/github/spec-kit/blob/v1.4.8/templates/commands/plan.md#L79-L95)
instruct the agent to execute them. The
[HookExecutor API](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#hookexecutor)
formats their invocation but does not execute the command; the native command templates instruct
the agent to emit `EXECUTE_COMMAND`, invoke it and wait. They do not pass a structured prior-command
result object to the hook. This meets the user's supported-hook
constraint while making the dependency on agent compliance explicit. The command context must
identify whether Analyze is standalone or part of Graduate; when it does not, fail closed rather
than apply the standalone threshold to a Graduate run.

**Alternatives considered**: Claiming that Spec Kit runs hook scripts automatically or supplies
the previous command's machine-readable result is unsupported by the inspected API.

## Use the same extension in the development checkout and consumers

**Decision**: Keep runtime instructions, hook registrations and status mutation exclusively in
`src/factory/`. For self-host validation, install this source into the Factory development
checkout with the supported local development install command and verify the resulting hooks.
Install the same source into a separate initialized consumer for independent validation. Treat
generated skill copies and install configuration as local generated state, not as additional
maintained implementations. No separate preset or development-only status writer is introduced.

**Rationale**: The repository constitution defines `src/factory/` as the sole distributable
runtime source, and the
[CLI](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/command_add.py#L124-L147)
and [installer](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3210-L3237)
support `--dev <path>` in the same project. The installer copies the extension
([copy operation](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3094-L3099));
the installed copy is not a live link to `src/factory/`. After source edits, reinstall or refresh
the managed copy before validating. One source exercises the same manifest and commands in both
environments.

**Alternatives considered**: Duplicating hook instructions under `.specify/` or maintaining a
dev-only status script would drift from the consumer implementation. A preset can compose or
replace templates but does not provide an after-command lifecycle callback; it adds a second
distribution/configuration mechanism without addressing hook execution.

## Presets do not replace lifecycle hooks

**Decision**: Use Factory extension hooks, not a Spec Kit preset, to observe lifecycle command
outcomes and apply status transitions.

**Rationale**: The v1.4.8
[preset API](https://github.com/github/spec-kit/blob/v1.4.8/docs/presets/api.md) defines template
and command composition operations such as `append`, `prepend`, `wrap`, and `replace-section`.
The [extension API hook configuration](https://github.com/github/spec-kit/blob/v1.4.8/docs/extensions/api.md#hook-configuration)
defines lifecycle events. The [preset overview](https://github.com/github/spec-kit/blob/v1.4.8/docs/presets/overview.md#L80-L95)
describes composition and overrides, while the [workflow overview](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/overview.md#L1-L6)
describes chaining commands and control flow. Workflows can orchestrate a defined sequence, but
do not replace hooks for status updates after commands run independently. A preset or workflow is
not an automatic per-command status event handler.

**Alternatives considered**: Preset-based command-template overrides would couple status behavior
to template resolution and duplicate or replace upstream command guidance.

## Share status parsing and byte-preserving updates

**Decision**: Implement one standard-library Python helper used by every hook instruction.
Require an explicit target state and active spec path. Recognize exactly one canonical
`**Status**: Draft|Ready|Completed` line; update only its state token. Refuse missing, duplicate,
or unrecognized Status lines and report why.

**Rationale**: A shared helper provides one exact parser and writer across seven lifecycle events.
Reading and replacing the matched bytes preserves the rest of the spec, including its original
line endings. Requiring explicit inputs avoids relying on the repository's development-only
feature pointer or on uncertain Git branch naming in consumer projects.

**Alternatives considered**: Rewriting the whole Markdown file through a text serializer can
normalize line endings or formatting. Guessing the active feature from the branch can select
the wrong spec when directory and branch names differ.

## Map outcomes to hook events

**Decision**: Group hooks into four command templates: reset to Draft after specify/clarify/plan/
tasks; evaluate the prior analysis, invocation mode and open task list after analyze; mark
Completed only after a successful implementation with no open tasks; mark Ready after convergence
only when its report confirms tasks were appended. During Graduate, `after_analyze` sets Draft
when findings block readiness and never promotes an intermediate result. After the Graduate
workflow completes, extend its command instructions to pass the final outcome to the same
status-analysis command and helper. Implement all byte mutation through the shared helper.

**Rationale**: This reflects FR-003/FR-004 while keeping command instructions distinct where the
outcome depends on different prior command results. The native hooks documented in v1.4.8 include
all seven corresponding `after_*` events, including `after_converge`. Graduate's high-severity
remediation rule must prevent any intermediate high-only Analyze result from setting Ready.
Spec Kit exposes no native `after_graduate` event for Factory's custom Graduate command, so its
successful completion must apply the final status through Factory command instructions, not a
new core hook.

**Alternatives considered**: Marking Ready immediately after task generation contradicts the
feature's clarified definition: tasks command offers analysis and implementation handoffs but
does not itself recommend implementation.

## Validate self-hosting and nested Graduate execution

**Decision**: In addition to isolated tests of the helper and manifest, validate hook execution
after a disposable lifecycle run in the development checkout installed from `src/factory/` and
in a separate consumer installed from the same source. Exercise standalone high-only analysis
and Graduate high-only and ready outcomes independently. Verify the Graduate command applies
status only from its completed workflow result. If the compatible agent omits a mandatory hook,
or nested workflow execution does not surface it, record end-to-end validation as incomplete; do
not claim the status transition succeeded. Graduate captures each native command's output as
workflow JSON, so intermediate hooks must not append prose or otherwise corrupt captured output.

**Rationale**: Graduate dispatches native commands through the Copilot integration; its
[workflow command step](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/workflows/step/command/__init__.py#L34-L40)
and [Copilot dispatch](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/integrations/copilot/__init__.py#L490-L508)
therefore use installed skills whose templates can contain the mandatory hook instructions.
Factory's workflow test harness replaces those commands with fixtures, so it proves workflow
control flow only—not hook execution or output compatibility. Structural manifest tests also
cannot prove the configured agent runs hooks in either environment or that Graduate context is
correctly distinguished. These observable dependencies require real-agent consumer validation.

**Alternatives considered**: Treating hook declarations or helper unit tests as proof of
end-to-end behavior would not validate self-hosting or agent-mediated execution.

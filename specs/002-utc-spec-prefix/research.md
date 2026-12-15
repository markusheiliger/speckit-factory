# Research: UTC Spec Directory Prefixes

All findings were checked against the locally installed Spec Kit CLI 1.4.8.

## R1. Registering a mandatory `before_specify` hook

- **Decision**: Declare `hooks.before_specify` in `extension.yml` with
  `command: speckit.speckit-factory.timestamp` and `optional: false`.
- **Rationale**: `ExtensionManager.register_hooks` copies manifest hooks into the consumer's
  `.specify/extensions.yml` with `enabled: true`; the native specify command executes
  `optional: false` hooks automatically before its outline. The bundled git extension uses the
  same shape for its `before_specify` branch hook.
- **Alternatives considered**: An optional hook was rejected because the spec requires automatic
  execution (FR-001). A preset overriding the specify command was rejected because it would
  duplicate and modify native behavior (Principles II and III).

## R2. Locating the file that supplies the specify command

- **Decision**: Run `specify artifact info speckit.specify --kind command --json`. If the active
  stack entry has a `sourcePath`, use it. Otherwise read `.specify/integration.json` for the
  default integration and pick the entry in `.specify/integrations/<integration>.manifest.json`
  that belongs to `speckit.specify` (a `speckit-specify/SKILL.md` skill folder or a
  `speckit.specify.*` command file). If neither yields an existing file, fail.
- **Rationale**: For active preset and extension layers, Spec Kit itself reports the materialized
  agent file as `sourcePath`. The core layer reports `null`; the integration manifest is Spec
  Kit's own record of the files it installed for that agent. Both are Spec Kit-owned sources,
  satisfying the clarification without hard-coded agent paths.
- **Alternatives considered**: Per-agent path tables (rejected by clarification 1); the CLI's
  bundled `core_pack/commands/specify.md` (it is not the host project's skill file and ignores
  the installed integration's rendering).

## R3. Running the helper on every platform

- **Decision**: Ship one Python standard-library script and reference it only as the `py`
  variant in the command's `scripts` frontmatter.
- **Rationale**: `IntegrationBase.select_script_variant` falls back to `py` when the configured
  `sh`/`ps` variant is missing, and `build_python_invocation` prefixes Spec Kit's resolved
  interpreter. `scripts/` paths are rewritten to `.specify/extensions/speckit-factory/scripts/`,
  and install copies the whole extension directory.
- **Alternatives considered**: Paired `sh` and `ps` scripts double the maintained logic
  (Principle VIII). Letting the agent compute the timestamp is non-deterministic and prone to
  using local time, which is the bug being fixed (Principle IV).

## R4. Handing the directory to the native specify command

- **Decision**: The hook reports `SPECIFY_FEATURE_DIRECTORY=<path>` as its result in the same agent
  session. The native command's resolution step 1 accepts an explicitly provided value "via
  environment variable, argument, or configuration" and uses it as-is.
- **Rationale**: Hooks run inside the agent conversation; environment changes in a hook's shell
  do not persist to later steps. Reporting a named result is the convention the git hook uses for
  `BRANCH_NAME`. Writing `.specify/feature.json` is ruled out by FR-005.
- **Risk**: Whether every agent treats the hook result as explicitly provided is confirmed in the
  consumer-project run (quickstart scenario 1).

## R5. Deciding when to act and building the name

- **Decision**: The helper reports raw facts (`feature_numbering`, `branch_numbering`, the
  environment's `SPECIFY_FEATURE_DIRECTORY`, the UTC timestamp, the skill path). The command
  instructs the agent to read the resolved skill, apply its own numbering precedence and
  explicit-directory rule, and, only for timestamp mode, build the directory exactly as the skill
  describes with the UTC timestamp as the prefix and the short name derived as the skill
  describes.
- **Rationale**: Keeping precedence and construction in the native skill satisfies FR-003 and the
  deprecated-setting edge case without copying rules.
- **Alternatives considered**: Encoding precedence in the helper would duplicate native rules and
  drift when Spec Kit changes them.

## R6. Timestamp format and clock

- **Decision**: `datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")`, captured once per run.
- **Rationale**: Matches the native `YYYYMMDD-HHMMSS` format (clarification 2) and is independent of
  the machine's time zone. Tests inject a fixed instant and time zone.

# Contract: `speckit.speckit-factory.timestamp` command

**Registration**: `provides.commands` entry `speckit.speckit-factory.timestamp`
(`commands/timestamp.md`) and `hooks.before_specify` with `optional: false`.

**Invocation**: Automatically by the native specify command before its outline; manual invocation
behaves the same.

**Inputs**

- The user's feature description and any explicitly provided `SPECIFY_FEATURE_DIRECTORY`
  (argument or environment) in the current session.
- Helper result from `{SCRIPT}` (see [timestamp-helper.md](timestamp-helper.md)).

**Behavior**

1. Run the helper once. On `status: error`, report the message and stop with outcome `error` only
   if a UTC override would be needed; otherwise report `skip`.
2. Read the file at `specify_skill_path`. It is the only authority for numbering precedence, the
   explicit-directory rule, short-name generation and directory construction. Do not restate
   those rules.
3. If a directory was provided explicitly, or the effective mode is not timestamp, report `skip`.
4. Otherwise construct the directory exactly as the skill describes, using `utc_timestamp` as the
   timestamp prefix, and report `set`.
5. Never create directories or files, write `.specify/feature.json`, or change branches.

**Output** (last lines of the response)

```text
TIMESTAMP_OUTCOME=set|skip|error
SPECIFY_FEATURE_DIRECTORY=<path>        # only when set
```

On `set`, the native specify command uses the value as an explicitly provided directory.

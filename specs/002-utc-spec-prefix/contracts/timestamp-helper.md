# Contract: `scripts/timestamp.py` helper

**Invocation**: `{SCRIPT}` from the command's `scripts.py` frontmatter, run from the project root.
Takes no arguments. Reads the environment, `.specify/init-options.json`, `.specify/integration.json`,
`.specify/integrations/*.manifest.json` and the output of
`specify artifact info speckit.specify --kind command --json`.

**Output**: One JSON object on stdout with the fields listed in
[data-model.md](../data-model.md#helper-result-produced). Exit code `0` for `ok`, `1` for `error`.

**Resolution order for `specify_skill_path`**

1. Active stack entry `sourcePath` from `specify artifact info` (source `artifact`).
2. The default integration's manifest entry for `speckit.specify` (source `integration-manifest`).
3. Otherwise `status: error` naming what was missing (CLI unavailable, unparsable output, no
   default integration, no matching manifest entry, or a path that does not exist).

**Guarantees**

- `utc_timestamp` uses UTC regardless of the machine's time zone and matches `^\d{8}-\d{6}$`.
- Writes nothing and has no side effects.
- `init-options.json` missing or unreadable yields null settings, not an error.

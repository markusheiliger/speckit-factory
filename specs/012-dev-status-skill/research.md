# Research: Development Status Skill

Spec Kit claims below were checked at release **v1.4.8**, the repository baseline in
`.specify/init-options.json`.

## R1. How the skill invokes the evaluator

**Decision**: Run `src/factory/scripts/status.py evaluate` from the repository root and pass
`{"spec_ids":[...]}` as one JSON object on standard input. Accept only the helper's JSON output.

**Rationale**:
- `evaluate` mode calls only `evaluate_status`
  (`src/factory/scripts/status.py`, `_run_mode`).
- It uses the current directory as the project root and requires `.specify/`.
- `_requested_identities` accepts exactly one of `spec_ids` (a nonempty list of
  project-relative IDs, with duplicates removed) or an absolute `feature_dir`. Explicit IDs keep
  the skill independent of the saved feature selection (FR-003, FR-006).
- The only write reachable from `evaluate` is `_guarded_status`, which replaces the Status value
  and confirms the change by reading it back.
- Evidence publication (`publish_baseline`, `publish_analysis`) and `migrate_legacy` are reachable
  only from `complete` and migration, which the skill never invokes (FR-005).
- The helper prints `{"status":"ok","specs":[...]}` and exits with code 0. An unresolved or
  unreadable target is still a per-spec `inconclusive` result. A helper failure prints
  `{"status":"error"|"skipped","message":...}` and exits with code 1 (FR-007).

**Alternatives considered**:
- Pass `feature_dir`: rejected, because it encourages deriving the target from the saved
  selection.
- Call the public `/speckit-factory-status` command: rejected, because that requires installing
  Factory, which the constitution prohibits.
- Copy the helper: rejected by the constitution and by Principle VIII's single implementation.

## R2. Interpreter selection

**Decision**: Use the Python 3 interpreter that runs the test suite: `python` on Windows and
`python3` on Linux and macOS. Before evaluating, confirm that it reports Python 3. If not, report
the failure and stop.

**Rationale**:
- On the Windows development machine, `python3` resolves to an unusable Microsoft Store alias,
  as observed during the spec 011 validation.
- Ubuntu (WSL) provides `python3`. The helper uses only the standard library.

**Alternatives considered**:
- A wrapper script: rejected as unnecessary extra code.
- The `py -3` launcher: not available on Linux.

## R3. Spec ID input

**Decision**: Pass exact project-relative IDs (`specs/<folder>`) unchanged. Expand a bare folder
name or numeric prefix to `specs/<folder>` only when exactly one folder in `specs/` matches.
Pass any other shorthand through unchanged, so the evaluator reports that ID as `inconclusive`
while the other named specs are still evaluated (spec Edge Cases). Never consult
`.specify/feature.json`, the branch, or the open editor.

**Rationale**:
- Maintainers naturally type `011`, and the expansion is deterministic and local.
- Unresolved input stays per-ID, matching the spec's edge case.

**Alternatives considered**:
- Pass shorthand through unchanged: the evaluator would report every shorthand as
  `spec_not_indexed`, making the common case useless.
- Stop the whole run on ambiguous shorthand: this contradicts the per-ID inconclusive edge case.
## R4. Removing stale Factory configuration

**Decision**: Edit `.specify/extensions.yml` directly to Spec Kit's normalized empty state:
`installed: []`, the unchanged `settings` block, and `hooks: {}`. Do not run
`specify extension remove factory`.

**Rationale**:
- In Spec Kit v1.4.8, `ExtensionManager.remove` returns `False` when the local registry does not
  list the extension
  ([`extensions/__init__.py#L3647`](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L3647)),
  and the removal command reports the extension as not installed
  ([`_commands.py#L359`](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/_commands.py#L359)).
  This checkout has no `.specify/extensions/` directory, so that registry is absent.
- The native result of unregistering an extension removes its ID from `installed` and filters its
  entries from every hook event
  ([`unregister_hooks`, #L6234](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L6234)).
- `get_project_config` treats `installed: []`, `settings.auto_execute_hooks: true`, and
  `hooks: {}` as the normalized default
  ([#L5972](https://github.com/github/spec-kit/blob/v1.4.8/src/specify_cli/extensions/__init__.py#L5972)).
  The direct edit therefore produces the same state that native unregistration would.

**Alternatives considered**:
- Delete the file: Spec Kit treats a missing file as the same default, but that discards the
  explicit `settings` block. Keeping the file is the smaller change.
- Reinstall Factory and then remove it: prohibited by the constitution.

## R5. Triggering after Implement and Converge

**Decision**: Document in `AGENTS.md` that, after Implement or Converge completes for a spec, the
agent invokes the skill with exactly that spec's ID and reports the result.

**Rationale**:
- The constitution forbids registering Factory hooks.
- Spec Kit hooks are registered through extension manifests; a repository skill cannot register
  them without becoming an extension.
- `AGENTS.md` is the repository's agent guidance.

**Alternatives considered**:
- A local extension that registers hooks: prohibited and heavier.
- Editing the generated `speckit-implement` and `speckit-converge` skills: Spec Kit overwrites them
  on upgrade.

## R6. Skill location and name

**Decision**: Use `.github/skills/dev-spec-status/SKILL.md`, with frontmatter `name:
"dev-spec-status"` and a `description` field, matching the format of the generated `speckit-*`
skills. Do not use the `speckit-` or `speckit-factory-` prefixes (FR-001).

**Rationale**:
- `.github/skills/` is tracked and already holds the repository's agent skills.
- `.gitignore` excludes only `speckit-factory-*/`, so this folder will be committed.
- The folder is outside `src/factory/` and is never packaged.

**Unverified**: Spec Kit v1.4.8 upgrades are expected to rewrite only the `speckit-*` skills they
generate and leave other folders alone. Upstream code that confirms this was not checked. The
quickstart includes a check after any Spec Kit upgrade.

## R7. Validation approach

**Decision**:
- Add one structural test module, `tests/test_dev_status_skill.py`. It verifies the skill's name and
  invocation boundary, a Factory-free `.specify/extensions.yml`, and the `AGENTS.md` section.
- Validate behavior by running the skill on this repository (quickstart).

**Rationale**:
- Evaluator behavior is already covered by spec 011's tests.
- These checks guard the governance boundary against regressions. Running the skill here is
  permitted by the constitution's Status evaluation exception and is not Factory validation.

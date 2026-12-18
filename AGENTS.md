# Spec Kit Factory agent guidance

When a recommendation or change depends on how Spec Kit itself works (for example, extension
registration, workflow execution, or artifact resolution), consult the
[official Spec Kit repository](https://github.com/github/spec-kit). Use Factory's own files to
verify Factory-specific behavior.

- Cite the relevant official documentation. If it does not answer the question, cite the upstream
  source or test that does. Distinguish a documented extension contract from an observed
  implementation detail, and both from Factory-specific behavior.
- For version-sensitive claims, use the task's target Spec Kit release or, if none is specified,
  the compatibility baseline in the [Factory help](docs/README.md#prerequisites). Cite evidence at the release tag
  and name the release checked. For explicitly unreleased work, cite the exact upstream commit
  and label the result unreleased; do not infer released behavior from the default branch.
- If upstream evidence is inaccessible, inconclusive, or conflicts with local observations, say
  what could not be verified and report local observations separately. Do not present them as
  confirmed upstream behavior.

## Spec Status evaluation

The development-only `dev-spec-status` skill (`.github/skills/dev-spec-status/SKILL.md`) keeps
the `Status` of this repository's specs current. It runs Factory's evaluator from source
(`src/factory/scripts/status.py evaluate`) and only evaluates: it records no Factory evidence,
installs nothing, and never changes the saved feature selection.

- **Triggered by hooks**: `.specify/extensions.yml` registers the skill as a mandatory,
  repository-local hook (extension ID `dev`) on every lifecycle event of the nine Spec Kit
  commands. No extension is installed for it. When a command runs the hook, pass the spec that
  command resolved (its `FEATURE_DIR` or explicit target) as the skill's argument; the skill
  evaluates exactly that spec and prefixes the result with the event. Events with no spec in
  scope (`before_specify`, `before_constitution`, `after_constitution`) are skipped with one
  `skipped` line and no evaluation. A hook failure is reported once and never stops or fails the
  command.
- **On demand**: name one or more spec IDs, for example
  `dev-spec-status specs/011-unified-status-evaluation 010`. Without spec IDs, outside a hook, the
  skill shows its usage and stops; it never guesses a target from the saved feature selection,
  the branch, or the open file. It presents one result per spec (`unchanged`, `corrected` with
  previous and resulting Status, or `inconclusive` with diagnostics), followed by any labeled
  dependent results.
- **Status progression**: without evidence, evaluation can confirm only `Completed` (every task
  checked) and `Ready` (a `Ready` or `Completed` spec with both checked and unchecked tasks). So
  specs move `Draft` → `Completed`, with `Ready` only through FR-004a, for example after Converge
  appends tasks to a Completed spec. Because the hooks also run on pre-implementation events, an
  author-set pre-implementation `Ready` is demoted to `Draft`.
- **Scope**: this follows constitution v2.4.0: its repository-local hooks rule and the bounded
  exception for Status evaluation (Development Workflow and Quality Gates). It is not a validation
  of Factory. This repository registers no Factory hooks, and all other Factory capabilities stay
  prohibited here.

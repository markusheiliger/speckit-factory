# Spec Kit Factory agent guidance

When a recommendation or change depends on how Spec Kit itself works (for example, extension
registration, workflow execution, or artifact resolution), consult the
[official Spec Kit repository](https://github.com/github/spec-kit). Use Factory's own files to
verify Factory-specific behavior.

- Cite the relevant official documentation. If it does not answer the question, cite the upstream
  source or test that does. Distinguish a documented extension contract from an observed
  implementation detail, and both from Factory-specific behavior.
- For version-sensitive claims, use the task's target Spec Kit release or, if none is specified,
  the compatibility baseline in the [Factory README](README.md). Cite evidence at the release tag
  and name the release checked. For explicitly unreleased work, cite the exact upstream commit
  and label the result unreleased; do not infer released behavior from the default branch.
- If upstream evidence is inaccessible, inconclusive, or conflicts with local observations, say
  what could not be verified and report local observations separately. Do not present them as
  confirmed upstream behavior.

## Spec Status evaluation

Use the development-only `dev-spec-status` skill (`.github/skills/dev-spec-status/SKILL.md`) to
keep the `Status` of this repository's specs current. It runs Factory's evaluator from source
(`src/factory/scripts/status.py evaluate`) and only evaluates: it records no Factory evidence,
installs nothing, and never changes the saved feature selection.

- **Invocation**: name one or more spec IDs, for example
  `dev-spec-status specs/011-unified-status-evaluation 010`. Without spec IDs the skill shows its
  usage and stops; it never guesses a target. It presents one result per spec (`unchanged`,
  `corrected` with previous and resulting Status, or `inconclusive` with diagnostics), followed by
  any labeled dependent results.
- **After implementation work**: when `/speckit-implement` or `/speckit-converge` finishes for a
  spec, run the skill with exactly that spec's ID and report the result. Run it on demand at any
  other time.
- **What it can confirm**: without evidence, evaluation can confirm only `Completed` (every task
  checked) and `Ready` (a `Ready` or `Completed` spec with both checked and unchecked tasks, for
  example after Converge appends tasks to a Completed spec). `Ready` before implementation starts
  stays author-set: evaluating such a spec demotes it to `Draft`, so evaluate it before
  implementation only when that demotion is intended.
- **Scope**: this is the constitution's bounded exception for Status evaluation (constitution
  v2.3.0, Development Workflow and Quality Gates). It is not a validation of Factory. This
  repository registers no Factory hooks, and all other Factory capabilities stay prohibited here.

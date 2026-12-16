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

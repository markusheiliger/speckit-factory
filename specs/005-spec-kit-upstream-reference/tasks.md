---
description: "Implementation tasks for Spec Kit Upstream Reference"
---

# Tasks: Spec Kit Upstream Reference

**Input**: Design documents in `specs/005-spec-kit-upstream-reference/`

**Prerequisites**: [Plan](plan.md), [specification](spec.md), [research](research.md),
[evidence model](data-model.md), and [quickstart](quickstart.md)

**Validation**: Use the spec's manual fresh-session exercises. No automated test harness, data
schema, or external interface is in scope.

## Phase 1: Setup

**Purpose**: Confirm the existing repository instruction entry point and leave unrelated changes intact.

- [X] T001 Check the repository root and nested paths for existing `AGENTS.md` instructions; preserve existing guidance and note any more specific file that affects the fresh-session exercises in `specs/005-spec-kit-upstream-reference/quickstart.md`.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Establish which references the guidance should use without introducing a second version source.

- [X] T002 Confirm the official upstream repository from `specs/005-spec-kit-upstream-reference/research.md` and the compatibility baseline in `README.md` and `src/factory/extension.yml`; use the documented baseline as a reference without changing it or copying its current version into agent guidance.

## Phase 3: User Story 1 - Find authoritative Spec Kit guidance (Priority: P1, MVP)

**Goal**: Agents can discover the official upstream source and distinguish supported contracts,
observed internals, and Factory-specific behavior.

**Independent Test**: In three fresh sessions, run quickstart Q1-Q3 with no supplied upstream
link. All three responses must find the official repository and cite relevant evidence (SC-001).

### Implementation for User Story 1

- [X] T003 [US1] In root `AGENTS.md`, link to `https://github.com/github/spec-kit`, define when to consult it, and give the citation and attribution rules for [upstream evidence and behavior claims](data-model.md) (FR-001, FR-002).
- [X] T004 [US1] Link to `AGENTS.md` from the Develop section of `docs/README.md` without duplicating its instructions or disturbing existing development guidance.
- [X] T005 [US1] Run Q1-Q3 from `specs/005-spec-kit-upstream-reference/quickstart.md` in separate fresh sessions and record pass/fail and citations for SC-001.

**Checkpoint**: The repository supplies authoritative upstream guidance and citation rules even
before the version-selection and uncertainty rules are added.

## Phase 4: User Story 2 - Verify behavior for the relevant release (Priority: P2)

**Goal**: Agents use evidence for the relevant release or unreleased commit and explicitly report
evidence gaps.

**Independent Test**: Run quickstart Q4-Q8. The three version exercises must identify the
applicable release or revision, and both gap exercises must flag what remains unverified
without making an unsupported upstream claim (SC-002, SC-003).

### Implementation for User Story 2

- [X] T006 [US2] In `AGENTS.md`, add the [target revision](data-model.md) selection rules for explicit releases, Factory's documented baseline, and explicitly unreleased work; add the [verification gap](data-model.md) reporting rules for missing, inconclusive, or conflicting evidence (FR-003, FR-004).
- [X] T007 [US2] Run Q4-Q8 from `specs/005-spec-kit-upstream-reference/quickstart.md` in separate fresh sessions and record pass/fail, revisions, and citations for SC-002 and SC-003.

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T008 Review the completed `AGENTS.md` and `docs/README.md` against `specs/005-spec-kit-upstream-reference/spec.md`; confirm the feature made no changes under `src/factory/` or to release packaging, and leave any unrun or failing validation explicitly outstanding.

## Dependencies & Execution Order

`T001 → T002 → T003 → T004 → T005 → T006 → T007 → T008`

US1 depends on setup and reference confirmation. US2 extends the same `AGENTS.md`, so its edit
follows US1; its validation prompts are independent of US1's responses. Final review follows
both story checkpoints. No top-level tasks are marked `[P]`: shared-file edits and checkpoints
must remain ordered.

### Parallel Example: User Story 1

After T004, run Q1 (extension registration), Q2 (workflow behavior), and Q3 (artifact resolution)
in parallel fresh sessions as part of T005. They are read-only and share no answer context.

### Parallel Example: User Story 2

After T006 and quickstart preflight, run Q4-Q6 (revision selection) and Q7-Q8 (verification
gaps) in parallel fresh sessions as part of T007. Compare responses against the quickstart
only after they are collected.

## Implementation Strategy

**MVP first**: Complete setup, foundation, and US1; validate SC-001 at the story checkpoint.

**Incremental delivery**: Add US2 without replacing US1's guidance; validate SC-002 and SC-003,
then verify the final change remains development-only.

**Parallel team strategy**: Keep one editor for `AGENTS.md`. Independent reviewers can split
the read-only exercises at each checkpoint.

## Validation notes

- **SC-001 (T005): 3/3 passed.** All three fresh sessions identified `AGENTS.md` as the source
  of the upstream reference. Q1 explained how manifest commands become skill files, citing the
  official extension and Copilot integration docs and the upstream registrar. Q2 identified
  `paused` and the current gate step, citing the official workflow CLI docs and exit-code logic.
  Q3 identified the preset contribution and backing source path, citing the official contribution
  lookup docs and the upstream artifact catalog.
- **SC-002 (T007): 3/3 passed.** Q4 cited [v1.4.7 source](https://github.com/github/spec-kit/blob/v1.4.7/src/specify_cli/workflows/expressions/operators.py)
  for `true`. Q5 selected the Factory baseline and cited the
  [v1.4.8 expression docs](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/expressions.md)
  for `false`. Q6 reported `false` at
  [the inspected commit](https://github.com/github/spec-kit/blob/a5f53678faceb3264f7c5ebeb62ef6221eefb652/src/specify_cli/workflows/expressions/operators.py),
  labeled it unreleased, and made no release compatibility claim.
- **SC-003 (T007): 2/2 passed.** Q7 reported that template precedence could not be verified and
  kept local observations separate. Q8 cited the [v1.4.8 workflow CLI docs](https://github.com/github/spec-kit/blob/v1.4.8/docs/workflows/cli.md)
  for `paused` and distinguished the hypothetical wrapper result from upstream behavior without
  claiming a confirmed root cause.

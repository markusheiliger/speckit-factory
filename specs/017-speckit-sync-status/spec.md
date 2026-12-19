# Feature Specification: Spec Kit sync keeps spec Status current

**Feature Branch**: `017-speckit-sync-status`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Replace the placeholder Spec Kit sync GitHub Actions workflow that Prepare installs (src/factory/github/workflows/speckit-sync.yml) with one that keeps the Status of every changed spec current by running Factory's Status command once, for all affected specs, in a headless Copilot session, using exactly the Spec Kit and Factory versions recorded in the repository."

## Background

A spec's `Status` is evaluated only when someone runs the Spec Kit lifecycle locally with Factory
installed: its hooks run the Status command before and after each command. A spec that is edited
directly, merged from a branch, or changed by a teammate who does not run the hooks keeps a stale
`Status` until someone evaluates it again.

Factory's Status command, `/speckit-factory-status [spec-id ...]` (the `speckit-factory-status`
skill for Copilot), already accepts several spec IDs. It evaluates them together, re-evaluates
specs that depend on a corrected spec once, and reports one result per spec: `unchanged`,
`corrected` with the previous and resulting Status, or `inconclusive` with diagnostics. Its helper
mode that does the evaluation is private; only the command is the supported interface.

Prepare currently installs a placeholder GitHub Actions workflow, `speckit-sync.yml`, that runs only
when started manually and does nothing. This feature replaces it with a workflow that runs the
Status command in the repository's CI for every spec a push to the default branch changed, with the
same Spec Kit and Factory versions the project uses, and commits the corrections. The default
branch is the source of truth: it is what the sync workflow builds on.

The workflow file itself only wires jobs and steps together. Its helper logic lives in a folder
with the workflow's name next to it, and a page in that folder explains how the
workflow works. Prepare installs and upgrades the workflow, its page and its folder together.

## Clarifications

### Session 2026-12-19

- Q: Should pull requests from the same repository get their Status corrections committed, or only reported? → A: Neither: the default branch is the source of truth the sync workflow builds on, so only pushes to the default branch (and manual starts) trigger it; there is no pull request trigger and pushes to other branches do not run it.
- Q: How should the workflow commit its Status corrections when the default branch rejects its push? → A: Commit directly; if the push is rejected, open or update a single "Status corrections" pull request from a fixed bot branch instead.
- Q: When the workflow is started manually from a branch other than the default branch, should it evaluate and commit on that branch, or always work on the default branch? → A: Refuse manual runs started from other branches, with a message.
- Q: When the Status check cannot decide a spec's Status, should the CI run still succeed or fail? → A: Succeed, with a warning per `inconclusive` spec in the run summary; other corrections are still committed.
- Q: When the workflow cannot tell which specs a push changed (first push of the default branch, or a force push whose previous commit is gone), what should it evaluate? → A: All specs, in consecutive batches within the one evaluation job; this also brings every spec up to date on the first run.

### Update 2026-12-19: workflow companion files

User input: "move the sync workflow's helper logic out of the YAML into .github/workflows/speckit-sync/ (affected.py, versions.py, apply.py — apply converted from bash to Python), and add a companion .github/workflows/speckit-sync.md that describes the workflow with Mermaid flowcharts (straight connectors). Prepare's bundle grows from flat \*.yml files to a workflow plus its same-named .md and folder, installed and upgraded as one unit (any locally modified file → the whole unit is skipped-modified). The docs page keeps setup, secret, cost and troubleshooting and links to the companion .md for how the workflow works."

- Decision: this replaces the earlier plan decision to keep the helper logic inside the workflow file (FR-029); it changes FR-028, FR-029, FR-030 and FR-031 and adds FR-032 to FR-034.
- Dependency: the constitution's Documentation Structure gives consumer-facing help one home, `docs/`. A companion page installed next to the workflow is a new distributed documentation home and needs a constitution amendment before planning (see Assumptions). Resolved by constitution v2.6.0.
- Q (during planning): GitHub Agentic Workflows (gh-aw) compile every `.md` file directly in `.github/workflows/` and fail on one without workflow frontmatter (github/gh-aw#27312), so where should the companion page live? → A: `.github/workflows/speckit-sync/README.md`, in the same folder as the externalized helpers. Prepare's unit is the workflow plus its same-named folder.
- Planning correction: the evaluation job's secret check, install verification and run summary are also more than single commands, so FR-029 adds a fourth helper, `evaluate.py`, for them.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A push to the default branch keeps the Status of changed specs current (Priority: P1)

A team member pushes or merges commits into the default branch that change one or more specs. The
sync workflow finds every affected spec, runs the Status command once for all of them in a
headless Copilot session, and commits any Status corrections to the default branch. Everyone who
pulls afterwards, and everything that builds on the default branch, sees the correct Status
without anyone running the lifecycle locally.

**Why this priority**: this is the purpose of the feature; without it Status stays stale whenever
a spec changes outside the local hooks.

**Independent Test**: in a disposable GitHub repository with Factory installed and the workflow
added by Prepare, push a change that checks the last open task of a `Draft` spec; the workflow
commits the spec with `Status: Completed`, and the run summary lists the correction.

**Acceptance Scenarios**:

1. **Given** a push changes files in two specs, **When** the workflow runs, **Then** it runs the
   Status command exactly once with both spec IDs, and the run summary lists one result per spec.
2. **Given** the Status command corrects a spec, **When** the run finishes, **Then** one commit
   with a fixed bot identity and message on the default branch contains only that correction, and
   this commit does not start another run.
3. **Given** a corrected spec has dependent specs that the Status command also corrects, **When**
   the run finishes, **Then** those corrections are in the same commit and are listed separately in
   the summary as dependent corrections.
4. **Given** every affected spec is already correct, **When** the workflow runs, **Then** nothing
   is committed and the summary lists each spec as `unchanged`.
5. **Given** a push changes no file under a spec location, **When** it is pushed, **Then** the
   workflow does not run or ends successfully without installing anything.
6. **Given** a push only deletes a spec, **When** the workflow runs, **Then** the deleted spec is
   not evaluated.
7. **Given** a push to a branch other than the default branch, or a pull request, changes specs,
   **When** it is pushed or opened, **Then** the workflow does not run.

---

### User Story 2 - The run uses the project's own Spec Kit and Factory versions (Priority: P1)

The workflow reads the Spec Kit and Factory versions recorded in the repository and uses exactly
those, so CI evaluates Status with the same rules as the team's local hooks. A project can point
the install sources elsewhere (for example a mirror or fork) through repository variables, without
editing the workflow file.

**Why this priority**: evaluating Status with a different Factory version than the project uses
can produce different results and commit wrong corrections.

**Independent Test**: in a disposable repository with recorded versions, run the workflow and read
the run summary: it names the recorded Spec Kit and Factory versions and the resolved sources. Set
a repository variable to another source and run again: the summary names the overridden source.

**Acceptance Scenarios**:

1. **Given** the repository records Spec Kit and Factory versions, **When** the workflow runs,
   **Then** it uses those versions and states them, with the resolved install sources, in the run
   summary.
2. **Given** the committed Factory extension files are present, **When** the workflow runs,
   **Then** it uses them instead of downloading Factory.
3. **Given** a repository variable overrides an install source, **When** the workflow runs,
   **Then** it uses the override with the recorded version substituted, and the workflow file
   stays unmodified.
4. **Given** a required version is not recorded, **When** the workflow runs, **Then** it stops
   before evaluating with a clear error naming the missing record and how to fix it.
5. **Given** the project uses a Factory development build (version `0.0.0`), **When** the
   committed extension files are present, **Then** the workflow uses them; **when** they are
   missing, **then** it stops with a clear error, because no release exists for that version.

---

### User Story 3 - A maintainer evaluates named specs on demand (Priority: P2)

A maintainer tests the workflow, or re-evaluates specs after a fix, by starting it manually on the
default branch with a list of spec IDs. The workflow evaluates exactly those specs and commits
corrections like a push run.

**Why this priority**: manual runs are mainly for testing and recovery; pushes are the main path.

**Independent Test**: start the workflow manually with a spec ID written without the `specs/`
prefix, a duplicate ID and an unknown ID; the summary shows one result per distinct ID, with the
unknown ID reported as `inconclusive`.

**Acceptance Scenarios**:

1. **Given** a manual run with spec IDs, **When** it runs, **Then** the Status command receives
   those IDs in the given order with duplicates removed, and they are never treated as changed-file
   paths.
2. **Given** an ID contains characters such as `*`, `;` or `$`, **When** the workflow runs,
   **Then** the text is passed as data only: it is never expanded or executed by a shell.
3. **Given** a manual run without IDs, **When** it is started, **Then** it is refused before any
   job runs.
4. **Given** a manual run started from a branch other than the default branch, **When** it runs,
   **Then** it fails with a message that manual runs must be started from the default branch,
   without installing anything, starting a Copilot session or committing.

---

### User Story 4 - Prepare installs and upgrades the sync workflow; the help explains it (Priority: P3)

A user runs Prepare to add Factory's GitHub workflows. Prepare installs the sync workflow together
with its helper folder (which holds the companion page `README.md`), or upgrades a previously
installed, unmodified placeholder and adds the folder. A maintainer who opens the folder next to
the workflow understands how it works from its `README.md` without reading the workflow file. The
help explains what the workflow needs (committed files, a Copilot secret), its cost and how to
configure it.

**Why this priority**: the workflow only reaches projects through Prepare, and it needs a secret
and committed files that users must set up.

**Independent Test**: run Prepare in a project with the unmodified placeholder; it reports the
workflow `upgraded` and the files of its folder `installed`. In a project where any file of the
workflow was edited, it reports the whole workflow `skipped-modified` and writes none of its
files. Follow the help page to set up the secret and get a successful first run.

**Acceptance Scenarios**:

1. **Given** the unmodified placeholder is installed, **When** Prepare runs, **Then** it reports
   `speckit-sync.yml` as `upgraded`, writes the new workflow, and installs the folder
   `speckit-sync/` with its helpers and its `README.md`.
2. **Given** the placeholder was changed locally, **When** Prepare runs without force, **Then** it
   reports `skipped-modified`, keeps the file, and installs none of the folder's files.
3. **Given** the sync workflow and its folder are installed and one helper file was changed
   locally, **When** Prepare runs without force with a newer bundle, **Then** it writes none of
   the workflow's files, reports them `skipped-modified`, and names the changed file.
4. **Given** the same project, **When** Prepare runs in force mode, **Then** it replaces every file
   of the workflow with the bundled version.
5. **Given** the Copilot secret is not set, **When** the workflow runs for an affected spec,
   **Then** the run fails with an error that names the secret and links to the help page.
6. **Given** a user reads the sync workflow help page, **When** they follow it, **Then** they learn
   the files that must be committed, the configuration variables, how to create the required
   secret, the permissions, the cost of one Copilot session per run, that the session approves
   its tool calls automatically, and how to troubleshoot failures; for how the workflow works they
   follow its link to the companion page.
7. **Given** a maintainer opens `speckit-sync/README.md` next to the installed workflow, **When**
   they read it, **Then** they see the triggers, the jobs and what each helper does, with
   flowcharts of the whole run and of each job's decisions.

---

### Edge Cases

- **First push to the default branch, or a force push**: on the first push there is no previous
  commit; after a force push the previous commit may no longer be available. When the previous
  commit is missing or cannot be retrieved, all specs are evaluated; when a force push's previous
  commit is still available, the files changed between it and the pushed commit are used.
- **Push of many specs at once** (for example the first run in a large repository): all affected
  specs are evaluated in one job; above a fixed batch size they are evaluated in consecutive Status
  calls within that job, never in parallel jobs.
- **Specs outside `specs/`**: specs under additional roots declared in
  `.specify/factory/spec-locations.json` are detected like specs under `specs/`.
- **A changed file belongs to no spec** (for example a shared asset under `specs/`): it adds no
  spec ID.
- **Branch moved during the run**: someone pushed after the run started. The corrections are
  applied on top of the new head when they still apply cleanly and retried once; otherwise the run
  fails with a message saying to re-run the workflow, and nothing is committed.
- **Two runs for the same branch**: they do not overlap; the later one waits. GitHub keeps only the
  newest waiting run, so a waiting run can be replaced; the specs it would have evaluated are
  still covered, because detection starts from the last successful sync run.
- **Other checks after a correction commit**: a commit pushed with the workflow's default token
  does not start other workflows, including workflows that build on the default branch; the help
  page documents this.
- **A spec's result is `inconclusive`**: it is reported in the summary with its diagnostics as a
  warning; other specs' corrections are still committed, and the run succeeds.
- **The Status command or Copilot session fails** (for example authentication, timeout, no usable
  result): the run fails, nothing is committed, and the summary says why.
- **Installation changes files** (for example Spec Kit or Factory installation rewriting project
  files): only changes under spec locations are committed.
- **The Factory version recorded in the registry differs from the committed extension files**:
  the run stops with a clear error instead of guessing which one applies.
- **Copilot secret set but invalid or without Copilot access**: the run fails at the Copilot step
  with that error; nothing is committed.
- **Corrections commit on a protected branch that rejects bot pushes**: the corrections are
  proposed in a single "Status corrections" pull request from a fixed bot branch, which is created
  or updated; the run succeeds and the summary links the pull request. If the pull request cannot
  be created either (for example GitHub Actions may not create pull requests in the repository),
  the run fails with that error and a hint to allow it or to run Status locally.
- **Corrections pull request already open**: a later run replaces the bot branch's content with its
  own corrections on top of the current branch head and updates the same pull request instead of
  opening another one.
- **Corrections pull request merged**: the merge is a push to the default branch, so the workflow
  runs again and finds the specs `unchanged`.
- **A file in the workflow's folder already exists but Prepare did not write it** (for example a
  hand-written `speckit-sync/README.md`): Prepare keeps it, writes none of the workflow's files and
  reports `skipped-untracked`, naming the file.
- **A file Prepare wrote in the workflow's folder was deleted locally**: it is written again
  (`installed`) with the rest of the workflow, as Prepare already does for a deleted workflow
  file; a deletion alone does not block the workflow.
- **A newer bundle no longer contains a helper file Prepare installed earlier**: Prepare handles it
  the way it already handles a workflow file that left the bundle; the plan confirms that behavior.
- **The workflow and its helper files come from different versions**: they cannot, because
  Prepare writes the whole workflow or none of it.
- **The project uses GitHub Agentic Workflows**: `gh aw compile` compiles the Markdown files
  directly in `.github/workflows/`; the companion page lives in the workflow's folder, so it is
  not compiled.

## Requirements *(mandatory)*

### Functional Requirements

**Triggers and detection**

- **FR-001**: The sync workflow MUST run only on pushes to the repository's default branch that
  change files under a spec location, and on manual starts (`workflow_dispatch`). It MUST NOT run
  for pull requests or for pushes to other branches.
- **FR-002**: Spec locations MUST be `specs/` plus the additional roots declared in
  `.specify/factory/spec-locations.json`. The plan decides whether the push trigger's path filters
  cover them or a broader trigger with in-job filtering is used.
- **FR-003**: For a push, the workflow MUST determine the changed files between a base commit and
  the pushed commit. The base MUST be the commit of the last successful sync run on the default
  branch when it is an ancestor of the pushed commit (so changes from a waiting run that GitHub
  replaced are still covered), otherwise the push's previous commit. When neither is available
  (first push, or a force push whose previous commit cannot be retrieved), it MUST evaluate all
  specs.
- **FR-004**: Changed files MUST be mapped to the spec that contains them: the nearest enclosing
  directory with a `spec.md` inside a spec location, found the way the Status command discovers
  specs. The resulting IDs MUST be deduplicated, exclude specs that no longer exist, and be sorted
  in a stable order.
- **FR-005**: A manual start MUST require a list of spec IDs. The workflow MUST pass them to the
  Status command in the given order with duplicates removed, in any form the Status command
  accepts, and MUST NOT treat them as changed-file paths.
- **FR-005a**: A manual start from a branch other than the repository's default branch MUST fail
  before installing anything, with a message that manual runs must be started from the default
  branch.
- **FR-006**: Spec IDs and file names MUST be handled as data: no shell expansion, globbing or
  execution of their text anywhere in the workflow.
- **FR-007**: When no spec is affected, the run MUST end successfully without installing anything
  or starting a Copilot session.

**Versions and installation**

- **FR-008**: The workflow MUST read the Spec Kit version from `.specify/integration.json`
  (`version`), falling back to `.specify/init-options.json` (`speckit_version`), and the Factory
  version from Factory's entry in `.specify/extensions/.registry`, cross-checked with
  `.specify/extensions/factory/extension.yml`. The plan MUST confirm at the Spec Kit `v1.4.8` tag
  when Spec Kit writes each file and the registry's layout.
- **FR-009**: When a required version is missing, or the two Factory records disagree, the workflow
  MUST stop before evaluating with an error naming the file and how to fix it.
- **FR-010**: The install sources MUST be templates with a `{version}` placeholder in the
  workflow's top-level environment section, defaulting to
  `git+https://github.com/github/spec-kit.git@v{version}` for Spec Kit and
  `https://github.com/markusheiliger/speckit-factory/releases/download/v{version}/speckit-factory.zip`
  for Factory. Each MUST be overridable by a repository variable of the same name, so a project can
  change it without modifying the workflow file.
- **FR-011**: The workflow MUST use the Factory files committed in the project (the installed
  extension and its generated skills) when they are present, and install Factory from the resolved
  source only when they are missing. The plan MUST confirm what `specify extension add` does when
  Factory is already installed.
- **FR-012**: A Factory development build (`0.0.0`) MUST use the committed extension files; when
  they are missing, the workflow MUST stop with an error that explains that development builds
  have no release.
- **FR-013**: The workflow MUST install the Spec Kit CLI from the resolved source only if the
  Status run needs it (the plan confirms), and MUST always install Copilot CLI.
- **FR-014**: The run summary MUST state the resolved Spec Kit and Factory versions and their
  sources, and whether Factory came from the committed files or was installed.

**Evaluation**

- **FR-015**: One job MUST run `/speckit-factory-status <id> <id> ...` non-interactively in a
  headless Copilot session, once for all affected spec IDs. It MUST NOT fan out into parallel jobs,
  and MUST NOT call the Status helper's private modes directly. The plan MUST prefer an official
  Spec Kit mechanism for running a command headlessly, confirmed at the `v1.4.8` tag.
- **FR-016**: Above a fixed batch size (defined by the plan), the job MUST evaluate the IDs in
  consecutive Status calls within the same job, in order.
- **FR-017**: The evaluating job MUST have read-only repository permissions; it MUST hand its
  corrections to the applying job without writing to the repository itself.
- **FR-018**: The run summary MUST list one line per evaluated spec (`unchanged`, `corrected` with
  previous and resulting Status, or `inconclusive` with diagnostics), and list dependent corrections
  separately.
- **FR-019**: `inconclusive` results MUST appear as warnings and MUST NOT fail the run. A failure of
  the Status command or the Copilot session MUST fail the run and commit nothing.

**Applying corrections**

- **FR-020**: A separate job, the only one with permission to write repository contents and pull
  requests, MUST commit the corrections to the default branch, with a fixed bot identity and a
  fixed message, in one commit per run.
- **FR-021**: The commit MUST contain only changes under spec locations; files changed by the
  installation or the session MUST never be committed.
- **FR-022**: The commit MUST be pushed with the workflow's default token, so it does not start
  another run.
- **FR-023**: When the branch moved during the run, the corrections MUST be applied on top of the
  new head and pushed, retrying once; if they no longer apply cleanly or the retry fails, the run
  MUST fail with a message to re-run the workflow and MUST commit nothing.
- **FR-023a**: When the default branch rejects the push (for example branch protection or rules
  that require pull requests), the workflow MUST instead push the corrections commit, based on the
  current branch head, to a fixed bot branch and open a single "Status corrections" pull request
  into the default branch, or update it when one is already open; it MUST NOT open a second one.
  The run succeeds and its summary links the pull request. When the pull request cannot be created
  or updated, the run MUST fail with that error and a hint to allow GitHub Actions to create pull
  requests or to run Status locally.
- **FR-024**: When there are no corrections, the applying job MUST commit nothing and succeed.

**Authentication and safety**

- **FR-025**: The Copilot session MUST authenticate with a repository secret named
  `COPILOT_GITHUB_TOKEN`. When it is missing and specs are affected, the run MUST fail with an error
  naming the secret and linking to the help page.
- **FR-026**: Each job MUST have the least permissions it needs; the workflow-level default MUST
  grant none.
- **FR-027**: Runs for the same branch MUST NOT overlap; a later run MUST wait for the earlier one
  instead of cancelling it.

**Prepare and documentation**

- **FR-028**: The new workflow MUST replace the placeholder in Factory's bundle under the same file
  name, so Prepare upgrades an unmodified placeholder and keeps a modified one (`skipped-modified`).
- **FR-029**: The workflow file MUST contain no embedded scripts: each step that needs logic beyond
  a single command MUST run a helper file from a folder with the workflow's name next to the
  workflow (`.github/workflows/speckit-sync/`): one helper to find the affected specs, one to
  resolve the recorded versions, one for the evaluation job's checks and reports (the secret
  check, verifying the installed Spec Kit, installing and verifying Factory, and the run summary),
  and one to apply the corrections. All of them MUST be Python, so
  they behave the same on every platform. Helper files receive every value as data (environment or
  arguments), never by substituting it into script text (FR-006).
- **FR-030**: Automated tests that need no Copilot MUST cover:
  - the workflow's triggers (push to the default branch, manual with required IDs; no pull
    request, no other branches), the install-source templates and their repository-variable
    overrides, per-job permissions, concurrency, the missing-secret error, a single Status
    invocation with all IDs, no matrix, no call of the Status helper's private modes, no embedded
    scripts, and that each helper referenced by the workflow exists in the bundle;
  - the apply helper: it commits only spec-location changes, retries once when the branch moved,
    and falls back to a single corrections pull request from a fixed bot branch when the push is
    rejected;
  - the versions helper: both Spec Kit files and the fallback, missing files, the registry entry,
    disagreeing Factory records, `0.0.0` with and without committed extension files, and template
    substitution;
  - the affected-specs helper: nested files, several specs, deleted specs, files outside specs,
    additional spec roots, a first push, a force push with and without its previous commit
    available, and an empty result; for manual runs, IDs without the `specs/` prefix, duplicates,
    glob and shell characters, empty input, and a start from a branch other than the default
    branch;
  - the evaluation helper: the missing-secret error, the Spec Kit and Factory version checks after
    installation (committed files, release source, missing sync workflow, version mismatch), the
    IDs file with recorded versions and sources, and the run summary with warnings for
    `inconclusive` results, including a failed batch;
  - Prepare: the bundle ships the workflow with its helper folder and the folder's `README.md`; an
    unmodified placeholder is upgraded and the folder's files are installed; a locally changed
    file of the workflow (any of them) keeps all of them (`skipped-modified`) without force and is
    replaced with all of them in force mode; an existing file in the folder that Prepare did not
    write keeps all of them (`skipped-untracked`); a deleted file of the folder is installed again.

  Tests MUST pass on Windows and Linux. A live run in a disposable GitHub repository MUST be
  recorded as a manual validation task.
- **FR-031**: Documentation MUST be updated: the Prepare page (what the bundle contains, and that a
  workflow with a same-named folder is installed and upgraded as one unit), the "Add Factory's GitHub
  Actions workflows" scenario, and a new help page for the sync workflow. The help page covers
  setup and operation only: the files that must be committed, configuration (templates and
  repository-variable overrides), the required secret and how to create it with the required
  Copilot permission, permissions, cost (one Copilot session per run or per batch), that the
  session approves its tool calls automatically and what that means for spec content, that only
  the default branch is synced, that correction commits do not start other workflows, the
  corrections pull request and the repository setting that allows GitHub Actions to create pull
  requests, and troubleshooting by failure message. It MUST link to the companion page for how the
  workflow works instead of repeating it, and MUST keep the flowchart of the shipped Spec Kit
  workflow `sync.yml` (the Status command step and its outcomes) that the constitution requires
  in the help. The help overview MUST link to the new page.
- **FR-032**: The bundle MUST ship a companion page `README.md` in the workflow's folder
  (`.github/workflows/speckit-sync/README.md`), not directly in `.github/workflows/`, where GitHub
  Agentic Workflows would try to compile it. It is
  the single authoritative description of how the workflow works: its triggers, how affected specs
  are found, how versions and sources are resolved, the jobs and the helper each runs, how
  corrections are applied, and its failure messages. It MUST include a Mermaid flowchart of the
  whole run (detect → resolve versions → evaluate → apply) and flowcharts of the decisions in
  detection and in applying corrections, each starting with
  `%%{init: {"flowchart": {"curve": "linear"}}}%%`. It MUST describe current behavior only and link
  to the help page for setup, using absolute repository URLs, because `docs/` is not distributed.
- **FR-033**: Prepare MUST treat a bundled workflow and its same-named folder (helpers and
  companion page) as one unit:
  - every file of the unit is recorded in Prepare's manifest and reported with its own result;
  - without force, if any file of the unit would be kept (changed locally, not a regular file, or
    present but not written by Prepare), Prepare MUST write none of the unit's files and MUST
    report the unit's files with that reason, naming the file that caused it;
  - in force mode, files that were changed locally are replaced together with the rest of the
    unit; files Prepare did not write are still kept, and then none of the unit is written;
  - a workflow without a folder (for example a future bundled workflow) behaves exactly as
    today.
- **FR-034**: Prepare MUST continue to accept only regular files with portable names in the
  bundle; the helper folder MUST NOT contain nested folders or links.

### Key Entities

- **Affected spec ID**: a project-relative spec directory changed by the push, or an ID given to a
  manual run. Deduplicated and ordered; passed to the Status command as data.
- **Recorded versions**: the Spec Kit and Factory versions read from the project's committed Spec
  Kit records.
- **Install source template**: a URL or package reference with a `{version}` placeholder, defined
  in the workflow and optionally overridden by a repository variable.
- **Status result**: per spec `unchanged`, `corrected` (previous and resulting Status) or
  `inconclusive` (diagnostics), plus dependent corrections, as reported by the Status command.
- **Correction set**: the changes under spec locations produced by the evaluation, applied in one
  commit, pushed to the default branch or, when that push is rejected, proposed in the corrections
  pull request.
- **Corrections pull request**: at most one open pull request from a fixed bot branch into the
  default branch, created or updated when the default branch rejects the workflow's push.
- **Workflow unit**: a bundled GitHub workflow file plus its optional same-named folder (helpers
  and companion page); Prepare installs, upgrades or keeps it as a whole.
- **Companion page**: the `README.md` in a workflow's folder that describes how the workflow works,
  with flowcharts; the single authoritative description of that workflow's behavior.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: After a push to the default branch that leaves a spec with a stale Status, the
  corrected Status is on the default branch within one workflow run, with no local action by
  anyone.
- **SC-002**: Each run that evaluates specs uses exactly one evaluation job and, up to the batch
  size, exactly one Copilot session, regardless of how many specs changed.
- **SC-003**: 100% of runs use the Spec Kit and Factory versions recorded in the repository, or stop
  with an error naming the missing or conflicting record.
- **SC-004**: 0 commits made by the workflow contain files outside spec locations, and 0 commits
  made by the workflow start another run.
- **SC-005**: Pushes that change no spec finish without installing anything.
- **SC-006**: A user who follows the help page can configure the secret and get a successful first
  run without reading the workflow file.
- **SC-007**: A maintainer can explain each job of the sync workflow and every path through
  detection and applying corrections from the companion page alone, without reading the workflow
  file or its helpers; the workflow file contains no step longer than a single command.
- **SC-008**: After any Prepare run that is not interrupted and during which no file of the unit is
  changed by anything else, the installed workflow and all files in its folder are from the same
  bundle version, or all left as they were. After an interrupted run, or one that met a concurrent
  edit, the next run completes the unit.

## Assumptions

- Spec Kit 1.4.8 remains the compatibility baseline. Its command and workflow mechanisms for
  running a command headlessly, its version records and its behavior when an extension is installed
  again are confirmed at the `v1.4.8` tag during planning.
- Projects commit the Factory files Spec Kit installs (`.specify/extensions/` with its registry and
  the generated skills under `.github/skills/`), as Spec Kit's own `.specify/.gitignore` does not
  exclude them; projects that ignore them depend on the install-source fallback.
- The Copilot integration with skills is the supported integration, as for Graduate; the workflow
  runs the `speckit-factory-status` skill through Copilot CLI.
- Copilot CLI runs unattended with automatic tool approval. Spec content is input to that session,
  so only content that can be pushed to the repository reaches it; this is documented, not
  prevented.
- A push made with the workflow's default token does not start another workflow run (documented
  GitHub behavior), which prevents loops.
- GitHub Actions treats only `.yml` and `.yaml` files in `.github/workflows/` as workflows, so the
  workflow's folder and its files are ignored by Actions (confirmed during planning, research R15).
  GitHub Agentic Workflows compile every `.md` file directly in `.github/workflows/` but not in
  subfolders, which is why the companion page is the folder's `README.md`.
- Helper files run from the repository checkout of the job that uses them, so they carry the same
  trust as the workflow file: anyone who can change one can change the other.
- **Constitution amendment (dependency, resolved)**: constitution v2.6.0 adds "Workflow companion
  pages" as a distributed documentation home; its location wording follows this spec's folder
  `README.md` (v2.6.1).
- Missing secret fails the run rather than skipping: the workflow runs only for the default branch
  and manual starts, where secrets are available, so a missing secret is a configuration error.
- Only the default branch is synced because it is the source of truth the sync workflow builds on.
  Specs on other branches get their Status from the local hooks, and from this workflow once they
  are merged. Creating and updating issues from the default branch is outside this feature.
- `inconclusive` results do not fail the run: they usually need a person (for example missing
  evidence) and must not block committing other corrections.
- The run commits directly to the default branch when it can; when branch protection or rules
  reject the push, it falls back to one corrections pull request, so protected default branches
  still get corrected without granting the workflow a bypass. Opening that pull request requires
  the repository setting that allows GitHub Actions to create pull requests.
- Releases of Factory publish `speckit-factory.zip` under the tag `v<version>`, as the install guide
  documents.

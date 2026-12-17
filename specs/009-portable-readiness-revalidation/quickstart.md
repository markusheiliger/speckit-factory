# Quickstart: Verify Portable Freshness and Readiness

These are implementation-phase checks. Use disposable projects, Python 3.11+, Git, and
Spec Kit v1.4.8. Install Copilot for the native skill/hook checks only. Run at least the
same consumer scenarios on Windows and Linux; use a different absolute checkout path on
each and record the versions and outcomes.

The pre-implementation v1 baseline was commit `b82b48e4602633226fdddf21197b18c4f3170c12`.
On Windows with Python 3.13.17, `python -m unittest discover -s tests -p "test_status*.py"`
and `python -m unittest discover -s tests -p "test_extension.py"` both passed.

## Implementation validation recorded

Platforms: Windows 11 with Python 3.13.17 and Spec Kit CLI 1.4.8; Ubuntu on WSL2 (Linux
6.18 kernel, ext4 home filesystem, case-sensitive) with Python 3.14.4 and Spec Kit CLI 1.4.8
installed from the `v1.4.8` tag. Linux checks ran on a copy of the working tree in the Linux
filesystem, not on the Windows mount. The live harness drives the real `specify` CLI and the
installed helpers; it is a disposable session artifact, not a repository test.

- Repository suites (final run): both platforms ran 184 tests, all passing. Linux skipped 10
  (9 release-script tests need `zip`/`unzip`; 1 test is Windows `cmd` only). Windows skipped 13:
  the same 9 release-script tests; the 2 case/Unicode alias tests, which need a case-sensitive
  filesystem; and the POSIX-only unreadable-spec test and native `specify` fault-shim test.
  Every skipped test states its capability reason. The Prepare workflow tests need `python3`, so
  the Windows run used a temporary `python3.cmd` forwarding shim, which was removed.
  `tests/test_status_consumer.py` now runs the native-CLI v1 upgrade, generic layouts,
  unsupported integration and fault/recovery scenarios against the pinned v1 commit.
- Linux live matrix: 99 of 99 checks passed across independent consumers:
  - **A (Copilot skills, fresh authoring):** evidence came only from the measured
    `begin` → `read` → `measure` → save → `lifecycle` receipt route. Status-only edits kept
    evidence fresh, and substantive spec edits made it stale; missing and unknown evidence stayed
    independent. The bare report wrote nothing.
  - **Revalidation:** the scope had 15 Ready candidates, including a configured
    `features/` root and an unscanned example. It covered stale, missing, and unknown artifacts;
    all-checked tasks with fenced, commented, and quoted examples; an unterminated fence; and
    missing, cyclic, Draft, Completed, and transitive dependencies, including a reverse-order
    three-spec chain demoted in one run. The run returned `incomplete`/1, and only the
    demoted `spec.md` Status values changed.
  - **Portable checkouts:** fresh LF and CRLF (`core.autocrlf=true`) clones returned identical
    results to the original checkout. Repeating the run wrote nothing. After recovery through
    verified re-authoring, the run returned `complete`/0, and a settled repeat was identical.
  - **Ready gates:** standalone Analyze, Graduate finalization, and Converge rejected Draft, self-cycle,
    missing, and filesystem case-ambiguous dependencies, and treated a malformed declaration as
    inconclusive without writes. All three promoted once the dependency was Completed. Converge
    demoted a Ready spec whose dependency was Draft. Revalidation demoted the ambiguous case.
  - **Empty runs and configuration:** verified Draft returned `complete`/0. An unreadable
    `spec.md` (`chmod 0`) and an unrecognized Status each returned `incomplete`/1 with `specs: []`;
    restoring the spec returned `complete`/0. Invalid configuration returned `failed`/2, and a
    missing configured root reported `discovery_failed`. None of these runs wrote files.
  - **Write failure:** a read-only feature directory produced `error` with `status_write_failed`.
    Its dependent stayed `inconclusive`, while an independent blocker was still demoted.
    Restoring permissions applied only the outstanding demotions.
  - **B (Copilot skills, v1 upgrade):** real v1 records were authored by the installed v1
    package. Native add failure, a no-op zero exit, a stale rendered Status skill, a misdirected
    `after_plan` hook, and a removed core `hooks.after_plan` handoff each stopped before migration,
    leaving v1 intact and creating no v2 records. Reruns re-verified without another force-add.
    A read-only `freshness-v2` produced per-artifact `error`s; the retry resumed without
    reinstalling and completed. Verified LF and CRLF pairs migrated, while malformed and
    changed-output records were `unverifiable`. Absent and foreign-checkout records published
    nothing, and the foreign group was reported as unbound. Artifacts, Status values, and legacy
    records were unchanged. A repeat reported `already_migrated` with zero writes. Migrated
    evidence committed without legacy state was fresh in clean LF and CRLF clones.
  - **Generic integration:** native `--commands-dir` command and `--skills` layouts were
    upgraded from real v1 evidence, migrated, and reported `fresh`.
- Windows portable matrix: 60 of 60 checks passed for consumer A, the Ready gates, the
  empty-run and configuration cases, and both generic layouts. POSIX permission injection and
  the `specify` fault shim are Linux-only. The earlier Windows Copilot upgrade consumer had
  already verified migration, repeat, and recovery after a preflight parser failure.
- Cross-OS: Windows-authored evidence cloned into Linux (LF and CRLF), and Linux-authored
  evidence cloned into Windows (LF and CRLF), produced revalidation results identical to the
  authoring platform and the same `fresh` and `stale` reports.
- Defects found by live validation and fixed: the generic readback read options from
  `.specify/init-options.json` instead of Spec Kit's `.specify/integration.json`
  `integration_settings.generic.parsed_options`, and it expected the registrar's default
  `<!-- Source: ... -->` marker instead of the extension manager's
  `<!-- Extension: factory -->`/`<!-- Config: ... -->` context note. Both are covered by
  `tests/test_status_upgrade.py`.
- Agent-driven handoff (Windows, Copilot CLI 1.0.126-4, Copilot skills consumer): real
  `/speckit-plan` and `/speckit-tasks` runs executed the Status pre/after-hook receipt route and
  published `fresh` v2 evidence. The spec was then set to Ready and committed. Revalidation returned
  `complete`/0 with `retained` in the origin, in a Windows `core.autocrlf=false` clone, and in a
  Linux clone, and all three outputs were byte-identical. The runs found one Factory defect, now
  fixed: the save receipt required a raw byte match, so the agent's Windows CRLF save never
  published evidence. The receipt digest now uses the v2 fingerprint rule (CRLF/LF-only
  differences accepted, all other differences rejected). Two further failed attempts were agent
  transcription slips that Factory correctly rejected: a retyped input digest and a measured
  buffer missing its final newline. The Status guidance now says to reuse helper JSON
  programmatically and to measure the exact saved text. A Windows defect found by the new
  write-failure test was also fixed: a failed replace of a read-only spec left a read-only
  temporary file that could not be removed.
- Observed behavior: in a two-spec cycle, the first member is demoted with `dependency_cycle`;
  once it is confirmed Draft in the same run, the second member's confirmed cause is
  `dependency_draft`. Both are demoted deterministically.
- Not verified: the agent-driven handoff on Linux, because no Copilot CLI is installed in the WSL
  environment; Linux evaluated the Windows agent-authored evidence instead. Concurrent edits
  during a guarded write are covered only by unit tests.

## 1. Author evidence and verify it in fresh checkouts

1. In consumer A, run `specify init --here --integration copilot --integration-options="--skills"`.
   Install the candidate Factory package using `specify extension add --dev <package-directory>`.
   Verify all existing Status hooks and the Status skill are registered. Use `/speckit-specify`,
   `/speckit-plan`, and `/speckit-tasks` with real measured authoring handoffs. Confirm that
   each baseline is published only after the actual measured save.
2. Verify both artifacts report `fresh` from `/speckit-factory-status`. Record their exact
   bytes, write times, and v2 evidence. Change only the recognized spec Status, then confirm
   neither downstream file nor its evidence changed.
3. In the proposed consumer harness, use four independent spec fixtures whose baselines were
   produced by the real generation helpers: a fresh pair, a changed input with a matching
   recorded output, a deleted artifact, and a present artifact lacking usable evidence.
   Commit the fixture artifacts and v2 records in the disposable repository. Clone into two
   different directories; use `git -c core.autocrlf=false clone --no-local <fixture> <lf-dir>`
   and `git -c core.autocrlf=true clone --no-local <fixture> <crlf-dir>`. Verify actual tracked
   text has the intended line endings before comparing results. Install Factory from the same
   package in each fresh checkout; do not copy ignored legacy state or the feature pointer
   from the original checkout.
4. Ask bare Status about the same selected fixture in each checkout. Verify the four
   classifications and relevant changed-input IDs agree. Starting from a fresh fixture,
   make the same substantive edit with and without a Status change and confirm the same
   artifacts become stale. Verify one artifact's missing or unknown state does not hide the
   other's result.

## 2. Upgrade a separate consumer

In consumer B, install the last checkout/package with v1 freshness code, and generate
actual v1 evidence before upgrading. Include a verified pair, an absent record, a malformed
record, a changed output, and a valid record tied to another checkout. Capture the old
records, Status values, and output contents. Use the supported
[automatic Factory upgrade](contracts/upgrade.md) from the original checkout. Verify:

- The verified pair reports `fresh` with new trackable v2 records and no change to the original
  artifacts or Status. All legacy files remain recoverable.
- Missing, malformed, mismatching, or wrong-checkout records neither publish v2 evidence nor
  yield a false `fresh`; the diagnostic differentiates recovery by original-checkout upgrade
  from a fresh Plan/Tasks authoring run.
- A simulated failed native install publishes nothing. Repeat with native force-add
  returning success but the active Status invocation missing or stale, or an effective
  Status hook absent/misdirected. The upgrade must report an incomplete installation before
  migration starts, leave v1 recoverable, and not force-add again blindly. Repeat with a
  missing active core-command handoff and an unsupported layout. Verify successful readback
  and migration in a generic integration consumer with a custom command directory, including
  both command and skills layout fixtures.
- A simulated migration write failure leaves earlier valid records and v1 intact. Restore
  write access and retry via the same upgrade entry point; it verifies the installed target
  and effective registration, migrates remaining eligible records, and does not rewrite
  existing valid v2. Repeat a completed upgrade and observe zero additional writes.
- Commit the migrated evidence in the disposable repository and verify the resulting
  freshness in another clean checkout with no legacy state.

## 3. Check project-wide readiness and the lifecycle gate

Seed Ready specs with confirmed stale or missing artifacts, an all-checked task list, and
dependencies that are missing, ambiguous, cyclic, Draft, and Completed. Include a Ready
dependency chain of at least three specs; order paths so prerequisites are not all first.
Add a valid configured custom feature and an unmanaged example outside configured scope.
For the all-checked fixture, author valid freshness evidence with all real tasks checked
and unchecked example rows in fenced code and an HTML comment. Check that revalidation
reports `no_unchecked_tasks`. In a separate fixture with no other definite blocker, an
unterminated literal region must report `tasks_unverified` and leave Status unchanged.
Include a Ready spec with unknown freshness and an otherwise valid dependent. Use controlled
fixtures to inject dependency read errors, a write failure, and a concurrent edit; avoid
permission-dependent failure tests that may behave differently on Windows and Linux.

Clear active feature selection and, without GitHub credentials or network, invoke:

```powershell
python .specify/extensions/factory/scripts/status.py revalidate
```

Verify per-spec outcomes, exit status, ordering, and reasons against the
[command contract](contracts/status-revalidation.md). Confirm the full chain becomes Draft
in the same successful run, unaffected Ready specs are retained, and deferred/failed specs
and their otherwise-valid dependents are not demoted. Check that the only worktree changes
are the reported and confirmed Status values. Compare parsed readiness results from
equivalent initial states in both fresh checkouts, not successive states in one checkout.
Repeat, restore the failed reads/writes, and repeat again: no redundant writes occur, and
remaining confirmed violations are applied after recovery.

Run once with invalid scope configuration: expect `failed` (exit 2) and no writes. Then
use valid configuration naming a missing or uninspectable extra root: expect `incomplete`
(exit 1) with a `discovery_failed` issue for that location. A dependency that may be there
must remain unverified while a separately confirmed blocker under `specs/` still leads to
one demotion. Restore the root and rerun to verify the dependent is evaluated normally.

In a fully enumerable scope containing only `specs/001-example/spec.md`, run the same
command for each case below. Assert `specs: []` and zero writes in every case.

| Fixture | Run status / exit | Expected `issues` |
|---|---|---|
| Verified Draft | `complete` / 0 | `[]` |
| Inject a read failure for `spec.md` only, not its directory | `incomplete` / 1 | One `spec_unreadable` for `specs/001-example` |
| Restore reads and replace the Status value with an unrecognized value | `incomplete` / 1 | One `status_unverified` for `specs/001-example` |
| Restore the verified Draft value and retry | `complete` / 0 | `[]` |

With the same dependency fixtures, exercise standalone Analyze, Graduate finalization,
and Converge's Ready-setting paths. Verify all reject the same definite dependency
blockers, safe cases retain their prior eligibility rules, and unreadable/malformed
dependencies do not trigger speculative demotion. Call the bare command again with a
valid selection and check that all project bytes remain unchanged.

## 4. Run repository checks

```powershell
python -m unittest discover -s tests -p "test_status*.py"
python -m unittest discover -s tests
```

Run the installed-consumer harness on both operating systems using the verified v1.4.8
toolchain; portable fixture tests alone do not replace one real native skill/hook handoff.
Record completed checks and any omitted or blocked scenarios separately.

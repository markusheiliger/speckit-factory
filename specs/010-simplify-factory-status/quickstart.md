# Quickstart: Verify Targeted Factory Status

These are implementation-phase checks. Use disposable Windows and Linux projects,
Spec Kit v1.4.8, a supported agent integration (Copilot with skills for the live
command checks), and Python 3. Record platform, dependency versions, actual outcomes,
and any capability-specific skips. Do not count this guide as executed validation.

## Repository checks

From the Factory repository root:

```text
python -m unittest discover -s tests -p "test_status*.py"
python -m unittest discover -s tests -p "test_extension.py"
python -m unittest discover -s tests
```

Cover dependency propagation, partial discovery, identity collisions where supported,
concurrent edits, and write failures using fixture and fault injection tests. Verify
that a failed named prerequisite write makes its dependent inconclusive absent another
blocker, and that the same run still corrects independent targets.

## Installed-consumer checks

1. In a separate empty directory, run `specify init --here --integration copilot
   --integration-options="--skills"`. Install the candidate with
   `specify extension add --dev "<absolute Factory package directory>"` and verify
   the registration with `specify extension list --json`. Use the real installed
   `/speckit-specify`, `/speckit-plan` and `/speckit-tasks` and confirm their hooks
   produce verified portable Plan and Tasks evidence as described in the
   [009 authoring setup](../009-portable-readiness-revalidation/quickstart.md#1-author-evidence-and-verify-it-in-fresh-checkouts).
2. Set up four independent Ready specs: one fresh, one with stale tasks, one with
   artifacts but unverifiable evidence, and one with a definite blocker that is not
   named in the run. Make each stale by changing substantive input after recording
   evidence, not by falsifying an evidence record. With the stale target selected,
   run `/speckit-factory-status`. Expect `corrected`, with only its Status changed.
   Repeat and expect `unchanged`, with no write. With no native feature selection,
   expect a selection diagnostic and no writes.
3. Reset the stale-target fixture to its initial state. Invoke
   `/speckit-factory-status specs/012-stale specs/011-fresh specs/013-unknown specs/099-missing specs/012-stale`
   (use the actual fixture IDs). Expect four results in that order:
   `corrected`, `unchanged`, `inconclusive`, `inconclusive`. Compare file bytes,
   evidence and the feature pointer before and after; the unnamed spec is unchanged.
   Confirm the same boundaries when one target is in a configured additional root.
4. Run a batch with a named Ready dependent and an unnamed Ready prerequisite
   whose readiness failure is confirmed. Expect only the dependent to be corrected.
   Repeat with an unverifiable prerequisite and expect `inconclusive`, no writes.
   Then name both a dependent and its invalid prerequisite in reverse dependency
   order and verify both corrections are confirmed; report in request order.
5. Try `revalidate`, `begin`, `read`, `measure` and `lifecycle` as direct arguments.
   Expect supported usage, with no hook operation or writes. Verify the old helper
   CLI routes reject `revalidate` and `report` and no supported direct runner
   replaces them. Confirm hook-driven lifecycle changes and evidence publication
   still work through their normal contexts. If testing upgrade, verify the
   installed Status content matches the package and existing migration safeguards
   still pass; do not treat Status invocation as an upgrade step.

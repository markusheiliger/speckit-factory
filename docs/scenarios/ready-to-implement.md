# Get a spec ready for implementation

Back to the [help overview](../README.md).

You have written a specification with `/speckit-specify` and want it clarified, planned, broken
into tasks and checked for consistency, so it is ready for `/speckit-implement`.

## Steps

1. Select the feature as you normally would in Spec Kit, and make sure its `spec.md` exists.
2. Run [`/speckit-factory-graduate`](../commands/graduate.md). The first time in this clone, it
   asks for your [consent](../commands/graduate.md#consent) to run its phases with automatic tool
   approval; later runs don't ask again. If the feature already has `plan.md` or `tasks.md`,
   confirm that Graduate may regenerate them.
3. Answer the questions Graduate shows in your chat from Clarify, Plan, Tasks or Analyze. If you
   stop answering, the questions stay pending; invoke Graduate again with your answers to continue.
4. Read the readiness result:
   - **ready**: run `/speckit-implement`.
   - **not ready (clarification)** or **not ready (findings)**: resolve the listed questions or
     findings, then run Graduate again.
   - **unknown**: fix the reported failure, then run Graduate again. It continues where it stopped
     without repeating completed phases.
5. Check the spec's `Status` that Graduate reports after the run. A ready spec with open tasks is
   `Ready`; see [Track spec Status through the lifecycle](track-spec-status.md).

## Related

- [Declare dependencies between specs](spec-dependencies.md): unresolved dependencies keep a spec
  from becoming `Ready`.
- [Share readiness evidence with your team](readiness-evidence.md)

# Implementation Plan: Spec Kit Factory Skill Naming

**Branch**: `main` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-factory-skill-naming/spec.md`

## Summary

**Ready for task generation.** Constitution v2.0.0 allows extension ID `factory`,
display name `Spec Kit Factory`, and
namespace `speckit.factory`. A disposable Spec Kit 1.4.8 consumer project produced the exact
`/speckit-factory-graduate` and `/speckit-factory-timestamp` skills from those IDs, copied
Graduate's workflow, and registered the Timestamp hook.

Keep native Spec Kit installs and upgrades as the supported interface. The maintainer removed
automatic native collision rejection as a release dependency. Document checks before invoking
native add, upgrade or legacy removal, and disclose that native add can partially install if
an occupied name is missed. Only the old `--dev` copy needs a one-time reinstall; it still
requires checking both names before removal. Follow the
[native operation contract](contracts/consumer-skills.md#install-and-upgrade).

## Technical Context

| Area | Context |
|---|---|
| Language/version | YAML extension manifest and Markdown commands; Python for existing test tooling, no new runtime language. |
| Primary dependencies | Spec Kit 1.4.8 supports the new names and remains the minimum. Verify the supported native operations against that baseline in a consumer project; no upstream collision fix is required. |
| Storage | Spec Kit-managed consumer skill folders, command metadata and hook registrations. No application data or database. |
| Testing | `python -m unittest discover -s tests` and separate Copilot consumer projects; see [quickstart.md](quickstart.md). |
| Target platform | GitHub Copilot's Spec Kit skills layout. Preserve existing Timestamp hook support in other layouts; do not extend Graduate support. |
| Project type | Independently packaged Spec Kit extension. |
| Performance goals | No new timing target. The documented checks must stop a known conflict before making any skill changes. |
| Constraints | Use ID `factory`, namespace `speckit.factory`, and package root `src/factory/`. Keep the display name and native lifecycle. No legacy aliases, core patches or separate installer. |
| Scale/scope | The two current commands, one local `--dev` reinstall from the old ID, and native installs and same-ID upgrades under documented preconditions. No automated cross-ID migration or native collision enforcement. |

## Constitution Check

*Gate: Evaluate before research and re-check after design.*

| Principle | Finding |
|---|---|
| I. Spec-driven development | Pass for design. The spec and clarified decisions define the contract and acceptance scenarios. |
| II. Extension over modification | Pass for design. Use official registration and lifecycle commands. Require clean or verified Factory-owned destinations before invoking native mutation; never use force-add to replace another party's skill or user-owned files. |
| III, VIII. Reuse and simplicity | Use Spec Kit for registration, dispatch, upgrades and cleanup. The maintainer chose native lifecycle commands over a Factory installer. |
| IV. Deterministic and recoverable execution | Pass for design. The documented procedure stops before calling the native command on uncertain ownership. Record the prior version, files and settings and back them up before upgrade. Verify outcomes rather than trusting exit status; force-add is not transactional. |
| V. Portability and isolation | Design conforms. The package moves to `src/factory/` and stays self-contained. Graduate's workflow remains in the generated skill directory. |
| VI, VII. Quality and compatibility | Pass for design. Require live hook and native install/upgrade validation in a consumer project before release, and document the ID change, dev reinstall, and native limitation. |

After design, FR-005 and SC-004 require documented preflight and preservation under the supported
procedure, not an upstream fix. No constitution exception is taken. Release acceptance still
requires a real native release-URL install and same-ID upgrade in a consumer project, plus
validation of Graduate and the automatic UTC hook.

## Project Structure

### Documentation (this feature)

- [research.md](research.md): naming probe, native limitations and selected install and upgrade procedure.
- [data-model.md](data-model.md): command identity, public skill name, ownership and install states.
- [contracts/consumer-skills.md](contracts/consumer-skills.md): naming, one-time dev reinstall and native lifecycle contracts.
- [quickstart.md](quickstart.md): install, upgrade, reinstall and behavior validation.

### Source Code (repository root)

Move the package from `src/speckit-factory/` to `src/factory/`. Update
`extension.yml` with the new ID and both command IDs, retaining the display name and the native
`before_specify` hook bound to `speckit.factory.timestamp`. Point Graduate's resource lookup at
its newly generated skill directory; keep the YAML resource and both commands' behavior.

Align release build inputs, archive verification, package and repository READMEs, and the existing
extension, release, Graduate and Timestamp tests with the new package root and command IDs.
Keep the repository name, release asset name and tag-based versioning unchanged; verify the
published ZIP installs natively as `factory`. Document a normal URL add for fresh installations
and a checked native URL force-add for same-ID upgrades. Separate these from the one-time dev
reinstall. Do not implement an installer, collision wrapper, or automatic migration.

# Spec Kit Factory

Spec Kit Factory (extension ID `factory`) automates spec-driven development in Spec Kit projects.
It adds four commands:

- `/speckit-factory-graduate` drives the selected spec through Clarify, Plan, Tasks and Analyze
  until it is ready to implement.
- `/speckit-factory-status` checks and corrects the recorded `Status` of specs. Factory's
  lifecycle hooks keep it current automatically.
- `/speckit-factory-timestamp` uses UTC for timestamp-numbered spec directories. It runs
  automatically before `/speckit-specify`.
- `/speckit-factory-prepare` installs and safely upgrades the bundled GitHub Actions workflows.

The full help covers prerequisites, installation, every command and supported scenarios:
[Spec Kit Factory help](https://github.com/markusheiliger/speckit-factory/blob/main/docs/README.md).
It describes the newest version; if you run an older release, check the
[releases](https://github.com/markusheiliger/speckit-factory/releases) for what changed.

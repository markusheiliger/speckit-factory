#!/usr/bin/env python3
"""Safely upgrade Factory and migrate only verifiable v1 freshness evidence."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from status import migrate_legacy, migration_diagnostics


STATUS_EVENTS = (
    "before_plan", "before_tasks", "before_analyze", "after_specify", "after_clarify", "after_plan",
    "after_tasks", "after_analyze", "after_implement", "after_converge",
)
CORE_COMMANDS = {
    "before_plan": "plan",
    "before_tasks": "tasks",
    "before_analyze": "analyze",
    "after_specify": "specify",
    "after_clarify": "clarify",
    "after_plan": "plan",
    "after_tasks": "tasks",
    "after_analyze": "analyze",
    "after_implement": "implement",
    "after_converge": "converge",
}


class UpgradeError(Exception):
    pass


def _run(command: list[str], cwd: Path) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as error:
        raise UpgradeError(f"Could not run {command[0]}: {error}") from error
    if result.stdout:
        print(result.stdout.rstrip(), file=sys.stderr)
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)
    return result


def _json_command(command: list[str], cwd: Path):
    result = _run(command, cwd)
    if result.returncode:
        raise UpgradeError(f"{' '.join(command)} failed with exit code {result.returncode}.")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise UpgradeError(f"{' '.join(command)} did not return valid JSON.") from error


def _extension_record(cwd: Path) -> dict | None:
    records = _json_command(["specify", "extension", "list", "--json"], cwd)
    if not isinstance(records, list):
        raise UpgradeError("Extension list did not return a JSON array.")
    matches = [item for item in records if isinstance(item, dict) and item.get("id") == "factory"]
    if not matches:
        return None
    if len(matches) != 1:
        raise UpgradeError("Factory is missing or ambiguous in the installed extension list.")
    return matches[0]


def _yaml_scalar(raw: str, path: Path, line_number: int):
    value = raw.strip()
    if value in {"", "null", "~"}:
        return None
    if value in {"true", "false"}:
        return value == "true"
    if value.startswith('"'):
        try:
            return json.loads(value)
        except json.JSONDecodeError as error:
            raise UpgradeError(f"Invalid YAML scalar at {path}:{line_number}.") from error
    if value.startswith("'"):
        if len(value) < 2 or not value.endswith("'"):
            raise UpgradeError(f"Invalid YAML scalar at {path}:{line_number}.")
        return value[1:-1].replace("''", "'")
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if re.match(r"^[&*!|>@`{}\[\],]", value) or ": " in value:
        raise UpgradeError(f"Unsupported YAML scalar at {path}:{line_number}.")
    return value


def _yaml_pair(line: str, path: Path, line_number: int) -> tuple[str, str]:
    match = re.fullmatch(r"([A-Za-z0-9_-]+):(?:[ \t]*(.*))?", line.strip())
    if match is None:
        raise UpgradeError(f"Unsupported YAML mapping at {path}:{line_number}.")
    return match.group(1), match.group(2) or ""


def _extension_metadata(path: Path) -> dict[str, str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        raise UpgradeError(f"Could not verify {path}: {error}") from error
    in_extension = False
    metadata = {}
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            key, raw = _yaml_pair(line, path, number)
            if key == "extension":
                if raw or in_extension:
                    raise UpgradeError(f"Invalid extension metadata at {path}:{number}.")
                in_extension = True
            else:
                in_extension = False
            continue
        if in_extension and indent == 2:
            key, raw = _yaml_pair(line, path, number)
            if key in {"id", "version"}:
                if key in metadata:
                    raise UpgradeError(f"Duplicate {key} in extension metadata at {path}:{number}.")
                value = _yaml_scalar(raw, path, number)
                if not isinstance(value, str):
                    raise UpgradeError(f"Invalid {key} in extension metadata at {path}:{number}.")
                metadata[key] = value
    if set(metadata) != {"id", "version"}:
        raise UpgradeError(f"Could not verify Factory id and version in {path}.")
    return metadata


def _read_hooks(path: Path) -> dict:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        raise UpgradeError(f"Could not verify {path}: {error}") from error
    hooks = None
    in_hooks = False
    current_event = None
    current_entry = None
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            if stripped.startswith("-"):
                if in_hooks:
                    raise UpgradeError(f"Invalid hook mapping at {path}:{number}.")
                continue
            key, raw = _yaml_pair(line, path, number)
            in_hooks = key == "hooks"
            if in_hooks:
                if hooks is not None or raw:
                    raise UpgradeError(f"Invalid hooks mapping at {path}:{number}.")
                hooks = {}
            current_event = None
            current_entry = None
            continue
        if not in_hooks:
            continue
        if indent == 2 and not stripped.startswith("-"):
            key, raw = _yaml_pair(line, path, number)
            if raw or key in hooks:
                raise UpgradeError(f"Invalid or duplicate hook event at {path}:{number}.")
            hooks[key] = []
            current_event = key
            current_entry = None
        elif indent == 2 and stripped.startswith("-"):
            if current_event is None:
                raise UpgradeError(f"Hook entry has no event at {path}:{number}.")
            current_entry = {}
            hooks[current_event].append(current_entry)
            item = stripped[1:].strip()
            if item:
                key, raw = _yaml_pair(item, path, number)
                current_entry[key] = _yaml_scalar(raw, path, number)
        elif indent == 4 and current_entry is not None:
            key, raw = _yaml_pair(line, path, number)
            if key in current_entry:
                raise UpgradeError(f"Duplicate hook field at {path}:{number}.")
            if key in {"extension", "command", "enabled", "optional", "condition"}:
                current_entry[key] = _yaml_scalar(raw, path, number)
    if not isinstance(hooks, dict):
        raise UpgradeError(f"Factory Status hooks are missing from {path}.")
    return hooks


def _verify_hooks(cwd: Path) -> None:
    config_path = cwd / ".specify" / "extensions.yml"
    hooks = _read_hooks(config_path)
    if not isinstance(hooks, dict):
        raise UpgradeError("Factory Status hooks are missing from .specify/extensions.yml.")
    for event in STATUS_EVENTS:
        entries = hooks.get(event)
        if not isinstance(entries, list):
            raise UpgradeError(f"Expected the Status hook for {event}.")
        factory_routes = [
            item for item in entries if isinstance(item, dict) and item.get("extension") == "factory"
        ]
        if len(factory_routes) != 1:
            raise UpgradeError(f"Expected exactly one Factory hook for {event}.")
        entry = factory_routes[0]
        if (
            not isinstance(entry, dict)
            or entry.get("command") != "speckit.factory.status"
            or entry.get("enabled", True) is not True
            or entry.get("optional") is not False
            or entry.get("condition") not in (None, "")
        ):
            raise UpgradeError(f"The Status hook for {event} is disabled, conditional, or misdirected.")
    for event, entries in hooks.items():
        if event not in STATUS_EVENTS and isinstance(entries, list):
            if any(
                isinstance(item, dict)
                and item.get("extension") == "factory"
                and item.get("command") == "speckit.factory.status"
                for item in entries
            ):
                raise UpgradeError(f"Unexpected conflicting Factory Status route under {event}.")


def _default_integration(report: object) -> tuple[str, dict]:
    if not isinstance(report, dict) or report.get("status") not in {"ok", "warning"}:
        raise UpgradeError("Integration status is not a verified successful report.")
    default = report.get("default_integration", report.get("default"))
    if isinstance(default, str):
        key, details = default, {}
        integrations = report.get("integrations")
        if isinstance(integrations, list):
            matches = [
                item for item in integrations
                if isinstance(item, dict)
                and (item.get("key") or item.get("id") or item.get("name")) == key
            ]
            if len(matches) == 1:
                details = matches[0]
    elif isinstance(default, dict):
        key = default.get("key") or default.get("id") or default.get("name")
        details = default
    else:
        raise UpgradeError("Integration status does not identify one default integration.")
    if not isinstance(key, str) or key.lower() not in {"copilot", "generic"}:
        raise UpgradeError("The active integration layout is not supported for migration.")
    return key.lower(), details


def _recorded_integration_settings(cwd: Path, key: str) -> dict:
    # Spec Kit v1.4.8 records per-integration options in .specify/integration.json
    # (integration_settings.<key>.parsed_options); see specify_cli/integration_state.py.
    path = cwd / ".specify" / "integration.json"
    if not path.exists() and not path.is_symlink():
        return {}
    if path.is_symlink():
        raise UpgradeError("Refusing a symlinked .specify/integration.json.")
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise UpgradeError(f"Cannot read .specify/integration.json: {error}") from error
    if not isinstance(state, dict):
        raise UpgradeError(".specify/integration.json is not a JSON object.")
    schema = state.get("integration_state_schema", 1)
    if type(schema) is not int or schema > 1:
        raise UpgradeError("Unsupported .specify/integration.json state schema.")
    default = state.get("default_integration", state.get("integration"))
    if default is not None and default != key:
        raise UpgradeError("Recorded default integration does not match the integration status report.")
    settings = state.get("integration_settings")
    entry = settings.get(key) if isinstance(settings, dict) else None
    parsed = entry.get("parsed_options") if isinstance(entry, dict) else None
    return parsed if isinstance(parsed, dict) else {}


def _integration_options(cwd: Path, details: dict, report: object) -> tuple[Path, bool]:
    sources = [details, _recorded_integration_settings(cwd, "generic")]
    for path in (
        cwd / ".specify" / "init-options.json",
        cwd / ".specify" / "integrations" / "generic" / "manifest.json",
    ):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            sources.append(data)
        except FileNotFoundError:
            continue
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise UpgradeError(f"Cannot read generic integration options: {error}") from error
    sources.append(report)
    command_dir = None
    skills = None
    option_text = []

    def inspect(value: object) -> None:
        nonlocal command_dir, skills
        if isinstance(value, dict):
            if command_dir is None:
                command_dir = value.get("commands_dir", value.get("command_dir"))
            if skills is None and type(value.get("skills")) is bool:
                skills = value["skills"]
            for key, child in value.items():
                if key in {"options", "integration_options", "arguments"}:
                    if isinstance(child, str):
                        option_text.append(child)
                    elif isinstance(child, list) and all(isinstance(item, str) for item in child):
                        option_text.append(" ".join(child))
                inspect(child)
        elif isinstance(value, list):
            for child in value:
                inspect(child)

    for source in sources:
        inspect(source)
    for options in option_text:
        match = re.search(r"(?:^|\s)--commands-dir(?:=|\s+)([^\s]+)", options)
        if command_dir is None and match:
            command_dir = match.group(1).strip("\"'")
        if skills is None and re.search(r"(?:^|\s)--skills(?:\s|$)", options):
            skills = True
    if skills is None:
        skills = False
    if not isinstance(command_dir, str) or not command_dir:
        raise UpgradeError("Generic integration status does not verify its commands directory and layout.")
    lexical_path = Path(command_dir) if Path(command_dir).is_absolute() else cwd / command_dir
    path = lexical_path.resolve()
    if not path.is_relative_to(cwd.resolve()) or path != lexical_path:
        raise UpgradeError("Generic commands directory resolves outside the project.")
    return path, skills


def _frontmatter_body(contents: str, path: Path) -> tuple[str, str]:
    lines = contents.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise UpgradeError(f"Cannot verify generated frontmatter in {path}.")
    for index in range(1, len(lines)):
        if lines[index].strip() in {"---", "..."}:
            return "".join(lines[1:index]), "".join(lines[index + 1:])
    raise UpgradeError(f"Unterminated generated frontmatter in {path}.")


def _valid_python_invoker(value: str) -> bool:
    command = value.strip()
    if command.startswith("& "):
        command = command[2:].strip()
    if len(command) >= 2 and command[0] == command[-1] and command[0] in {"'", '"'}:
        command = command[1:-1]
    parts = command.split()
    if not parts:
        return False
    executable = parts[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if executable in {"py", "py.exe"}:
        return len(parts) == 1 or (len(parts) == 2 and re.fullmatch(r"-[0-9](?:\.[0-9]+)?", parts[1]))
    return bool(re.fullmatch(r"python(?:3(?:\.[0-9]+)?)?(?:\.exe)?", executable)) and len(parts) == 1


def _verify_status_rendering(
    status_invocation: Path, expected_command: Path, target: Path, skills: bool
) -> None:
    try:
        actual = status_invocation.read_text(encoding="utf-8")
        source = expected_command.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise UpgradeError(f"Cannot verify the active Status invocation: {error}") from error
    frontmatter, body = _frontmatter_body(actual, status_invocation)
    _, source_body = _frontmatter_body(source, expected_command)
    source_body = source_body.strip()
    if skills:
        metadata = _extension_metadata(target / "extension.yml")
        required_frontmatter = (
            re.search(r"(?m)^name:\s*['\"]?speckit-factory-status['\"]?\s*$", frontmatter)
            and re.search(r"(?m)^\s+source:\s*['\"]?extension:factory['\"]?\s*$", frontmatter)
            and re.search(
                rf"(?m)^\s+version:\s*['\"]?{re.escape(metadata['version'])}['\"]?\s*$",
                frontmatter,
            )
        )
        skill_heading = "\n# Factory Status Skill\n"
        if not required_frontmatter:
            raise UpgradeError("The active Status skill identity or target version is not verified.")
        if body.startswith(skill_heading):
            body = body[len(skill_heading):]
        elif body.startswith("\n"):
            body = body[1:]
        else:
            raise UpgradeError("The active Status skill rendering is not verified.")
        if body.startswith("\n"):
            body = body[1:]
    else:
        # Spec Kit v1.4.8's extension manager renders command files with this context note
        # (specify_cli/extensions/__init__.py), not the registrar's default Source marker.
        source_marker = (
            "\n\n<!-- Extension: factory -->\n<!-- Config: .specify/extensions/factory/ -->\n"
        )
        if not body.startswith(source_marker):
            raise UpgradeError("The active Status command source is not verified.")
        body = body[len(source_marker):]

    script_line = re.search(r"(?m)^Run `([^`\r\n]+) <mode>`", body)
    script_path = ".specify/extensions/factory/scripts/status.py"
    if script_line is None or not script_line.group(1).endswith(script_path):
        raise UpgradeError("The active Status invocation does not resolve the Factory helper.")
    command = script_line.group(1)
    if not _valid_python_invoker(command[:-len(script_path)].strip()):
        raise UpgradeError("The active Status helper does not use a verified Python interpreter.")
    expected_body = source_body.replace("{SCRIPT}", command)
    if body not in {expected_body, expected_body + "\n"}:
        raise UpgradeError("The active Status invocation does not match the target package rendering.")


def _verify_invocation(cwd: Path, target: Path, integration_report: object) -> None:
    key, details = _default_integration(integration_report)
    if key == "copilot":
        commands_root = cwd / ".github" / "skills"
        skills = True
    else:
        commands_root, skills = _integration_options(cwd, details, integration_report)

    if skills:
        status_invocation = commands_root / "speckit-factory-status" / "SKILL.md"
    else:
        status_invocation = commands_root / "speckit.factory.status.md"
    expected_command = target / "commands" / "status.md"
    _verify_status_rendering(status_invocation, expected_command, target, skills)

    for event, command in CORE_COMMANDS.items():
        if skills:
            path = commands_root / f"speckit-{command}" / "SKILL.md"
        else:
            path = commands_root / f"speckit.{command}.md"
        try:
            contents = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise UpgradeError(f"Cannot verify the active {command} handoff: {error}") from error
        if f"hooks.{event}" not in contents:
            raise UpgradeError(f"The active {command} command has no {event} hook handoff.")


def _verify_installed(
    cwd: Path, target: Path, expected_version: str, expected_priority: int
) -> None:
    record = _extension_record(cwd)
    if (
        record is None
        or record.get("enabled") is not True
        or record.get("version") != expected_version
        or record.get("priority") != expected_priority
    ):
        raise UpgradeError("The installed Factory identity, version, or enabled state is not verified.")
    installed = cwd / ".specify" / "extensions" / "factory"
    for relative in ("extension.yml", "commands/status.md", "scripts/status.py", "scripts/upgrade.py"):
        try:
            if (installed / relative).read_bytes() != (target / relative).read_bytes():
                raise UpgradeError(f"Installed Factory file {relative} does not match the target package.")
        except OSError as error:
            raise UpgradeError(f"Cannot verify installed Factory file {relative}: {error}") from error
    info = _json_command(["specify", "extension", "info", "factory", "--json"], cwd)
    if "speckit.factory.status" not in json.dumps(info):
        raise UpgradeError("The installed extension info does not declare the Status command.")
    _verify_hooks(cwd)
    integration = _json_command(["specify", "integration", "status", "--json"], cwd)
    _verify_invocation(cwd, target, integration)


def upgrade(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--from", dest="url")
    source.add_argument("--dev", type=Path)
    parser.add_argument("--expected-version", required=True)
    parser.add_argument("--priority", required=True, type=int)
    args = parser.parse_args(argv)
    cwd = Path.cwd().resolve()
    target = Path(__file__).resolve().parents[1]
    try:
        extension = _extension_metadata(target / "extension.yml")
        if extension["id"] != "factory" or extension["version"] != args.expected_version:
            raise UpgradeError("The target package identity or version does not match the requested upgrade.")
        if args.dev and args.dev.resolve() != target:
            raise UpgradeError("--dev must name the same verified target package that contains upgrade.py.")
        if not (cwd / ".specify").is_dir():
            raise UpgradeError("Run Factory upgrade from an initialized Spec Kit project root.")
        installed = _extension_record(cwd)
        if installed is None:
            raise UpgradeError("Factory is not installed; use the normal native install for a fresh project.")
        if installed.get("enabled") is not True:
            raise UpgradeError("Factory is disabled; preserve that state and resolve it before upgrading.")
        if installed.get("priority") != args.priority:
            raise UpgradeError("The supplied priority does not match the installed Factory priority.")
        target_matches = False
        if installed and installed.get("enabled") is True and installed.get("version") == args.expected_version:
            target_matches = all(
                (cwd / ".specify" / "extensions" / "factory" / relative).is_file()
                and (cwd / ".specify" / "extensions" / "factory" / relative).read_bytes()
                == (target / relative).read_bytes()
                for relative in (
                    "extension.yml", "commands/status.md", "scripts/status.py", "scripts/upgrade.py"
                )
            )
        if not target_matches:
            command = ["specify", "extension", "add"]
            command += ["--from", args.url] if args.url else ["--dev", str(args.dev.resolve())]
            command += ["--force", "--priority", str(args.priority)]
            install = _run(command, cwd)
            if install.returncode:
                raise UpgradeError(
                    f"Native extension installation failed with exit code {install.returncode}; "
                    "conversion was not started."
                )
        _verify_installed(cwd, target, args.expected_version, args.priority)
        migration = migrate_legacy(cwd)
        print(json.dumps({"status": migration["status"], "migration": migration}, sort_keys=True))
        for diagnostic in migration_diagnostics(migration):
            print(diagnostic, file=sys.stderr)
        return 1 if migration["status"] != "complete" else 0
    except (OSError, RuntimeError, UpgradeError, ValueError) as error:
        print(json.dumps({"status": "incomplete", "error": str(error)}, sort_keys=True))
        return 1


if __name__ == "__main__":
    sys.exit(upgrade())

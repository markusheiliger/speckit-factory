"""Private helper for Factory Status evaluation and artifact evidence."""

import argparse
import hashlib
import json
import os
import posixpath
import re
import stat
import sys
import tempfile
import unicodedata
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict
from urllib.parse import unquote


ALLOWED_STATUSES = frozenset({"Draft", "Ready", "Completed"})
STATUS_MARKER = b"**Status**:"
UTF8_BOM = b"\xef\xbb\xbf"
STATUS_LINE = re.compile(
    rb"^(?P<prefix>\*\*Status\*\*: )(?P<value>(?:[^ \t].*?)?)(?P<suffix>[ \t]*)$"
)
HEADING = re.compile(rb"^[ \t]{0,3}(#{1,6})(?:[ \t]+|$)")
SHA256 = re.compile(r"[0-9a-f]{64}")
ATTEMPT_ID = re.compile(r"[0-9a-f]{32}")
BASELINE_VERSION = 2
LEGACY_BASELINE_VERSION = 1
CONSTITUTION = ".specify/memory/constitution.md"
CONTRACTS = "contracts/"
DESIGN_DOCS = ("research.md", "data-model.md", "quickstart.md")
TASK_LINE = re.compile(rb"^[ \t]*- \[([ xX])\][ \t]+(.+?)[ \t]*$")
FENCE_START = re.compile(rb"^[ \t]{0,3}(`{3,}|~{3,})")
BLOCK_QUOTE = re.compile(rb"^[ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)*>[ \t]?")
LIST_MARKER = re.compile(rb"^(?:[-*+]|\d{1,9}[.)])[ \t]+")
PARAGRAPH_BREAK = re.compile(
    rb"^(?:#{1,6}(?:[ \t]+|$)|`{3,}|~{3,}|[-*+][ \t]+|1[.)][ \t]+|"
    rb"(?:-[ \t]*){3,}$|(?:\*[ \t]*){3,}$|(?:_[ \t]*){3,}$|"
    rb"<!--|<\?|<![A-Z]|<!\[CDATA\[|</?(?:script|pre|style|textarea|div|table)(?:[ \t/>]|$))",
    re.IGNORECASE,
)
SETEXT_UNDERLINE = re.compile(rb"^(?:=+|-+)[ \t]*$")
Operation = Literal["plan", "tasks"]
EvidenceOperation = Literal["plan", "tasks", "analyze"]
ANALYZE_INPUTS = ("spec.md", "plan.md", "tasks.md")
CLARIFICATION_MARKER = re.compile(rb"\[NEEDS CLARIFICATION(?:\]|:)")
DEPENDENCY_LABEL = re.compile(rb"^\*\*Depends on\*\*:[ \t]*$", re.IGNORECASE)
DEPENDENCY_NEAR_MISS = re.compile(rb"^[ \t]*(?:\*\*)?depends[ \t]+on(?:\*\*)?(?:[ \t]*:|$)", re.IGNORECASE)
DEPENDENCY_LINK = re.compile(
    rb'^[ \t]{0,3}[-*+][ \t]+\[[^\]\r\n]*\]\((?:<([^<>]+)>|([^ \t()<>]+))'
    rb'(?:[ \t]+"[^"]*")?\)[ \t]*$'
)


class Baseline(TypedDict):
    version: int
    feature: str | None
    artifact: str
    inputs: dict[str, str]
    output_sha256: str


class Snapshot(NamedTuple):
    fingerprints: dict[str, str]
    buffers: dict[str, str]
    issues: list[str]


class SpecEntry(NamedTuple):
    identity: str
    directory: Path
    path: Path
    content: bytes
    status: str | None
    status_issue: str
    dependencies: tuple[str, ...] | None
    dependency_issue: str


class ProjectScope(NamedTuple):
    root: Path
    additional_roots: tuple[str, ...]
    specs: dict[str, SpecEntry]
    issues: list[dict[str, str]]
    gaps: list[str]


class InvalidSpecLocations(ValueError):
    pass


def _line_parts(line):
    if line.endswith(b"\r\n"):
        return line[:-2], b"\r\n"
    if line.endswith(b"\n") or line.endswith(b"\r"):
        return line[:-1], line[-1:]
    return line, b""


def _status_value(content: bytes) -> tuple[slice | None, str]:
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return None, "Spec text is not valid UTF-8"
    if b"\0" in content:
        return None, "Spec text contains a NUL byte"
    candidates = []
    offset = 0
    frontmatter = False
    first_content = True
    in_comment = False
    for line in content.splitlines(keepends=True):
        body, _ = _line_parts(line)
        bom_size = len(UTF8_BOM) if offset == 0 and body.startswith(UTF8_BOM) else 0
        body = body[bom_size:]
        if offset == 0 and body == b"---":
            frontmatter = True
        elif frontmatter:
            frontmatter = body not in {b"---", b"..."}
        else:
            visible, in_comment = _strip_comments(body, in_comment)
            if not visible.strip():
                offset += len(line)
                continue
            heading = HEADING.match(visible)
            if heading and not (first_content and heading[1] == b"#"):
                break
            if visible.lstrip().startswith((b"```", b"~~~")):
                break
            if body.startswith(STATUS_MARKER) and visible.startswith(STATUS_MARKER):
                candidates.append((offset + bom_size, STATUS_LINE.fullmatch(body)))
            first_content = False
        offset += len(line)

    if not candidates:
        return None, "No canonical Status line was found"
    if len(candidates) != 1:
        return None, "Multiple Status lines were found in the header"
    start, match = candidates[0]
    if match is None:
        return None, "The Status line is malformed"
    return slice(start + match.start("value"), start + match.end("value")), ""


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _without_status(content: bytes) -> bytes:
    value, _ = _status_value(content)
    if value is not None:
        content = content[:value.start] + content[value.stop:]
    return content


def _normalize_text(content: bytes) -> bytes:
    if b"\0" in content:
        return content
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return content
    return content.replace(b"\r\n", b"\n")


def _fingerprint(content: bytes, *, spec: bool = False) -> str:
    if spec:
        content = _without_status(content)
    return _sha256(_normalize_text(content))


def _legacy_fingerprint(content: bytes, *, spec: bool = False) -> str:
    return _sha256(_without_status(content) if spec else content)


def _legacy_fingerprint_candidates(content: bytes, *, spec: bool = False) -> set[str]:
    if spec:
        content = _without_status(content)
    if b"\0" in content:
        return {_sha256(content)}
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return {_sha256(content)}
    lf = content.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    return {_sha256(content), _sha256(lf), _sha256(crlf)}


def spec_fingerprint(content: bytes) -> str:
    return _fingerprint(content, spec=True)


def _error(message):
    return {"status": "error", "message": message}


def _skipped(message):
    return {"status": "skipped", "message": message}


def _replace_bytes(
    path: Path, original: bytes | None, updated: bytes, verify: Callable[[], None] | None = None
):
    temporary_path = None
    result = None
    try:
        mode = stat.S_IMODE(path.stat().st_mode) if original is not None else 0o600
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary_path, mode)

        if verify is not None:
            verify()
        if _existing_bytes(path) != original:
            result = _error(f"{path} changed during the update; no change was written.")
        else:
            os.replace(temporary_path, path)
    except (OSError, RuntimeError, ValueError) as error:
        result = _error(f"Could not safely update {path}: {error}")
    finally:
        if temporary_path is not None:
            try:
                try:
                    temporary_path.unlink(missing_ok=True)
                except PermissionError:
                    # Windows cannot delete the read-only copy that preserved the original mode.
                    os.chmod(temporary_path, stat.S_IREAD | stat.S_IWRITE)
                    temporary_path.unlink(missing_ok=True)
            except OSError as error:
                message = f"Could not remove temporary file {temporary_path}: {error}"
                if result is None:
                    result = _error(message)
                else:
                    result["message"] += f" {message}"
    return result


def _existing_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _within(path: Path, boundary: Path) -> Path:
    try:
        relative = path.relative_to(boundary)
    except ValueError as error:
        raise ValueError(f"{path} is not beneath {boundary}.") from error
    current = boundary
    for part in relative.parts:
        current = current / part
        if _is_link(current):
            raise ValueError(f"Linked paths are not valid tracked artifacts: {current}")
    resolved = path.resolve()
    if not resolved.is_relative_to(boundary.resolve()):
        raise ValueError(f"{path} resolves outside {boundary}.")
    return resolved


def _is_link(path: Path) -> bool:
    junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (junction is not None and junction())


def _feature(value: object) -> Path:
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ValueError("An absolute feature directory from native setup is required.")
    path = Path(value).resolve(strict=True)
    if not path.is_dir():
        raise ValueError(f"Feature path is not a directory: {path}")
    return path


def _feature_key(feature: Path) -> str:
    return _sha256(os.fsencode(os.path.normcase(feature)))


def portable_identity(value: Path | str) -> str:
    parts = Path(value).parts if isinstance(value, Path) else value.replace("\\", "/").split("/")
    return "/".join(unicodedata.normalize("NFC", part) for part in parts)


def _identity_collisions(identities: list[str]) -> list[list[str]]:
    groups: dict[str, set[str]] = {}
    for identity in identities:
        groups.setdefault(unicodedata.normalize("NFC", identity).casefold(), set()).add(identity)
    return sorted(
        [sorted(group, key=lambda item: (item.casefold(), item))
         for group in groups.values() if len(group) > 1],
        key=lambda group: tuple((item.casefold(), item) for item in group),
    )


def _relative_identity(value: str) -> bool:
    return (
        "\\" not in value
        and not value.startswith("/")
        and not re.match(r"^[A-Za-z]:", value)
        and not any(part in {"", ".", ".."} for part in value.split("/"))
    )


def _configured_roots(root: Path) -> tuple[str, ...]:
    path = root / ".specify" / "factory" / "spec-locations.json"
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return ()
    except OSError as error:
        raise InvalidSpecLocations(f"Cannot inspect Factory spec-locations.json: {error}") from error
    try:
        if stat.S_ISLNK(metadata.st_mode) or _is_link(path):
            raise InvalidSpecLocations("Factory spec-locations.json must not be a symlink.")
        if not stat.S_ISREG(metadata.st_mode):
            raise InvalidSpecLocations("Factory spec-locations.json must be a regular file.")
    except OSError as error:
        raise InvalidSpecLocations(f"Cannot inspect Factory spec-locations.json: {error}") from error
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise InvalidSpecLocations(f"Cannot read Factory spec-locations.json: {error}") from error
    roots = config.get("additional_roots") if isinstance(config, dict) else None
    if not isinstance(roots, list) or any(not isinstance(item, str) for item in roots):
        raise InvalidSpecLocations("Factory spec-locations.json must contain an additional_roots array.")
    normalized = []
    for item in roots:
        if not _relative_identity(item):
            raise InvalidSpecLocations(f"Invalid project-relative spec root: {item!r}.")
        canonical = portable_identity(item)
        if canonical not in normalized:
            normalized.append(canonical)
    return tuple(normalized)


def _dependency_declaration(
    content: bytes, identity: str, locations: tuple[str, ...]
) -> tuple[tuple[str, ...] | None, str]:
    dependencies: list[str] = []
    seen = False
    in_list = False
    frontmatter = False
    first_content = True
    in_comment = False
    for line in content.removeprefix(UTF8_BOM).splitlines():
        if not frontmatter:
            line, in_comment = _strip_comments(line, in_comment)
        stripped = line.strip()
        if first_content and stripped == b"---":
            frontmatter = True
            first_content = False
            continue
        if frontmatter:
            if stripped in {b"---", b"..."}:
                frontmatter = False
            continue
        if not stripped:
            continue
        heading = HEADING.match(line)
        if heading:
            if first_content and heading[1] == b"#":
                first_content = False
                continue
            break
        if stripped.startswith((b"```", b"~~~")):
            break
        first_content = False
        if DEPENDENCY_NEAR_MISS.match(line):
            if seen or not DEPENDENCY_LABEL.fullmatch(line):
                return None, "Use one **Depends on**: label followed by a list of relative Markdown links."
            seen = in_list = True
            continue
        if not in_list:
            continue
        if re.match(rb"^\*\*[^*]+\*\*:", line):
            in_list = False
            continue
        link = DEPENDENCY_LINK.fullmatch(line)
        if link is None:
            return None, "Each Depends on item must be one relative Markdown link."
        raw_target = link[1] or link[2]
        if re.search(rb"%(?![0-9A-Fa-f]{2})", raw_target):
            return None, "Dependency link targets must use valid percent escapes."
        try:
            target = unquote(raw_target.decode("utf-8"), errors="strict")
        except UnicodeDecodeError:
            return None, "Dependency link targets must be UTF-8."
        if target.startswith("/") or re.search(r"[:\\?#\x00-\x1f]", target):
            return None, "Dependency link targets must be relative local paths."
        resolved = posixpath.normpath(posixpath.join(identity, target))
        if posixpath.basename(resolved) == "spec.md":
            resolved = posixpath.dirname(resolved)
        resolved = portable_identity(resolved)
        if not _relative_identity(resolved) or not any(
            resolved == location or resolved.startswith(location + "/") for location in locations
        ):
            return None, "Dependency link target is outside the configured discovery scope."
        dependencies.append(resolved)
    return tuple(dict.fromkeys(dependencies)), ""


def discover_specs(root: Path) -> ProjectScope:
    return _scan_specs(root)


def _scan_specs(root: Path, keys: set[str] | None = None) -> ProjectScope:
    # A guard needs only the target/prerequisite paths, their normalized aliases, and overlapping gaps.
    folded = None if keys is None else {key.casefold() for key in keys}

    def relevant(identity: str) -> bool:
        if folded is None:
            return True
        key = identity.casefold()
        return any(key == item or key.startswith(item + "/") or item.startswith(key + "/")
                   for item in folded)

    try:
        root = root.resolve(strict=True)
    except OSError as error:
        raise ValueError(f"Cannot resolve initialized project root: {error}") from error
    specify = root / ".specify"
    if not specify.is_dir() or _is_link(specify):
        raise ValueError("Factory Status requires the initialized project root.")
    additional_roots = _configured_roots(root)
    scan_roots = [("specs", root / "specs"), *(
        (relative, root.joinpath(*relative.split("/"))) for relative in additional_roots
    )]
    issues: list[dict[str, str]] = []
    gaps: list[str] = []
    discovered: dict[str, SpecEntry] = {}
    physical_paths: set[Path] = set()
    identity_paths: dict[str, Path] = {}
    ambiguous_identities: set[str] = set()
    candidate_identities: list[str] = []

    def discovery_failure(location: str) -> None:
        if location not in gaps:
            gaps.append(location)
            issues.append({"code": "discovery_failed", "location": location})

    for location, scan_root in scan_roots:
        if not relevant(location):
            continue
        if _is_link(scan_root):
            discovery_failure(location)
            continue
        try:
            metadata = scan_root.stat()
        except FileNotFoundError:
            if location != "specs":
                discovery_failure(location)
            continue
        except OSError:
            discovery_failure(location)
            continue
        if not stat.S_ISDIR(metadata.st_mode):
            discovery_failure(location)
            continue

        def walk_error(error: OSError) -> None:
            try:
                affected = Path(error.filename).relative_to(root).as_posix()
            except (TypeError, ValueError):
                affected = location
            discovery_failure(portable_identity(affected))

        for folder, dirs, files in os.walk(scan_root, topdown=True, followlinks=False, onerror=walk_error):
            current = Path(folder)
            marker = current / ".specify"
            if current != scan_root and marker.is_dir() and not _is_link(marker):
                dirs[:] = []
                continue
            kept_dirs = []
            for name in dirs:
                child = current / name
                identity = portable_identity(child.relative_to(root))
                if not relevant(identity):
                    continue
                if _is_link(child):
                    discovery_failure(identity)
                else:
                    kept_dirs.append(name)
            dirs[:] = sorted(kept_dirs)
            if "spec.md" not in files:
                continue
            spec_path = current / "spec.md"
            identity = portable_identity(current.relative_to(root))
            indexed = folded is None or identity.casefold() in folded
            try:
                if _is_link(spec_path):
                    discovery_failure(identity)
                    continue
                exact_path = spec_path.resolve(strict=True)
                if not exact_path.is_relative_to(root) or not stat.S_ISREG(exact_path.stat().st_mode):
                    discovery_failure(identity)
                    continue
                if not indexed:
                    continue
                if exact_path in physical_paths:
                    continue
                physical_paths.add(exact_path)
            except (OSError, RuntimeError, ValueError):
                if indexed:
                    candidate_identities.append(identity)
                    issues.append({"code": "spec_unreadable", "feature": identity})
                continue
            candidate_identities.append(identity)
            if identity in identity_paths and identity_paths[identity] != exact_path:
                ambiguous_identities.add(identity)
            else:
                identity_paths[identity] = exact_path
            try:
                content = exact_path.read_bytes()
            except (OSError, RuntimeError, ValueError):
                issues.append({"code": "spec_unreadable", "feature": identity})
                continue
            if identity in ambiguous_identities:
                continue
            status_slice, status_issue = _status_value(content)
            current_status = None
            if status_slice is not None:
                try:
                    decoded = content[status_slice].decode("ascii")
                except UnicodeDecodeError:
                    decoded = ""
                if decoded in ALLOWED_STATUSES:
                    current_status = decoded
                else:
                    status_issue = f"Unrecognized Status value {decoded!r}."
            if current_status is None:
                issues.append({"code": "status_unverified", "feature": identity})
            dependencies, dependency_issue = _dependency_declaration(
                content, identity, ("specs", *additional_roots)
            )
            discovered[identity] = SpecEntry(
                identity, current, exact_path, content, current_status, status_issue,
                dependencies, dependency_issue,
            )

    for collision in _identity_collisions(candidate_identities):
        ambiguous_identities.update(collision)
    for identity in sorted(ambiguous_identities, key=lambda item: (item.casefold(), item)):
        discovered.pop(identity, None)
        issue = {"code": "ambiguous_spec_identity", "feature": identity}
        if issue not in issues:
            issues.append(issue)
    return ProjectScope(root, additional_roots, discovered, issues, sorted(gaps))


def _operation(value: object) -> Operation:
    if value == "plan":
        return "plan"
    if value == "tasks":
        return "tasks"
    raise ValueError("The generation operation must be plan or tasks.")


def _attempt_id(value: object) -> str:
    if not isinstance(value, str) or ATTEMPT_ID.fullmatch(value) is None:
        raise ValueError("A valid ID from the current pre-hook is required.")
    return value


def _is_digest(value: object) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def _legacy_record_path(root: Path, feature: Path, operation: Operation) -> Path:
    return root / ".specify" / "factory" / "freshness" / _feature_key(feature) / f"{operation}.json"


def _record_location(root: Path, feature: Path, operation: EvidenceOperation) -> Path:
    identity = portable_identity(feature.relative_to(root))
    return root / ".specify" / "factory" / "freshness-v2" / _sha256(identity.encode("utf-8")) / f"{operation}.json"


def _record_path(root: Path, feature: Path, operation: EvidenceOperation) -> Path:
    path = _record_location(root, feature, operation)
    if path.resolve() != path or _is_link(path):
        raise ValueError(f"Freshness records must not be redirected by links: {path}")
    return path


def _baseline(data: bytes, operation: Operation, feature: Path | None = None) -> Baseline:
    record = json.loads(data)
    artifact = f"{operation}.md"
    version = record.get("version") if isinstance(record, dict) else None
    if (
        not isinstance(record, dict)
        or type(record.get("version")) is not int
        or version not in {LEGACY_BASELINE_VERSION, BASELINE_VERSION}
        or (version == BASELINE_VERSION and not isinstance(record.get("feature"), str))
        or (version == BASELINE_VERSION and feature is not None
            and record.get("feature") != portable_identity(feature))
        or record.get("artifact") != artifact
        or not _is_digest(record.get("output_sha256"))
    ):
        raise ValueError(f"Invalid or unsupported baseline for {artifact}.")
    inputs = record.get("inputs")
    required = {"spec.md", "plan.md"} if operation == "tasks" else {"spec.md"}
    optional = {CONSTITUTION, CONTRACTS, *DESIGN_DOCS} if operation == "tasks" else {CONSTITUTION}
    if not isinstance(inputs, dict) or not (required | optional) <= inputs.keys():
        raise ValueError(f"Incomplete tracked inputs for {artifact}.")
    contract_paths = set(inputs) - required - optional
    if any(not _is_digest(inputs[key]) for key in required) or any(
        inputs[key] != "missing" and not _is_digest(inputs[key]) for key in optional
    ):
        raise ValueError(f"Invalid input fingerprint for {artifact}.")
    if contract_paths and (
        operation != "tasks"
        or inputs[CONTRACTS] == "missing"
        or any(
            not key.startswith(CONTRACTS)
            or any(part in {"", ".", ".."} for part in key.split("/"))
            or not _is_digest(inputs[key])
            for key in contract_paths
        )
    ):
        raise ValueError(f"Invalid contract membership for {artifact}.")
    return Baseline(version=version, feature=record.get("feature"),
                    artifact=artifact,
                    inputs=inputs, output_sha256=record["output_sha256"])


def _read_file(path: Path, boundary: Path, *, optional: bool = False) -> bytes | None:
    if _is_link(path):
        raise ValueError(f"Linked files are not valid tracked artifacts: {path}")
    resolved = _within(path, boundary)
    try:
        metadata = resolved.stat()
    except FileNotFoundError:
        if optional and path == resolved:
            return None
        raise
    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError(f"Expected a regular file: {path}")
    return resolved.read_bytes()


def _contract_paths(feature: Path) -> list[str] | None:
    directory = feature / "contracts"
    if directory.resolve() != directory:
        raise ValueError(f"Cannot measure linked contracts directory: {directory}")
    try:
        metadata = directory.stat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(metadata.st_mode):
        raise ValueError(f"Expected a contracts directory: {directory}")

    def fail(error: OSError) -> None:
        raise error

    paths = []
    for folder, dirs, files in os.walk(directory, onerror=fail):
        for name in dirs:
            path = Path(folder) / name
            if path.resolve() != path:
                raise ValueError(f"Cannot measure linked contracts directory: {path}")
        for name in files:
            path = Path(folder) / name
            if _is_link(path):
                raise ValueError(f"Cannot measure linked contract file: {path}")
            paths.append(portable_identity(path.relative_to(feature)))
    if _identity_collisions(paths):
        raise ValueError("Contract paths contain a case or Unicode portability collision.")
    return sorted(paths)


def _snapshot(
    root: Path, feature: Path, operation: Operation, *, deliver: bool = False,
    portable: bool = True,
) -> Snapshot:
    fingerprints, buffers, issues = {}, {}, []

    def collect(key: str, base: Path, optional: bool = False) -> None:
        try:
            content = _read_file(base / key, base, optional=optional)
            if content is None:
                fingerprints[key] = "missing"
            else:
                if portable:
                    fingerprints[key] = _fingerprint(content, spec=key == "spec.md")
                else:
                    fingerprints[key] = _legacy_fingerprint(content, spec=key == "spec.md")
                if deliver:
                    buffers[key] = content.decode("utf-8")
        except (OSError, RuntimeError, ValueError) as error:
            issues.append(f"{key}: {error}")

    collect("spec.md", feature)
    collect(CONSTITUTION, root, optional=True)
    if operation == "tasks":
        collect("plan.md", feature)
        for key in DESIGN_DOCS:
            collect(key, feature, optional=True)
        try:
            paths = _contract_paths(feature)
            fingerprints[CONTRACTS] = (
                "missing" if paths is None else _sha256(json.dumps(paths).encode("ascii"))
            )
            for key in paths or ():
                collect(key, feature)
        except (OSError, RuntimeError, ValueError) as error:
            issues.append(f"{CONTRACTS}: {error}")
    return Snapshot(fingerprints, buffers, issues)


def begin_attempt(payload: Mapping[str, object]) -> dict:
    return {"status": "started", "attempt_id": uuid.uuid4().hex,
            "operation": _evidence_operation(payload.get("operation"))}


def _evidence_operation(value: object) -> EvidenceOperation:
    return "analyze" if value == "analyze" else _operation(value)


def measure_inputs(root: Path, payload: Mapping[str, object]) -> dict:
    operation = _evidence_operation(payload.get("operation"))
    attempt = _attempt_id(payload.get("attempt_id"))
    feature = _feature(payload.get("feature_dir"))
    _within(feature, root)
    snapshot = (_analyze_snapshot(root, feature, deliver=True) if operation == "analyze"
                else _snapshot(root, feature, operation, deliver=True))
    if snapshot.issues:
        return _skipped("Could not deliver measured inputs: " + "; ".join(snapshot.issues))
    return {"status": "measured", "attempt_id": attempt, "operation": operation,
            "feature_key": _feature_key(feature), "consumed_inputs": snapshot.fingerprints,
            "buffers": snapshot.buffers}


def measure_output(payload: Mapping[str, object]) -> dict:
    operation = _operation(payload.get("operation"))
    attempt = _attempt_id(payload.get("attempt_id"))
    feature = _feature(payload.get("feature_dir"))
    if payload.get("feature_key") != _feature_key(feature):
        raise ValueError("Output measurement does not match the feature bound at input measurement.")
    buffer = payload.get("content")
    if not isinstance(buffer, str) or not buffer.strip():
        raise ValueError("A complete nonempty UTF-8 output buffer is required before saving.")
    return {"status": "measured", "attempt_id": attempt, "operation": operation,
            "feature_key": _feature_key(feature), "output_path": str(feature / f"{operation}.md"),
            "expected_output_sha256": _fingerprint(buffer.encode("utf-8"))}


def publish_baseline(
    root: Path, feature: Path, operation: Operation, attempt: object, receipt: object
) -> dict:
    artifact = f"{operation}.md"
    try:
        active_id = _attempt_id(attempt)
        if (
            not isinstance(receipt, dict)
            or receipt.get("attempt_id") != active_id
            or receipt.get("operation") != operation
            or receipt.get("feature_key") != _feature_key(feature)
        ):
            raise ValueError("No matching generation receipt for this attempt, operation and feature.")
        expected = receipt.get("expected_output_sha256")
        save = receipt.get("save_confirmation")
        if not _is_digest(expected) or save != {
            "attempt_id": active_id,
            "output_path": str(feature / artifact),
            "output_sha256": expected,
        }:
            raise ValueError("No matching successful final save confirmation.")
        consumed = receipt.get("consumed_inputs")
        path = _record_path(root, feature, operation)

        def verify() -> None:
            if _record_path(root, feature, operation) != path:
                raise ValueError("Freshness record path changed during publication.")
            snapshot = _snapshot(root, feature, operation)
            if snapshot.issues:
                raise ValueError("Could not verify current inputs: " + "; ".join(snapshot.issues))
            if consumed != snapshot.fingerprints:
                raise ValueError("Current tracked inputs do not match the consumed input fingerprints.")
            output = _read_file(feature / artifact, feature)
            # Authoring tools may save the measured buffer with platform line endings.
            if output is None or _fingerprint(output) != expected:
                raise ValueError(f"Current {artifact} does not match the pre-save output digest.")

        verify()
        previous = _read_file(path, root, optional=True)
        output = _read_file(feature / artifact, feature)
        record = {
            "version": BASELINE_VERSION,
            "feature": portable_identity(feature.relative_to(root)),
            "artifact": artifact,
            "inputs": consumed,
            "output_sha256": _fingerprint(output),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        updated = (json.dumps(record, sort_keys=True) + "\n").encode("ascii")
        error = _replace_bytes(path, previous, updated, verify)
        if error is not None:
            return error
    except (OSError, RuntimeError, ValueError) as error:
        return _skipped(f"No baseline written for {artifact}: {error}")
    return {"status": "recorded", "message": f"Recorded verified freshness baseline for {artifact}."}


def _legacy_input_path(root: Path, feature: Path, key: str) -> Path | None:
    if key == CONTRACTS:
        return None
    if key.startswith(".specify/"):
        return root.joinpath(*key.split("/"))
    return feature.joinpath(*key.split("/"))


def _verify_legacy_record(
    root: Path, feature: Path, operation: Operation, record: Baseline
) -> tuple[dict[str, str], bytes] | None:
    snapshot = _snapshot(root, feature, operation, portable=False)
    if snapshot.issues:
        raise OSError("Could not verify legacy inputs: " + "; ".join(snapshot.issues))
    if set(snapshot.fingerprints) != set(record["inputs"]):
        return None
    for key, expected in record["inputs"].items():
        actual = snapshot.fingerprints[key]
        if actual == expected:
            continue
        if actual == "missing" or expected == "missing":
            return None
        if key == CONTRACTS:
            return None
        path = _legacy_input_path(root, feature, key)
        if path is None:
            return None
        content = _read_file(path, root if key.startswith(".specify/") else feature)
        if content is None or expected not in _legacy_fingerprint_candidates(
            content, spec=key == "spec.md"
        ):
            return None
    output = _read_file(feature / f"{operation}.md", feature, optional=True)
    if output is None or record["output_sha256"] not in _legacy_fingerprint_candidates(output):
        return None
    return snapshot.fingerprints, output


def migrate_legacy(root: Path, scope: ProjectScope | None = None) -> dict:
    """Convert only v1 baselines whose complete historical proof still matches."""
    scope = scope or discover_specs(root)
    results = []
    for identity, spec in sorted(scope.specs.items()):
        for operation in ("plan", "tasks"):
            try:
                legacy_path = _legacy_record_path(root, spec.directory, operation)
                legacy_bytes = _read_file(legacy_path, root, optional=True)
                if legacy_bytes is None:
                    continue
                try:
                    record = _baseline(legacy_bytes, operation)
                except (ValueError, json.JSONDecodeError):
                    results.append({
                        "feature": identity, "artifact": f"{operation}.md",
                        "status": "unverifiable",
                    })
                    continue
                if record["version"] != LEGACY_BASELINE_VERSION:
                    results.append({
                        "feature": identity, "artifact": f"{operation}.md", "status": "error",
                        "message": "Legacy record path contains an unsupported version.",
                    })
                    continue
                destination = _record_path(root, spec.directory, operation)
                existing = _read_file(destination, root, optional=True)
                if existing is not None:
                    current = _baseline(existing, operation, Path(identity))
                    if current["version"] == BASELINE_VERSION:
                        results.append({
                            "feature": identity, "artifact": f"{operation}.md",
                            "status": "already_migrated",
                        })
                    else:
                        results.append({
                            "feature": identity, "artifact": f"{operation}.md", "status": "error",
                            "message": "Destination is not a valid v2 baseline.",
                        })
                    continue
                proof = _verify_legacy_record(root, spec.directory, operation, record)
                if proof is None:
                    results.append({
                        "feature": identity, "artifact": f"{operation}.md",
                        "status": "unverifiable",
                    })
                    continue
                _, output = proof
                migrated = {
                    "version": BASELINE_VERSION,
                    "feature": identity,
                    "artifact": f"{operation}.md",
                    "inputs": _snapshot(root, spec.directory, operation).fingerprints,
                    "output_sha256": _fingerprint(output),
                }

                def verify() -> None:
                    if _record_path(root, spec.directory, operation) != destination:
                        raise ValueError("Migration destination changed during conversion.")
                    latest = _baseline(_read_file(legacy_path, root), operation)
                    if latest != record or _verify_legacy_record(root, spec.directory, operation, latest) is None:
                        raise ValueError("Legacy evidence or its tracked files changed during migration.")
                    portable = _snapshot(root, spec.directory, operation)
                    current_output = _read_file(spec.directory / f"{operation}.md", spec.directory)
                    if (
                        portable.issues
                        or portable.fingerprints != migrated["inputs"]
                        or current_output is None
                        or _fingerprint(current_output) != migrated["output_sha256"]
                    ):
                        raise ValueError("Portable evidence changed during migration.")

                destination.parent.mkdir(parents=True, exist_ok=True)
                error = _replace_bytes(
                    destination, None,
                    (json.dumps(migrated, sort_keys=True) + "\n").encode("ascii"),
                    verify,
                )
                if error is not None:
                    results.append({
                        "feature": identity, "artifact": f"{operation}.md",
                        "status": "error", "message": error["message"],
                    })
                else:
                    results.append({
                        "feature": identity, "artifact": f"{operation}.md", "status": "migrated",
                    })
            except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
                results.append({
                    "feature": identity, "artifact": f"{operation}.md",
                    "status": "error", "message": str(error),
                })
    bound_keys = {
        _feature_key(entry.directory) for entry in scope.specs.values()
    }
    legacy_root = root / ".specify" / "factory" / "freshness"
    unbound = []
    try:
        if legacy_root.is_dir():
            unbound = sorted(
                child.name for child in legacy_root.iterdir()
                if child.is_dir() and child.name not in bound_keys
            )
    except OSError:
        results.append({
            "artifact": "freshness/", "status": "error",
            "message": "Could not enumerate unbound legacy records.",
        })
    return {
        "status": "incomplete" if (
            scope.issues or scope.gaps or any(item["status"] == "error" for item in results)
        ) else "complete",
        "artifacts": results,
        "issues": sorted(scope.issues, key=lambda item: (
            item.get("code", ""), item.get("feature", ""), item.get("location", "")
        )),
        "unbound_legacy_record_groups": len(unbound),
    }


def migration_diagnostics(migration: Mapping[str, object]) -> list[str]:
    """Explain how to obtain verified evidence for unconverted v1 records."""
    commands = {"plan.md": "/speckit-plan", "tasks.md": "/speckit-tasks"}
    lines = []
    for item in migration.get("artifacts", []):
        feature = item.get("feature", "legacy records")
        artifact = item.get("artifact", "")
        if item.get("status") == "unverifiable":
            command = commands.get(artifact, "verified Plan or Tasks authoring")
            lines.append(
                f"{feature}: {artifact} legacy evidence could not be verified; run the upgrade in "
                f"the checkout that recorded it, or rerun {command} for this feature to record "
                "verified evidence."
            )
        elif item.get("status") == "error":
            lines.append(
                f"{feature}: {artifact} could not be migrated ({item.get('message', 'unknown error')}); "
                "repair the cause and rerun the same upgrade procedure."
            )
    unbound = migration.get("unbound_legacy_record_groups", 0)
    if unbound:
        lines.append(
            f"{unbound} legacy record group(s) belong to another checkout or a removed spec; run "
            "the upgrade in that original checkout, or rerun verified Plan/Tasks authoring here."
        )
    return lines


def _freshness(
    root: Path, feature: Path, operation: Operation, *, detailed: bool = False
) -> dict:
    artifact = f"{operation}.md"
    try:
        output = _read_file(feature / artifact, feature, optional=True)
        if output is None:
            result = {"state": "missing"}
            return {**result, "operational": False} if detailed else result
        raw = _read_file(_record_path(root, feature, operation), root, optional=True)
        if raw is None:
            raw = _read_file(_legacy_record_path(root, feature, operation), root, optional=True)
            if raw is None:
                result = {"state": "unknown", "reason": "No verified generation baseline exists."}
                return {**result, "operational": False} if detailed else result
        record = _baseline(raw, operation, feature.relative_to(root))
        legacy = record["version"] == LEGACY_BASELINE_VERSION
        if ( _sha256(output) if legacy else _fingerprint(output)) != record["output_sha256"]:
            result = {"state": "unknown", "reason": "Current output does not match the recorded save."}
            return {**result, "operational": False} if detailed else result
        current = _snapshot(root, feature, operation, portable=not legacy)
        changed = sorted(key for key, value in current.fingerprints.items()
                         if record["inputs"].get(key) != value)
        if changed:
            result = {"state": "stale", "changed_inputs": changed}
            return {**result, "operational": bool(current.issues)} if detailed else result
        if current.issues:
            result = {"state": "unknown", "reason": "; ".join(current.issues)}
            return {**result, "operational": True} if detailed else result
        if current.fingerprints != record["inputs"]:
            result = {"state": "unknown", "reason": "Baseline input membership could not be verified."}
            return {**result, "operational": False} if detailed else result
        result = {"state": "fresh"}
        return {**result, "operational": False} if detailed else result
    except (OSError, RuntimeError) as error:
        result = {"state": "unknown", "reason": str(error)}
        return {**result, "operational": True} if detailed else result
    except ValueError as error:
        result = {"state": "unknown", "reason": str(error)}
        return {**result, "operational": False} if detailed else result


def freshness_report(root: Path, feature: Path) -> dict:
    return {"status": "reported", "artifacts": {
        "plan.md": _freshness(root, feature, "plan"),
        "tasks.md": _freshness(root, feature, "tasks"),
    }}


def _reason_key(item: Mapping[str, object]) -> tuple:
    return (
        str(item.get("code", "")), str(item.get("artifact", "")),
        str(item.get("dependency", "")), tuple(item.get("inputs", ())),
    )


class ReadFailure(NamedTuple):
    kind: str
    detail: str


def _readiness_guard_snapshot(root: Path, feature: Path, *, task_only: bool = False) -> dict[str, object]:
    snapshot: dict[str, object] = {}

    def capture(path: Path, boundary: Path) -> bytes | ReadFailure | None:
        content: bytes | ReadFailure | None
        try:
            content = _read_file(path, boundary, optional=True)
        except (OSError, RuntimeError, ValueError) as error:
            content = ReadFailure(type(error).__name__, str(error))
        snapshot[portable_identity(path.relative_to(root))] = content
        return content

    def capture_record(operation: EvidenceOperation) -> bytes | ReadFailure | None:
        path = _record_location(root, feature, operation)
        try:
            return capture(_record_path(root, feature, operation), root)
        except (OSError, RuntimeError, ValueError) as error:
            issue = ReadFailure(type(error).__name__, str(error))
            snapshot[portable_identity(path.relative_to(root))] = issue
            return issue

    capture(feature / "spec.md", feature)
    tasks = capture(feature / "tasks.md", feature)
    if task_only:
        return snapshot
    plan = capture(feature / "plan.md", feature)
    capture(root / CONSTITUTION, root)
    for operation, output in (("plan", plan), ("tasks", tasks)):
        if output is not None:
            baseline = capture_record(operation)
            if baseline is None:
                capture(_legacy_record_path(root, feature, operation), root)
    capture_record("analyze")
    for name in DESIGN_DOCS:
        capture(feature / name, feature)

    contracts_key = portable_identity(feature.relative_to(root) / CONTRACTS)
    try:
        contracts = _contract_paths(feature)
        snapshot[contracts_key] = None if contracts is None else tuple(contracts)
        if contracts is not None:
            def fail(error: OSError) -> None:
                raise error

            for folder, dirs, files in os.walk(
                feature / CONTRACTS, topdown=True, followlinks=False, onerror=fail
            ):
                dirs.sort()
                for name in sorted(files):
                    capture(Path(folder) / name, feature)
    except (OSError, RuntimeError, ValueError) as error:
        snapshot[contracts_key] = ReadFailure(type(error).__name__, str(error))
    return snapshot


def _hidden_by_gap(scope: ProjectScope, identity: str) -> bool:
    key = identity.casefold()
    return any(
        key == gap or key.startswith(gap + "/") or gap.startswith(key + "/")
        for gap in (location.casefold() for location in scope.gaps)
    )


def _target_issue(scope: ProjectScope, identity: str) -> str | None:
    for issue in scope.issues:
        feature = issue.get("feature")
        if feature is not None and feature.casefold() == identity.casefold():
            return issue["code"]
    if _hidden_by_gap(scope, identity):
        return "discovery_failed"
    if identity not in scope.specs:
        return "spec_not_indexed"
    return None


def _target_result(identity: str, outcome: str, reasons: list[dict]) -> dict:
    ordered = sorted(reasons, key=_reason_key)
    return {
        "feature": identity, "outcome": outcome,
        "reasons": ordered,
        "diagnostics": [_status_diagnostic(reason) for reason in ordered],
    }


def _requested_identities(root: Path, payload: Mapping[str, object]) -> list[str]:
    if set(payload) == {"feature_dir"}:
        selected = payload["feature_dir"]
        if not isinstance(selected, str) or not Path(selected).is_absolute():
            raise ValueError("Select a feature or supply exact project-relative spec IDs.")
        try:
            relative = Path(selected).relative_to(root)
        except ValueError as error:
            raise ValueError("Select a feature inside the project or supply exact spec IDs.") from error
        identities = [portable_identity(relative)]
    elif set(payload) == {"spec_ids"}:
        values = payload["spec_ids"]
        if not isinstance(values, list) or not values or any(not isinstance(item, str) for item in values):
            raise ValueError("Supply a nonempty list of exact project-relative spec IDs.")
        identities = list(dict.fromkeys(values))
    else:
        raise ValueError("Supply either the native feature directory or exact spec IDs, not both.")
    return identities


def _status_diagnostic(reason: Mapping[str, object]) -> str:
    remedies = {
        "artifact_missing": "restore or regenerate the required artifact with verified authoring.",
        "artifact_stale": "regenerate the artifact after reviewing its changed inputs.",
        "artifact_unknown": "verify the evidence or rerun the normal measured authoring flow.",
        "artifact_read_failed": "repair file access and rerun Status.",
        "no_unchecked_tasks": "review implementation completion; Ready requires an unchecked task.",
        "tasks_unverified": "repair UTF-8 task content and close literal fences or comments.",
        "dependency_missing": "correct the full project-relative dependency ID or add the required spec.",
        "dependency_ambiguous": "resolve the colliding spec identities before rerunning Status.",
        "dependency_cycle": "remove the dependency cycle.",
        "dependency_draft": "bring the Draft prerequisite to Ready or Completed.",
        "dependency_not_ready": "run Status on that prerequisite and resolve its readiness blockers.",
        "dependency_unverified": "repair discovery or prerequisite evidence and rerun.",
        "invalid_dependency_declaration": "use a Depends on list of relative Markdown links in the spec header.",
        "spec_changed": "review concurrent changes, then rerun Status.",
        "status_write_failed": "repair write access or concurrent edits, then rerun Status.",
        "readiness_inputs_changed": "review concurrent artifact or evidence edits, then rerun Status.",
        "readiness_inputs_unverified": "repair access to readiness artifacts and evidence, then rerun Status.",
        "invalid_project": "run Status from the initialized project.",
        "invalid_spec_locations": "repair Factory spec-locations.json and rerun Status.",
        "invalid_spec_id": "use an exact canonical project-relative feature directory ID.",
        "spec_not_indexed": "check the exact ID and the configured Factory spec locations.",
        "discovery_failed": "check the configured Factory spec locations and permissions.",
        "spec_unreadable": "restore read access to spec.md.",
        "status_unverified": "verify that spec.md has a single recognized Status field.",
        "ambiguous_spec_identity": "resolve the colliding feature directory identities.",
        "baseline_missing": "regenerate this artifact with the measured authoring flow.",
        "baseline_mismatch": "regenerate this artifact after reviewing its contents and evidence.",
        "analysis_missing": "run Analyze with the Factory evidence hook.",
        "analysis_stale": "run Analyze against the current artifacts.",
        "analysis_findings": "resolve the critical and high findings and rerun Analyze.",
        "analysis_unreadable": "repair or regenerate the Analyze evidence.",
        "clarification_marker": "resolve the outstanding clarification.",
        "clarification_unverified": "restore readable UTF-8 content and close literal fences or comments.",
        "tasks_complete": "all tasks are checked.",
        "implementation_in_progress": "checked and unchecked tasks remain.",
        "readiness_verified": "all readiness rules passed.",
    }
    details = []
    for key in ("artifact", "dependency", "inputs", "detail"):
        value = reason.get(key)
        if isinstance(value, str):
            details.append(value)
        elif isinstance(value, list):
            details.extend(str(item) for item in value)
    code = str(reason["code"])
    context = f" ({', '.join(details)})" if details else ""
    rule = reason.get("rule")
    prefix = f"{rule}: " if rule else ""
    return f"{prefix}{code.replace('_', ' ').capitalize()}{context}; {remedies[code]}"


def update_status(spec_path, target):
    """Apply target to exactly one recognized Status line or return an explicit result."""
    if not isinstance(target, str) or target not in ALLOWED_STATUSES:
        allowed = ", ".join(sorted(ALLOWED_STATUSES))
        return _error(f"Unsupported target {target!r}; expected one of: {allowed}.")

    path = Path(spec_path)
    try:
        original = path.read_bytes()
    except OSError as error:
        return _error(f"Cannot read spec {path}: {error}")

    value, diagnostic = _status_value(original)
    if value is None:
        return _skipped(f"{diagnostic}; the spec was left unchanged.")
    current_bytes = original[value]
    try:
        current = current_bytes.decode("ascii")
    except UnicodeDecodeError:
        current = None
    if current not in ALLOWED_STATUSES:
        display_value = current_bytes.decode("utf-8", errors="replace")
        return _skipped(
            f"Unrecognized Status value {display_value!r}; the spec was left unchanged."
        )
    if current == target:
        return {
            "status": "already_matching",
            "target": target,
            "message": f"Status is already {target}.",
        }

    replacement = original[:value.start] + target.encode("ascii") + original[value.stop:]
    result = _replace_bytes(path, original, replacement)
    if result is not None:
        return result
    return {
        "status": "updated",
        "target": target,
        "message": f"Status updated to {target}.",
    }


def _strip_comments(line: bytes, in_comment: bool) -> tuple[bytes, bool]:
    if in_comment:
        if b"-->" not in line:
            return b"", True
        line = line.split(b"-->", 1)[1]
    while b"<!--" in line:
        before, after = line.split(b"<!--", 1)
        if b"-->" not in after:
            return before, True
        line = before + after.split(b"-->", 1)[1]
    return line, False


def _closes_fence(line: bytes, fence: bytes) -> bool:
    stripped = line.lstrip(b" \t")
    marker = stripped.rstrip(b" \t")
    return (len(line) - len(stripped) <= 3 and len(marker) >= len(fence)
            and not marker.strip(fence[:1]))


def _visible_lines(content: bytes) -> tuple[list[bytes], bool]:
    if b"\0" in content:
        return [], False
    try:
        text = content.decode("utf-8")
    except UnicodeError:
        return [], False
    lines = []
    fence = None
    in_comment = False
    quote_paragraph = False
    quote_fence = None
    quote_comment = False
    for raw_line in text.splitlines():
        line = raw_line.encode("utf-8")
        if fence is not None:
            if _closes_fence(line, fence):
                fence = None
            continue
        if in_comment:
            if b"-->" not in line:
                continue
            line = line.split(b"-->", 1)[1]
            in_comment = False
        explicit_quote = BLOCK_QUOTE.match(line)
        if not explicit_quote:
            stripped = line.lstrip(b" \t")
            # CommonMark allows the quote prefix to be omitted on paragraph continuations.
            if quote_paragraph and stripped and not PARAGRAPH_BREAK.match(stripped):
                continue
            line, in_comment = _strip_comments(line, in_comment)
            explicit_quote = BLOCK_QUOTE.match(line)
        if explicit_quote:
            quote_content = line[explicit_quote.end():]
            while nested := BLOCK_QUOTE.match(quote_content):
                quote_content = quote_content[nested.end():]
            if quote_fence is not None:
                if _closes_fence(quote_content, quote_fence):
                    quote_fence = None
                continue
            while item := LIST_MARKER.match(quote_content):
                quote_content = quote_content[item.end():]
            stripped = quote_content.lstrip(b" \t")
            if quote_comment or stripped.startswith(b"<!--"):
                _, quote_comment = _strip_comments(stripped, quote_comment)
                quote_paragraph = False
                continue
            if start := FENCE_START.match(quote_content):
                quote_fence = start[1]
                quote_paragraph = False
                continue
            if not stripped:
                quote_paragraph = False
            elif len(quote_content) - len(stripped) < 4:
                quote_paragraph = not PARAGRAPH_BREAK.match(stripped) and not (
                    quote_paragraph and SETEXT_UNDERLINE.fullmatch(stripped)
                )
            continue
        quote_paragraph = False
        quote_fence = None
        quote_comment = False
        if start := FENCE_START.match(line):
            fence = start[1]
            continue
        lines.append(line)
    return lines, fence is None and not in_comment


def _inventory_from_bytes(content: bytes) -> tuple[list[bytes], bool]:
    lines, verified = _visible_lines(content)
    return [match[1] for line in lines if (match := TASK_LINE.fullmatch(line))], verified


def _task_inventory(feature: Path) -> tuple[list[bytes], bool]:
    try:
        content = _read_file(feature / "tasks.md", feature)
    except (OSError, RuntimeError, ValueError):
        return [], False
    return _inventory_from_bytes(content) if content is not None else ([], False)


def _dependency_reasons(
    scope: ProjectScope, feature: str, *,
    prerequisite_check: Callable[[str], str | None] | None = None,
    visited: set[str] | None = None,
) -> tuple[list[dict[str, str]], bool]:
    reasons: list[dict[str, str]] = []
    uncertain = False
    collision_ids = {
        issue.get("feature", "") for issue in scope.issues
        if issue.get("code") == "ambiguous_spec_identity"
    }
    unreadable_ids = {
        unicodedata.normalize("NFC", issue.get("feature", "")).casefold()
        for issue in scope.issues
        if issue.get("code") == "spec_unreadable"
    }

    def add(code: str, dependency: str | None = None) -> None:
        reason = {"code": code}
        if dependency is not None:
            reason["dependency"] = dependency
        if reason not in reasons:
            reasons.append(reason)

    def visit(owner: str, path: tuple[str, ...]) -> None:
        nonlocal uncertain
        entry = scope.specs.get(owner)
        if entry is None:
            return
        if entry.dependencies is None:
            uncertain = True
            if owner == feature:
                add("invalid_dependency_declaration", owner)
            else:
                add("dependency_unverified", owner)
            return
        for dependency in entry.dependencies:
            if visited is not None:
                visited.add(dependency)
            if dependency in path:
                add("dependency_cycle", dependency)
                continue
            if unicodedata.normalize("NFC", dependency).casefold() in unreadable_ids:
                uncertain = True
                add("dependency_unverified", dependency)
                continue
            if dependency in collision_ids or any(
                item.casefold() == dependency.casefold() and item != dependency
                for item in collision_ids
            ):
                add("dependency_ambiguous", dependency)
                continue
            target = scope.specs.get(dependency)
            if target is None:
                if _hidden_by_gap(scope, dependency):
                    uncertain = True
                    add("dependency_unverified", dependency)
                else:
                    add("dependency_missing", dependency)
                continue
            if _hidden_by_gap(scope, dependency):
                uncertain = True
                add("dependency_unverified", dependency)
                continue
            target_status = target.status
            if target_status == "Draft":
                add("dependency_draft", dependency)
                continue
            if target_status not in {"Ready", "Completed"}:
                uncertain = True
                add("dependency_unverified", dependency)
                continue
            if prerequisite_check is not None:
                code = prerequisite_check(dependency)
                if code is not None:
                    uncertain |= code == "dependency_unverified"
                    add(code, dependency)
            visit(dependency, path + (dependency,))

    visit(feature, (feature,))
    reasons.sort(key=lambda item: (item["code"], item.get("dependency", "")))
    return reasons, uncertain


def _guarded_status(
    path: Path, content: bytes, target: str, verify: Callable[[], None] | None = None
) -> dict:
    value, diagnostic = _status_value(content)
    if value is None:
        return _skipped(f"{diagnostic}; the spec was left unchanged.")
    if content[value] == target.encode("ascii"):
        return {"status": "already_matching", "target": target, "message": f"Status is already {target}."}
    if content[value] not in {b"Draft", b"Ready", b"Completed"}:
        return _skipped("The indexed spec has an unrecognized Status value.")
    replacement = content[:value.start] + target.encode("ascii") + content[value.stop:]
    error = _replace_bytes(path, content, replacement, verify)
    if error is not None:
        return error
    try:
        if _existing_bytes(path) != replacement:
            return _error(f"Could not confirm the Status write to {path}: the resulting bytes differ.")
    except OSError as error:
        return _error(f"Could not confirm the Status write to {path}: {error}")
    return {"status": "updated", "target": target, "message": f"Status updated to {target}."}


INCONCLUSIVE_CODES = frozenset({
    "artifact_read_failed", "tasks_unverified", "analysis_unreadable",
    "invalid_dependency_declaration", "dependency_unverified", "readiness_inputs_changed",
    "clarification_unverified",
})


def _analyze_snapshot(root: Path, feature: Path, *, deliver: bool = False) -> Snapshot:
    fingerprints, buffers, issues = {}, {}, []
    for name in ANALYZE_INPUTS:
        try:
            content = _read_file(feature / name, feature, optional=True)
            if content is None:
                raise ValueError(f"{name} is missing.")
            if b"\0" in content:
                raise ValueError("Expected UTF-8 text without NUL bytes.")
            text = content.decode("utf-8")
            fingerprints[name] = _fingerprint(content, spec=name == "spec.md")
            if deliver:
                buffers[name] = text
        except (OSError, RuntimeError, ValueError) as error:
            issues.append(f"{name}: {error}")
    return Snapshot(fingerprints, buffers, issues)


def _analyze_reason(root: Path, feature: Path, raw: object) -> dict | None:
    if raw is None:
        return {"rule": "R6", "code": "analysis_missing"}
    if not isinstance(raw, bytes):
        return {"rule": "R6", "code": "analysis_unreadable", "detail": str(raw)}
    try:
        record = json.loads(raw)
        if (
            not isinstance(record, dict) or type(record.get("version")) is not int
            or record["version"] != BASELINE_VERSION or record.get("operation") != "analyze"
            or record.get("feature") != portable_identity(feature.relative_to(root))
        ):
            raise ValueError("Invalid Analyze record identity or format.")
        critical, high = (_finding_count(record, key) for key in ("critical", "high"))
        inputs = record.get("inputs")
        if not isinstance(inputs, dict) or set(inputs) != set(ANALYZE_INPUTS) or not all(
            _is_digest(value) for value in inputs.values()
        ):
            raise ValueError("Analyze record is missing verified inputs.")
    except ValueError as error:
        return {"rule": "R6", "code": "analysis_unreadable", "detail": str(error)}
    current = _analyze_snapshot(root, feature)
    if critical or high:
        return {"rule": "R6", "code": "analysis_findings", "detail": f"{critical} critical, {high} high"}
    changed = sorted(name for name, value in current.fingerprints.items() if inputs[name] != value)
    if changed:
        return {"rule": "R6", "code": "analysis_stale", "inputs": changed}
    if current.issues:
        return {"rule": "R6", "code": "analysis_unreadable", "detail": "; ".join(current.issues)}
    return None


class Observation(NamedTuple):
    phase_status: str | None
    reasons: list[dict]
    inputs: dict[str, object]


def _observe_status(root: Path, entry: SpecEntry) -> Observation:
    prefix = entry.identity + "/"
    before = _readiness_guard_snapshot(root, entry.directory, task_only=True)
    task_content = before[prefix + "tasks.md"]
    tasks, verified = _inventory_from_bytes(task_content) if isinstance(task_content, bytes) else ([], False)
    phase_status = None
    reasons: list[dict] = []
    if verified and tasks and b" " not in tasks:
        phase_status = "Completed"
        reasons.append({"rule": "P2", "code": "tasks_complete"})
    elif verified and b" " in tasks and any(task != b" " for task in tasks) and entry.status != "Draft":
        phase_status = "Ready"
        reasons.append({"rule": "FR-004a", "code": "implementation_in_progress"})
    if not phase_status:
        extended = _readiness_guard_snapshot(root, entry.directory)
        if any(extended.get(name) != content for name, content in before.items()):
            return Observation(None, [{"rule": "write", "code": "readiness_inputs_changed"}], {})
        before = extended
        for operation, existence, freshness in (("plan", "R1", "R2"), ("tasks", "R3", "R4")):
            artifact = operation + ".md"
            result = _freshness(root, entry.directory, operation, detailed=True)
            state = result["state"]
            if state == "missing":
                reasons.append({"rule": existence, "code": "artifact_missing", "artifact": artifact})
            elif state == "stale":
                reasons.append({"rule": freshness, "code": "artifact_stale", "artifact": artifact,
                                "inputs": result["changed_inputs"]})
            elif state == "unknown":
                detail = result["reason"]
                records = [before.get(portable_identity(path.relative_to(root))) for path in (
                    _record_location(root, entry.directory, operation),
                    _legacy_record_path(root, entry.directory, operation),
                )]
                code = ("artifact_read_failed" if result["operational"] or any(
                    isinstance(value, ReadFailure) for value in (before[prefix + artifact], *records)
                ) else "baseline_missing" if all(value is None for value in records) else "baseline_mismatch")
                reasons.append({"rule": freshness, "code": code, "artifact": artifact, "detail": detail})
        if task_content is not None and not verified:
            reasons.append({"rule": "R5", "code": "tasks_unverified"})
        elif verified and b" " not in tasks:
            reasons.append({"rule": "R5", "code": "no_unchecked_tasks"})
        analyze_key = portable_identity(_record_location(root, entry.directory, "analyze").relative_to(root))
        analyze = _analyze_reason(root, entry.directory, before[analyze_key])
        if analyze is not None:
            reasons.append(analyze)
        for name, content in before.items():
            if not name.startswith(prefix):
                continue
            artifact = name[len(prefix):]
            if artifact == "contracts" and isinstance(content, ReadFailure):
                reasons.append({"rule": "R9", "code": "clarification_unverified",
                                "artifact": artifact, "detail": content.detail})
            if artifact not in {"spec.md", "plan.md", "tasks.md", *DESIGN_DOCS} and not artifact.startswith(CONTRACTS):
                continue
            if content is None:
                continue
            if isinstance(content, bytes):
                lines, verifiable = _visible_lines(content)
                if any(CLARIFICATION_MARKER.search(line) for line in lines):
                    reasons.append({"rule": "R9", "code": "clarification_marker", "artifact": artifact})
                if verifiable:
                    continue
            reasons.append({"rule": "R9", "code": "clarification_unverified", "artifact": artifact})
    after = _readiness_guard_snapshot(root, entry.directory, task_only=phase_status is not None)
    if (before[prefix + "spec.md"] != entry.content
            or any(after.get(name) != content for name, content in before.items())
            or (not phase_status and before.keys() != after.keys())):
        return Observation(None, [{"rule": "write", "code": "readiness_inputs_changed"}], {})
    return Observation(phase_status, reasons, before)


def evaluate_status(root: Path, payload: Mapping[str, object]) -> list[dict]:
    identities = _requested_identities(root, payload)
    named = set(identities)

    def result(identity: str, outcome: str, reasons: list[dict], previous=None, current=None) -> dict:
        return {
            **_target_result(identity, outcome, reasons),
            "previous": previous, "status": current,
            "role": "target" if identity in named else "dependent",
        }

    try:
        scope = discover_specs(root)
    except (OSError, RuntimeError, ValueError) as error:
        code = "invalid_spec_locations" if isinstance(error, InvalidSpecLocations) else "invalid_project"
        return [result(key, "inconclusive", [{"rule": "P1", "code": code, "detail": str(error)}])
                for key in identities]

    original = {key: entry.status for key, entry in scope.specs.items()}
    reverse: dict[str, set[str]] = {}
    for identity, entry in scope.specs.items():
        for prerequisite in entry.dependencies or ():
            reverse.setdefault(prerequisite, set()).add(identity)
    outcomes: dict[str, dict] = {}
    observations: dict[str, Observation] = {}
    failed: set[str] = set()
    pending = set(identities)

    def observe(identity: str) -> Observation:
        if identity not in observations:
            observations[identity] = _observe_status(root, scope.specs[identity])
        return observations[identity]

    def dependency_check(identity: str) -> str | None:
        if identity in failed:
            return "dependency_unverified"
        observation = observe(identity)
        if observation.phase_status is not None:
            return None
        if any(reason["code"] not in INCONCLUSIVE_CODES for reason in observation.reasons):
            return "dependency_not_ready"
        return "dependency_unverified" if observation.reasons else None

    def ordered(root_ids: set[str]) -> list[str]:
        order: list[str] = []
        seen: set[str] = set()
        def visit(identity: str) -> None:
            if identity in seen:
                return
            seen.add(identity)
            entry = scope.specs.get(identity)
            if entry is not None:
                for prerequisite in sorted(entry.dependencies or ()):
                    visit(prerequisite)
            if identity in root_ids:
                order.append(identity)
        for identity in sorted(root_ids):
            visit(identity)
        return order

    while pending:
        batch, pending = pending, set()
        for identity in ordered(batch):
            if identity in failed:
                continue
            issue = (_target_issue(scope, identity) if _relative_identity(identity)
                     and portable_identity(identity) == identity else "invalid_spec_id")
            if issue:
                outcomes[identity] = result(identity, "inconclusive", [{"rule": "P1", "code": issue}])
                continue
            entry = scope.specs[identity]
            observation = observe(identity)
            related: set[str] = set()
            reasons = list(observation.reasons)
            desired = observation.phase_status
            if desired is None and observation.inputs:
                dependency_reasons, _ = _dependency_reasons(
                    scope, identity, prerequisite_check=dependency_check, visited=related
                )
                reasons.extend({**reason, "rule": "R7" if reason["code"] == "invalid_dependency_declaration"
                                and reason.get("dependency") == identity else "R8"}
                               for reason in dependency_reasons)
                for reason in reasons:
                    if reason["rule"] == "R7":
                        reason["detail"] = entry.dependency_issue
                if any(reason["code"] not in INCONCLUSIVE_CODES for reason in reasons):
                    desired = "Draft"
                elif not reasons:
                    desired = "Ready"
                    reasons.append({"rule": "R1-R9", "code": "readiness_verified"})
            if desired is None:
                outcomes[identity] = result(identity, "inconclusive", reasons, original[identity], entry.status)
                continue
            if desired != entry.status:
                def verify() -> None:
                    current = _scan_specs(root, {identity, *related})
                    if current.additional_roots != scope.additional_roots:
                        raise ValueError("Discovery scope changed during evaluation.")
                    for key in {identity, *related}:
                        if current.specs.get(key) != scope.specs.get(key) or (
                            _target_issue(current, key) != _target_issue(scope, key)
                        ):
                            raise ValueError(f"{key} changed during evaluation.")
                        if key in observations:
                            inputs = observations[key].inputs
                            actual = _readiness_guard_snapshot(
                                root, scope.specs[key].directory, task_only=observations[key].phase_status is not None,
                            )
                            if any(actual.get(name) != value for name, value in inputs.items()) or (
                                observations[key].phase_status is None and inputs.keys() != actual.keys()
                            ):
                                raise ValueError(f"Evidence for {key} changed during evaluation.")

                write = _guarded_status(entry.path, entry.content, desired, verify)
                if write["status"] != "updated":
                    failed.add(identity)
                    code = "readiness_inputs_changed" if "changed during" in write["message"] else "status_write_failed"
                    outcomes[identity] = result(identity, "inconclusive", [
                        *reasons, {"rule": "write", "code": code, "detail": write["message"]},
                    ], original[identity])
                    continue
                value, _ = _status_value(entry.content)
                assert value is not None
                replacement = entry.content[:value.start] + desired.encode("ascii") + entry.content[value.stop:]
                scope.specs[identity] = entry._replace(content=replacement, status=desired)
                observations.pop(identity, None)
                dependents = list(reverse.get(identity, ()))
                seen = {identity}
                while dependents:
                    key = dependents.pop()
                    if key not in seen:
                        seen.add(key)
                        pending.add(key)
                        dependents.extend(reverse.get(key, ()))
            outcome = "corrected" if desired != original[identity] else "unchanged"
            outcomes[identity] = result(identity, outcome, reasons, original[identity], desired)
    return [outcomes[key] for key in identities] + [
        outcomes[key] for key in sorted(outcomes.keys() - named)
        if outcomes[key]["outcome"] == "corrected" or key in failed
    ]


def _finding_count(payload: Mapping[str, object], key: str) -> int:
    value = payload.get(key)
    if type(value) is not int or value < 0:
        raise ValueError(f"No verified {key} finding count.")
    return value


def publish_analysis(root: Path, feature: Path, attempt: object, receipt: object) -> dict:
    try:
        active_id = _attempt_id(attempt)
        if (not isinstance(receipt, dict) or receipt.get("attempt_id") != active_id
                or receipt.get("operation") != "analyze" or receipt.get("feature_key") != _feature_key(feature)):
            raise ValueError("No matching Analyze receipt for this attempt and feature.")
        counts = {key: _finding_count(receipt, key) for key in ("critical", "high")}
        consumed = receipt.get("consumed_inputs")
        path = _record_path(root, feature, "analyze")

        def verify() -> None:
            snapshot = _analyze_snapshot(root, feature)
            if snapshot.issues or consumed != snapshot.fingerprints:
                raise ValueError("Current Analyze inputs could not be verified against the receipt."
                                 + (" " + "; ".join(snapshot.issues) if snapshot.issues else ""))
            if path != _record_path(root, feature, "analyze"):
                raise ValueError("Analyze record path changed during publication.")

        verify()
        previous = _read_file(path, root, optional=True)
        record = {"version": BASELINE_VERSION, "feature": portable_identity(feature.relative_to(root)),
                  "operation": "analyze", "inputs": consumed, **counts}
        path.parent.mkdir(parents=True, exist_ok=True)
        updated = (json.dumps(record, sort_keys=True) + "\n").encode("ascii")
        if updated != previous:
            error = _replace_bytes(path, previous, updated, verify)
            if error is not None:
                return error
    except (OSError, RuntimeError, ValueError) as error:
        return _skipped(f"No Analyze record written: {error}")
    return {"status": "recorded", "message": "Verified Analyze record is available."}


def complete_command(root: Path, payload: Mapping[str, object]) -> dict:
    if set(payload) - {"feature_dir", "outcome", "operation", "attempt_id", "receipt"}:
        raise ValueError("Unexpected command completion fields.")
    if payload.get("outcome") not in ("completed", "failed"):
        raise ValueError("Completion requires a verified completed or failed command.")
    feature = _feature(payload.get("feature_dir"))
    _within(feature, root)
    evidence = None
    if payload["outcome"] == "completed" and payload.get("operation") is not None:
        operation = _evidence_operation(payload["operation"])
        if operation == "analyze":
            evidence = publish_analysis(root, feature, payload.get("attempt_id"), payload.get("receipt"))
        else:
            evidence = publish_baseline(root, feature, operation, payload.get("attempt_id"), payload.get("receipt"))
    result = {"status": "ok", "specs": evaluate_status(root, {"feature_dir": str(feature)})}
    if evidence is not None:
        result["evidence"] = evidence
    return result


def _run_mode(mode: str, root: Path, payload: Mapping[str, object]) -> dict:
    if mode == "begin":
        return begin_attempt(payload)
    if mode == "read":
        return measure_inputs(root, payload)
    if mode == "measure":
        return measure_output(payload)
    if mode == "evaluate":
        return {"status": "ok", "specs": evaluate_status(root, payload)}
    if mode == "complete":
        return complete_command(root, payload)
    raise ValueError(f"Unknown status helper mode: {mode}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("begin", "read", "measure", "evaluate", "complete"))
    args = parser.parse_args(argv)

    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        if not isinstance(payload, dict):
            raise ValueError("Expected one JSON object on standard input.")
        result = _run_mode(args.mode, Path.cwd().resolve(), payload)
    except (OSError, RuntimeError, ValueError) as error:
        result = _error(str(error))
    print(json.dumps(result))
    return 1 if result["status"] in {"error", "skipped"} else 0


if __name__ == "__main__":
    sys.exit(main())

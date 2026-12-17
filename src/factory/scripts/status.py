"""Private helper for Factory lifecycle decisions and artifact freshness."""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
import unicodedata
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict


ALLOWED_STATUSES = frozenset({"Draft", "Ready", "Completed"})
STATUS_MARKER = b"**Status**:"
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
Operation = Literal["plan", "tasks"]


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
    candidates = []
    offset = 0
    frontmatter = False
    first_content = True
    for line in content.splitlines(keepends=True):
        body, _ = _line_parts(line)
        if offset == 0 and body == b"---":
            frontmatter = True
        elif frontmatter:
            frontmatter = body not in {b"---", b"..."}
        elif body.strip():
            heading = HEADING.match(body)
            if heading and not (first_content and heading[1] == b"#"):
                break
            if body.lstrip().startswith((b"```", b"~~~")):
                break
            if body.startswith(STATUS_MARKER):
                candidates.append((offset, STATUS_LINE.fullmatch(body)))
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
    except (OSError, ValueError) as error:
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
        if (
            not item
            or "\\" in item
            or item.startswith("/")
            or re.match(r"^[A-Za-z]:", item)
            or any(part in {"", ".", ".."} for part in item.split("/"))
        ):
            raise InvalidSpecLocations(f"Invalid project-relative spec root: {item!r}.")
        canonical = portable_identity(item)
        if canonical not in normalized:
            normalized.append(canonical)
    return tuple(normalized)


def _dependency_declaration(content: bytes) -> tuple[tuple[str, ...] | None, str]:
    lines = []
    frontmatter = False
    first_content = True
    for line in content.splitlines():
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
        match = re.fullmatch(rb"\*\*Depends on\*\*: (.+)", line)
        if match:
            lines.append(match[1])
    if not lines:
        return (), ""
    if len(lines) != 1:
        return None, "Repeated Depends on declarations."
    try:
        value = json.loads(lines[0].decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None, "Depends on must be one JSON array of project-relative spec directories."
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        return None, "Depends on must be one JSON array of project-relative spec directories."
    for item in value:
        if (
            not item
            or "\\" in item
            or item.startswith("/")
            or re.match(r"^[A-Za-z]:", item)
            or any(part in {"", ".", ".."} for part in item.split("/"))
        ):
            return None, f"Invalid dependency directory ID: {item!r}."
    return tuple(dict.fromkeys(portable_identity(item) for item in value)), ""


def discover_specs(root: Path) -> ProjectScope:
    try:
        root = root.resolve(strict=True)
    except OSError as error:
        raise ValueError(f"Cannot resolve initialized project root: {error}") from error
    specify = root / ".specify"
    if not specify.is_dir() or _is_link(specify):
        raise ValueError("Revalidation requires the initialized project root.")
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
                if _is_link(child):
                    discovery_failure(portable_identity(child.relative_to(root)))
                else:
                    kept_dirs.append(name)
            dirs[:] = sorted(kept_dirs)
            if "spec.md" not in files:
                continue
            spec_path = current / "spec.md"
            identity = portable_identity(current.relative_to(root))
            try:
                if _is_link(spec_path):
                    discovery_failure(identity)
                    continue
                exact_path = spec_path.resolve(strict=True)
                if not exact_path.is_relative_to(root) or not stat.S_ISREG(exact_path.stat().st_mode):
                    discovery_failure(identity)
                    continue
                if exact_path in physical_paths:
                    continue
                physical_paths.add(exact_path)
            except (OSError, RuntimeError, ValueError):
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
            dependencies, dependency_issue = _dependency_declaration(content)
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


def _record_path(root: Path, feature: Path, operation: Operation) -> Path:
    identity = portable_identity(feature.relative_to(root))
    path = root / ".specify" / "factory" / "freshness-v2" / _sha256(identity.encode("utf-8")) / f"{operation}.json"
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
            "operation": _operation(payload.get("operation"))}


def measure_inputs(root: Path, payload: Mapping[str, object]) -> dict:
    operation = _operation(payload.get("operation"))
    attempt = _attempt_id(payload.get("attempt_id"))
    feature = _feature(payload.get("feature_dir"))
    snapshot = _snapshot(root, feature, operation, deliver=True)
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


def _add_reason(reasons: list[dict], reason: dict) -> None:
    if reason not in reasons:
        reasons.append(reason)


def _local_readiness(root: Path, entry: SpecEntry) -> tuple[list[dict], bool, bool]:
    reasons: list[dict] = []
    uncertain = False
    operational = False
    artifact_states = {}
    for operation in ("plan", "tasks"):
        artifact = f"{operation}.md"
        result = _freshness(root, entry.directory, operation, detailed=True)
        artifact_states[operation] = result["state"]
        if result["state"] == "missing":
            _add_reason(reasons, {"code": "artifact_missing", "artifact": artifact})
        elif result["state"] == "stale":
            _add_reason(reasons, {
                "code": "artifact_stale", "artifact": artifact,
                "inputs": result.get("changed_inputs", []),
            })
        elif result["state"] == "unknown":
            code = "artifact_read_failed" if result.get("operational") else "artifact_unknown"
            _add_reason(reasons, {"code": code, "artifact": artifact})
            uncertain = True
            operational |= code == "artifact_read_failed"
    if artifact_states["tasks"] != "missing":
        entries, verified = _task_inventory(entry.directory)
        if not verified:
            _add_reason(reasons, {"code": "tasks_unverified"})
            uncertain = True
        elif b" " not in entries:
            _add_reason(reasons, {"code": "no_unchecked_tasks"})
    return reasons, uncertain, operational


def _readiness_guard_snapshot(root: Path, feature: Path) -> dict[str, object]:
    snapshot: dict[str, object] = {}

    def capture(path: Path, boundary: Path) -> bytes | None:
        content = _read_file(path, boundary, optional=True)
        snapshot[portable_identity(path.relative_to(root))] = content
        return content

    capture(feature / "spec.md", feature)
    plan = capture(feature / "plan.md", feature)
    tasks = capture(feature / "tasks.md", feature)
    capture(root / CONSTITUTION, root)
    for operation, output in (("plan", plan), ("tasks", tasks)):
        if output is not None:
            baseline = capture(_record_path(root, feature, operation), root)
            if baseline is None:
                capture(_legacy_record_path(root, feature, operation), root)
    for name in DESIGN_DOCS:
        capture(feature / name, feature)

    contracts = _contract_paths(feature)
    snapshot[portable_identity(feature.relative_to(root) / CONTRACTS)] = (
        None if contracts is None else tuple(contracts)
    )
    if contracts is not None:
        directory = feature / CONTRACTS
        def fail(error: OSError) -> None:
            raise error

        for folder, dirs, files in os.walk(
            directory, topdown=True, followlinks=False, onerror=fail
        ):
            dirs.sort()
            for name in sorted(files):
                path = Path(folder) / name
                capture(path, feature)
    return snapshot


def _run_revalidation(root: Path) -> tuple[dict, int, list[str]]:
    try:
        scope = discover_specs(root)
    except (OSError, RuntimeError, ValueError) as error:
        configuration = isinstance(error, InvalidSpecLocations)
        code = "invalid_spec_locations" if configuration else "invalid_project"
        result = {
            "schema_version": 1, "status": "failed", "specs": [],
            "issues": [{"code": code}],
        }
        return result, 2, [str(error)]

    issues = [dict(issue) for issue in scope.issues]
    initial_ready = {
        identity for identity, entry in scope.specs.items() if entry.status == "Ready"
    }
    statuses = {identity: entry.status for identity, entry in scope.specs.items()}
    known_content = {identity: entry.content for identity, entry in scope.specs.items()}
    local = {}
    readiness_inputs: dict[str, dict[str, object] | None] = {}
    unverified_ready: set[str] = set()
    diagnostics = []
    for identity in sorted(initial_ready):
        entry = scope.specs[identity]
        try:
            before = _readiness_guard_snapshot(root, entry.directory)
            local[identity] = _local_readiness(root, entry)
            after = _readiness_guard_snapshot(root, entry.directory)
            readiness_inputs[identity] = after
            if before != after:
                _add_reason(local[identity][0], {"code": "readiness_inputs_changed"})
                local[identity] = (local[identity][0], True, True)
                readiness_inputs[identity] = None
        except (OSError, RuntimeError, ValueError) as error:
            local[identity] = _local_readiness(root, entry)
            _add_reason(local[identity][0], {"code": "readiness_inputs_unverified"})
            local[identity] = (local[identity][0], True, True)
            readiness_inputs[identity] = None
            diagnostics.append(f"{identity}: readiness inputs could not be verified ({error}).")
        if local[identity][1] or local[identity][2]:
            unverified_ready.add(identity)
        for reason in local[identity][0]:
            if reason["code"] == "artifact_read_failed":
                diagnostics.append(f"{identity}: could not read or verify {reason['artifact']}.")
            elif reason["code"] == "tasks_unverified":
                diagnostics.append(f"{identity}: tasks.md cannot establish a verified task count.")

    outcomes: dict[str, dict] = {}
    attempted: set[str] = set()
    while True:
        changed = False
        for identity in sorted(initial_ready - attempted):
            entry = scope.specs[identity]
            local_reasons, _, _ = local[identity]
            dependency_reasons, _ = _dependency_reasons(
                scope, identity, statuses, unverified_ready
            )
            definite_local = [
                reason for reason in local_reasons
                if reason["code"] in {"artifact_missing", "artifact_stale", "no_unchecked_tasks"}
            ]
            definite = [
                reason for reason in dependency_reasons
                if reason["code"] not in {"dependency_unverified", "invalid_dependency_declaration"}
            ]
            definite_reasons = local_reasons + definite
            if not definite_local and not definite:
                continue

            def verify_snapshot() -> None:
                for spec_id, indexed in scope.specs.items():
                    if _existing_bytes(indexed.path) != known_content[spec_id]:
                        raise ValueError("A spec changed during readiness revalidation.")
                expected_inputs = readiness_inputs.get(identity)
                if expected_inputs is None or _readiness_guard_snapshot(
                    root, entry.directory
                ) != expected_inputs:
                    raise ValueError("Readiness inputs changed during revalidation.")

            status_bytes = known_content[identity]
            result = _guarded_status(entry.path, status_bytes, "Draft", verify_snapshot)
            attempted.add(identity)
            if result["status"] in {"updated", "already_matching"}:
                value, _ = _status_value(status_bytes)
                if value is not None:
                    known_content[identity] = (
                        status_bytes[:value.start] + b"Draft" + status_bytes[value.stop:]
                    )
                statuses[identity] = "Draft"
                unverified_ready.discard(identity)
                outcomes[identity] = {
                    "feature": identity, "outcome": "demoted",
                    "reasons": sorted(definite_reasons, key=_reason_key),
                }
                changed = True
            else:
                unverified_ready.add(identity)
                code = "spec_changed" if "changed during" in result["message"] else "status_write_failed"
                outcomes[identity] = {
                    "feature": identity, "outcome": "error",
                    "reasons": sorted(
                        definite_reasons + [{"code": code}], key=_reason_key
                    ),
                }
                diagnostics.append(f"{identity}: Status could not be safely changed to Draft.")
        if not changed:
            break

    for identity in sorted(initial_ready - outcomes.keys()):
        local_reasons, local_uncertain, operational = local[identity]
        dependency_reasons, dependency_uncertain = _dependency_reasons(
            scope, identity, statuses, unverified_ready
        )
        definite = [
            reason for reason in dependency_reasons
            if reason["code"] not in {"dependency_unverified", "invalid_dependency_declaration"}
        ]
        reasons = local_reasons + dependency_reasons
        if definite:
            # A definite blocker should have been written in the propagation loop.
            outcomes[identity] = {
                "feature": identity, "outcome": "error",
                "reasons": sorted(reasons + [{"code": "status_write_failed"}], key=_reason_key),
            }
        elif local_uncertain or dependency_uncertain or operational:
            outcomes[identity] = {
                "feature": identity,
                "outcome": "error" if operational else "inconclusive",
                "reasons": sorted(reasons, key=_reason_key),
            }
        else:
            outcomes[identity] = {"feature": identity, "outcome": "retained", "reasons": []}

    issues = sorted(
        {json.dumps(item, sort_keys=True): item for item in issues}.values(),
        key=lambda item: (
            item.get("code", ""), item.get("feature", ""), item.get("location", "")
        ),
    )
    result_specs = [outcomes[key] for key in sorted(outcomes)]
    incomplete = bool(scope.gaps or issues) or any(
        item["outcome"] in {"inconclusive", "error"} for item in result_specs
    )
    result = {
        "schema_version": 1,
        "status": "incomplete" if incomplete else "complete",
        "specs": result_specs,
        "issues": issues,
    }
    remedies = {
        "artifact_missing": "restore or regenerate the required artifact with verified authoring.",
        "artifact_stale": "regenerate the artifact after reviewing its changed inputs.",
        "artifact_unknown": "verify the evidence or rerun the normal measured authoring flow.",
        "artifact_read_failed": "repair file access and rerun revalidation.",
        "no_unchecked_tasks": "review implementation completion; Ready requires an unchecked task.",
        "tasks_unverified": "repair UTF-8 task content and close literal fences or comments.",
        "dependency_missing": "correct the full project-relative dependency ID or add the required spec.",
        "dependency_ambiguous": "resolve the colliding spec identities before revalidation.",
        "dependency_cycle": "remove the dependency cycle.",
        "dependency_draft": "resolve the prerequisite readiness before promoting its dependents.",
        "dependency_unverified": "repair discovery or prerequisite evidence and rerun.",
        "invalid_dependency_declaration": "correct the Depends on JSON array in the spec header.",
        "spec_changed": "review the concurrent spec edit, then rerun revalidation.",
        "status_write_failed": "repair write access or concurrent edits, then rerun revalidation.",
        "readiness_inputs_changed": "review concurrent artifact or evidence edits, then rerun revalidation.",
        "readiness_inputs_unverified": "repair access to readiness artifacts and evidence, then rerun revalidation.",
    }
    for spec_result in result_specs:
        for reason in spec_result["reasons"]:
            remedy = remedies.get(reason["code"])
            if remedy:
                details = ", ".join(
                    reason[key] if isinstance(reason[key], str) else ", ".join(reason[key])
                    for key in ("artifact", "dependency", "inputs") if key in reason
                )
                diagnostics.append(
                    f'{spec_result["feature"]}: {reason["code"]}'
                    + (f" ({details})" if details else "")
                    + f"; {remedy}"
                )
    for issue in issues:
        if issue["code"] == "discovery_failed":
            diagnostics.append(f"Could not inspect {issue['location']}; verify that scope and permissions.")
        elif issue["code"] == "spec_unreadable":
            diagnostics.append(f"{issue['feature']}: spec.md could not be read.")
        elif issue["code"] == "status_unverified":
            diagnostics.append(f"{issue['feature']}: Status could not be verified.")
        elif issue["code"] == "ambiguous_spec_identity":
            diagnostics.append(f"{issue['feature']}: identity collides with another spec.")
    return result, 1 if incomplete else 0, diagnostics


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


def _task_inventory(feature: Path) -> tuple[list[bytes], bool]:
    try:
        content = _read_file(feature / "tasks.md", feature)
        if content is None or b"\0" in content:
            return [], False
        text = content.decode("utf-8")
    except (OSError, RuntimeError, UnicodeError, ValueError):
        return [], False

    entries = []
    fence_char = None
    fence_size = 0
    in_comment = False
    for raw_line in text.splitlines():
        line = raw_line.encode("utf-8")
        if fence_char is not None:
            closing = re.match(rb"^[ \t]{0,3}(" + re.escape(fence_char) + rb"{"
                               + str(fence_size).encode("ascii") + rb",})[ \t]*$", line)
            if closing:
                fence_char = None
            continue
        if in_comment:
            if b"-->" in line:
                line = line.split(b"-->", 1)[1]
                in_comment = False
            else:
                continue
        while b"<!--" in line:
            before, after = line.split(b"<!--", 1)
            if b"-->" in after:
                line = before + after.split(b"-->", 1)[1]
            else:
                line = before
                in_comment = True
                break
        if in_comment:
            continue
        fence = FENCE_START.match(line)
        if fence:
            marker = fence[1]
            fence_char, fence_size = marker[:1], len(marker)
            continue
        if re.match(rb"^[ \t]{0,3}>", line):
            continue
        match = TASK_LINE.fullmatch(line)
        if match:
            entries.append(match[1])
    return entries, fence_char is None and not in_comment


def _task_entries(feature: Path) -> list[bytes]:
    entries, _ = _task_inventory(feature)
    return entries


def _dependency_reasons(
    scope: ProjectScope, feature: str, statuses: Mapping[str, str | None] | None = None,
    unverified_ready: set[str] | None = None,
) -> tuple[list[dict[str, str]], bool]:
    statuses = statuses or {key: entry.status for key, entry in scope.specs.items()}
    unverified_ready = unverified_ready or set()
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

    def hidden_by_gap(dependency: str) -> bool:
        normalized_dependency = dependency.casefold()
        for gap in scope.gaps:
            normalized_gap = gap.casefold()
            if (
                normalized_dependency == normalized_gap
                or normalized_dependency.startswith(normalized_gap + "/")
                or normalized_gap.startswith(normalized_dependency + "/")
            ):
                return True
        return False

    def visit(owner: str, path: tuple[str, ...]) -> None:
        nonlocal uncertain
        entry = scope.specs.get(owner)
        if entry is None:
            return
        if entry.dependencies is None:
            uncertain = True
            add("invalid_dependency_declaration", owner)
            return
        for dependency in entry.dependencies:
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
                if hidden_by_gap(dependency):
                    uncertain = True
                    add("dependency_unverified", dependency)
                else:
                    add("dependency_missing", dependency)
                continue
            if hidden_by_gap(dependency):
                uncertain = True
                add("dependency_unverified", dependency)
                continue
            if dependency in unverified_ready:
                uncertain = True
                add("dependency_unverified", dependency)
                visit(dependency, path + (dependency,))
                continue
            target_status = statuses.get(dependency)
            if target_status == "Draft":
                add("dependency_draft", dependency)
                continue
            if target_status not in {"Ready", "Completed"}:
                uncertain = True
                add("dependency_unverified", dependency)
                continue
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
    return {"status": "updated", "target": target, "message": f"Status updated to {target}."}


def _finding_count(payload: Mapping[str, object], key: str) -> int:
    value = payload.get(key)
    if type(value) is not int or value < 0:
        raise ValueError(f"No verified {key} finding count.")
    return value


def _lifecycle_target(feature: Path, payload: Mapping[str, object]) -> tuple[str | None, str]:
    event = payload.get("event")
    if event in ("after_specify", "after_clarify", "after_plan", "after_tasks"):
        return "Draft", ""
    if event == "after_analyze":
        mode = payload.get("analysis_mode")
        if mode == "graduate-intermediate":
            critical = _finding_count(payload, "critical")
            high = _finding_count(payload, "high")
            if critical or high:
                return "Draft", ""
            return None, "A clean intermediate Graduate analysis does not promote the spec."
        if mode != "standalone":
            return None, "No verified analysis mode."
        if _finding_count(payload, "critical"):
            return "Draft", ""
        if b" " in _task_entries(feature):
            return "Ready", ""
        return None, "No unchecked tasks remain."
    if event == "graduate-finalization":
        readiness = payload.get("readiness")
        if readiness in ("not ready (findings)", "not ready (clarification)"):
            return "Draft", ""
        if readiness != "ready":
            return None, "No verified final Graduate readiness."
        if b" " in _task_entries(feature):
            return "Ready", ""
        return None, "No unchecked tasks remain."
    if event == "after_implement":
        entries, verified = _task_inventory(feature)
        if verified and entries and b" " not in entries:
            return "Completed", ""
        if not verified:
            return None, "The task inventory is not verifiable."
        return None, "Implementation did not verify at least one task and zero unchecked tasks."
    if event == "after_converge":
        if payload.get("tasks_appended") is True:
            return "Ready", ""
        return None, "Convergence did not confirm that tasks were appended."
    return None, "No verified lifecycle event."


def _apply_dependency_gate(
    root: Path, feature: Path, requested: str, current_status: str | None
) -> tuple[str | None, str, Callable[[], None] | None]:
    try:
        scope = discover_specs(root)
    except (OSError, RuntimeError, ValueError) as error:
        return None, f"Cannot verify project dependencies: {error}", None
    identity = portable_identity(feature.relative_to(root))
    entry = scope.specs.get(identity)
    if entry is None:
        return None, "The feature is not uniquely indexed in the initialized project.", None
    reasons, uncertain = _dependency_reasons(scope, identity)
    definite = [reason for reason in reasons if reason["code"] not in {
        "invalid_dependency_declaration", "dependency_unverified"
    }]
    def verify() -> None:
        for indexed in scope.specs.values():
            if _existing_bytes(indexed.path) != indexed.content:
                raise ValueError("A spec changed while dependency readiness was being applied.")

    if definite:
        if current_status == "Ready":
            requested = "Draft"
            diagnostic = "A required dependency is invalid: " + ", ".join(
                f'{item["code"]} ({item.get("dependency", identity)})' for item in definite
            )
        else:
            return None, "Ready is blocked by required dependencies: " + ", ".join(
                f'{item["code"]} ({item.get("dependency", identity)})' for item in definite
            ), None
    elif uncertain:
        return None, "Dependency readiness is inconclusive; Status is unchanged.", None
    else:
        return requested, "", verify

    return requested, diagnostic, verify


def apply_lifecycle(root: Path, payload: Mapping[str, object]) -> dict:
    if payload.get("outcome") != "completed":
        return _skipped("The preceding command did not verifiably complete; Status is unchanged.")
    event = payload.get("event")
    graduate_phase = os.environ.get("FACTORY_GRADUATE_PHASE")
    if graduate_phase is not None:
        if event == "graduate-finalization":
            return _skipped("Graduate finalization cannot run inside a workflow phase. Status is unchanged.")
        if (event == "after_analyze" or graduate_phase == "analyze") and (
            graduate_phase != "analyze"
            or event != "after_analyze"
            or payload.get("analysis_mode") != "graduate-intermediate"
        ):
            return _skipped("Graduate Analyze requires the intermediate Analyze hook. Status is unchanged.")
    try:
        feature = _feature(payload.get("feature_dir"))
        target, diagnostic = _lifecycle_target(feature, payload)
        if target is None:
            return _skipped(f"{diagnostic} Status is unchanged.")
        verify = None
        status_path = feature / "spec.md"
        status_content = status_path.read_bytes()
        if target == "Ready":
            current_value, _ = _status_value(status_content)
            current_status = current_value and status_content[current_value].decode("ascii", errors="ignore")
            target, gate_diagnostic, verify = _apply_dependency_gate(
                root.resolve(), feature, target, current_status
            )
            if target is None:
                return _skipped(f"{gate_diagnostic} Status is unchanged.")
            if gate_diagnostic:
                diagnostic = gate_diagnostic
        if verify is not None:
            result = _guarded_status(status_path, status_content, target, verify)
        else:
            result = update_status(_within(status_path, feature), target)
    except (OSError, RuntimeError, ValueError) as error:
        return _skipped(f"{error} Status is unchanged.")
    if event in ("after_plan", "after_tasks"):
        operation = "plan" if event == "after_plan" else "tasks"
        result["evidence"] = publish_baseline(
            root, feature, operation, payload.get("attempt_id"), payload.get("receipt")
        )
    return result


def _run_mode(mode: str, root: Path, payload: Mapping[str, object]) -> dict:
    if mode == "begin":
        return begin_attempt(payload)
    if mode == "read":
        return measure_inputs(root, payload)
    if mode == "measure":
        return measure_output(payload)
    if mode == "report":
        return freshness_report(root, _feature(payload.get("feature_dir")))
    if mode == "lifecycle":
        return apply_lifecycle(root, payload)
    raise ValueError(f"Unknown status helper mode: {mode}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("begin", "read", "measure", "report", "lifecycle", "revalidate"))
    args = parser.parse_args(argv)

    if args.mode == "revalidate":
        result, exit_code, diagnostics = _run_revalidation(Path.cwd().resolve())
        print(json.dumps(result, sort_keys=True))
        for diagnostic in diagnostics:
            print(diagnostic, file=sys.stderr)
        return exit_code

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

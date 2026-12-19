#!/usr/bin/env python3
"""Install or safely upgrade Spec Kit Factory's bundled GitHub Actions workflows.

Run from the consumer project root by the Prepare Spec Kit workflow:

    prepare.py apply      decide and apply every file change, print one JSON report
    prepare.py validate   check the report in $PREPARE_REPORT; never touches workflows

Both modes read the optional $PREPARE_FORCE (``true`` or ``false``; unset means ``false``) and
refuse any other value before touching any state. With force, a Prepare-managed file that was
changed locally is replaced with the bundled content; nothing else changes.

Bundled sources live in ``../github/workflows/`` relative to this file: workflow files
(``<stem>.yml``) and, optionally, one folder per workflow named ``<stem>`` with regular files
the workflow uses. A workflow and its folder form a unit: when any file of a unit would be
kept, no file of that unit is written. Ownership is recorded in
``.specify/factory/prepare/manifest.json`` (repository-relative path -> SHA-256 of the bytes
Prepare last published). At most one publication is in flight; it is described by
``pending.json`` so an interrupted run can be retried safely.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
import sys
from pathlib import Path

ACTIONS = ("installed", "upgraded", "unchanged", "overwritten", "skipped-modified", "skipped-untracked",
           "retired")
MANIFEST_VERSION = 1
PENDING_VERSION = 1
WORKFLOWS = (".github", "workflows")
STATE = (".specify", "factory", "prepare")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.ya?ml$")
FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
RESERVED = re.compile(r"^(con|prn|aux|nul|com[0-9]|lpt[0-9])$", re.IGNORECASE)
DIGEST = re.compile(r"^[0-9a-f]{64}$")
SCRATCH = re.compile(r"^\.prepare-[0-9a-f]{32}\.(stage|swap)$")
REPARSE_POINT = 0x400
FAULT_ENV = "PREPARE_TEST_FAULT"
FORCE_ENV = "PREPARE_FORCE"

REASONS = {
    "installed": "Destination did not exist.",
    "reinstalled": "Managed destination was missing.",
    "upgraded": "Managed file was unmodified and the bundled content changed.",
    "unchanged": "Managed file already matches the bundled content.",
    "modified": "Managed file was changed locally; left unchanged.",
    "overwritten": "Managed file was changed locally; replaced with the bundled content because force was used.",
    "realigned": "Managed file was changed locally to match the bundled content; record updated.",
    "not-regular": "Destination is not a regular file; left unchanged.",
    "changed-during-run": "Managed file changed during the run; left unchanged.",
    "untracked": "Destination exists but was not installed by Prepare; left unchanged.",
    "appeared-during-run": "Destination appeared during the run; left unchanged.",
    "retired": "No longer bundled; file and record left unchanged.",
}
BLOCKED = {
    "modified": "was changed locally",
    "not-regular": "is not a regular file",
    "untracked": "exists but was not installed by Prepare",
}


class PrepareError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rel_path(name: str) -> str:
    return "/".join(WORKFLOWS + (name,))


def valid_name(name: str) -> bool:
    return bool(NAME.match(name)) and not RESERVED.match(name.split(".", 1)[0])


def valid_file(name: str) -> bool:
    return bool(FILE.match(name)) and not RESERVED.match(name.split(".", 1)[0])


def valid_key(key: str) -> bool:
    """A workflow (``a.yml``) or a file in a workflow's folder (``a/helper.py``)."""
    parts = key.split("/")
    if len(parts) == 1:
        return valid_name(key)
    return len(parts) == 2 and valid_file(parts[0]) and valid_file(parts[1])


def unit_of(key: str) -> str:
    """The unit a key belongs to: the workflow's stem."""
    return key.split("/", 1)[0] if "/" in key else re.sub(r"\.ya?ml$", "", key)


def name_of(path: str) -> str | None:
    prefix = rel_path("")
    if not isinstance(path, str) or not path.startswith(prefix):
        return None
    name = path[len(prefix):]
    return name if valid_key(name) else None


def _reject_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def load_json(text: str):
    return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)


def is_link_like(st: os.stat_result) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE_POINT)


def lstat(path: Path) -> os.stat_result | None:
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None


def is_regular(st: os.stat_result | None) -> bool:
    return st is not None and stat.S_ISREG(st.st_mode) and not is_link_like(st)


def safe_dir(root: Path, parts: tuple[str, ...], create: bool) -> Path | None:
    """Return root/parts if every component is a real directory, creating missing ones on request."""
    current = root
    for part in parts:
        current = current / part
        st = lstat(current)
        if st is None:
            if not create:
                return None
            current.mkdir()
            st = lstat(current)
        if is_link_like(st) or not stat.S_ISDIR(st.st_mode):
            raise PrepareError(f"{current.relative_to(root).as_posix()} must be a real directory, "
                               "not a file, link or junction.")
    return current


def fsync_dir(path: Path) -> None:
    if os.name == "nt":
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_exclusive(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o644)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)


def write_atomic(path: Path, data: bytes) -> None:
    temp = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    write_exclusive(temp, data)
    try:
        os.replace(temp, path)
    except BaseException:
        unlink(temp)
        raise
    fsync_dir(path.parent)


def unlink(path: Path) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def fault(point: str, name: str) -> None:
    """Test-only failure injection: PREPARE_TEST_FAULT=<point>:<workflow file name>."""
    if os.environ.get(FAULT_ENV) != f"{point}:{name}":
        return
    if point == "link-error":
        raise OSError("injected hard link failure")
    sys.stderr.write(f"prepare: injected interruption at {point} for {name}\n")
    sys.stderr.flush()
    os._exit(70)


def race(dest: Path, name: str) -> None:
    """Test-only race injection: PREPARE_TEST_FAULT=race:<name> changes or creates dest, then continues."""
    if os.environ.get(FAULT_ENV) != f"race:{name}":
        return
    with open(dest, "ab") as handle:
        handle.write(b"#")


def force_mode() -> bool:
    value = os.environ.get(FORCE_ENV)
    if value is None or value == "false":
        return False
    if value == "true":
        return True
    raise PrepareError(f"{FORCE_ENV} must be 'true' or 'false', not {value!r}.")


class Lock:
    def __init__(self, path: Path):
        self.path = path
        self.fd: int | None = None

    def __enter__(self):
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(self.fd)
            self.fd = None
            raise PrepareError("Another Prepare run is in progress in this project; "
                               "wait for it to finish and run Prepare again.") from exc
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            if os.name == "nt":
                import msvcrt
                os.lseek(self.fd, 0, os.SEEK_SET)
                msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
            os.close(self.fd)


def load_bundle(helper: Path) -> dict[str, bytes]:
    source = helper.resolve().parent.parent / "github" / "workflows"
    st = lstat(source)
    if st is None or is_link_like(st) or not stat.S_ISDIR(st.st_mode):
        raise PrepareError(f"Bundled workflow folder {source} is missing; reinstall the extension "
                           "or regenerate the Prepare skill.")
    bundle: dict[str, bytes] = {}
    folders: list[str] = []
    for entry in sorted(os.listdir(source)):
        path = source / entry
        st = lstat(path)
        if valid_name(entry) and is_regular(st):
            bundle[entry] = path.read_bytes()
        elif valid_file(entry) and st is not None and not is_link_like(st) and stat.S_ISDIR(st.st_mode):
            folders.append(entry)
        else:
            raise PrepareError(f"Bundled workflow {entry!r} is not a regular .yml or .yaml file or a "
                               "workflow folder with a portable name; the extension package is invalid.")
    for folder in folders:
        if f"{folder}.yml" not in bundle and f"{folder}.yaml" not in bundle:
            raise PrepareError(f"Bundled folder {folder!r} has no matching workflow; "
                               "the extension package is invalid.")
        entries = sorted(os.listdir(source / folder))
        if not entries:
            raise PrepareError(f"Bundled folder {folder!r} is empty; the extension package is invalid.")
        for entry in entries:
            path = source / folder / entry
            if not valid_file(entry) or not is_regular(lstat(path)):
                raise PrepareError(f"Bundled file {folder}/{entry!r} is not a regular file with a portable "
                                   "name; the extension package is invalid.")
            bundle[f"{folder}/{entry}"] = path.read_bytes()
    if not bundle:
        raise PrepareError(f"Bundled workflow folder {source} is empty; the extension package is invalid.")
    return bundle


def load_manifest(path: Path) -> dict[str, str]:
    st = lstat(path)
    if st is None:
        return {}
    if not is_regular(st):
        raise PrepareError(f"{path.name} must be a regular file.")
    try:
        data = load_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise PrepareError(f"Cannot read the Prepare manifest {path}: {exc}. Restore or remove it "
                           "deliberately; Prepare will not treat it as empty.") from exc
    if (not isinstance(data, dict) or set(data) != {"version", "files"}
            or data["version"] != MANIFEST_VERSION or not isinstance(data["files"], dict)):
        raise PrepareError(f"The Prepare manifest {path} has an unsupported version or shape.")
    for key, digest in data["files"].items():
        if name_of(key) is None or not isinstance(digest, str) or not DIGEST.match(digest):
            raise PrepareError(f"The Prepare manifest {path} has an invalid entry {key!r}.")
    return dict(data["files"])


def save_manifest(path: Path, files: dict[str, str]) -> None:
    text = json.dumps({"version": MANIFEST_VERSION, "files": dict(sorted(files.items()))}, indent=2)
    write_atomic(path, (text + "\n").encode("utf-8"))


def check_collisions(names) -> None:
    seen: dict[str, str] = {}
    for name in sorted(set(names)):
        other = seen.setdefault(name.casefold(), name)
        if other != name:
            raise PrepareError(f"Workflow names {other!r} and {name!r} differ only by case.")


class Prepare:
    def __init__(self, root: Path, helper: Path, force: bool = False):
        self.root = root
        self.helper = helper
        self.force = force
        self.state_dir: Path | None = None
        self.workflows: Path | None = None
        self.manifest: dict[str, str] = {}

    @property
    def manifest_path(self) -> Path:
        return self.state_dir / "manifest.json"

    @property
    def pending_path(self) -> Path:
        return self.state_dir / "pending.json"

    def run(self) -> dict:
        specify = lstat(self.root / ".specify")
        if specify is None or is_link_like(specify) or not stat.S_ISDIR(specify.st_mode):
            raise PrepareError("The current directory is not an initialized Spec Kit project root.")
        bundle = load_bundle(self.helper)
        self.state_dir = safe_dir(self.root, STATE, create=True)
        self.workflows = safe_dir(self.root, WORKFLOWS, create=False)
        with Lock(self.state_dir / "prepare.lock"):
            self.manifest = load_manifest(self.manifest_path)
            check_collisions(list(bundle) + [name_of(p) for p in self.manifest])
            self.recover()
            paths = sorted(set(map(rel_path, bundle)) | set(self.manifest))
            units: dict[str, list[str]] = {}
            for path in paths:
                units.setdefault(unit_of(name_of(path)), []).append(path)
            results: dict[str, tuple[str, str]] = {}
            for unit in sorted(units):
                results.update(self.apply_unit(units[unit], bundle))
            files = [{"path": path, "action": results[path][0], "reason": results[path][1]} for path in paths]
        report = {"force": self.force, "files": files}
        validate_report(report, self.force)
        return report

    def apply_unit(self, paths: list[str], bundle: dict[str, bytes]) -> dict[str, tuple[str, str]]:
        """Decide every file of a unit, then write all of it or none of it."""
        decisions = {}
        for path in paths:
            name = name_of(path)
            decisions[path] = ("retired", "retired", None) if name not in bundle else self.decide(path, name, bundle[name])
        blocker = next((p for p in paths if decisions[p][0] in ("skipped-modified", "skipped-untracked")), None)
        results = {}
        for path in paths:
            action, reason, write = decisions[path]
            if write is None:
                results[path] = (action, REASONS[reason])
            elif write[0] == "realign":
                self.manifest[path] = write[1]
                save_manifest(self.manifest_path, self.manifest)
                results[path] = (action, REASONS[reason])
            elif blocker is not None:
                blocked_action, blocked_reason, _ = decisions[blocker]
                results[path] = (blocked_action, f"Not written because {blocker} {BLOCKED[blocked_reason]}; "
                                                 "left unchanged.")
            else:
                name = name_of(path)
                skipped = self.publish(path, name, bundle[name], expected=write[1])
                action, reason = skipped or (action, reason)
                results[path] = (action, REASONS[reason])
        return results

    def decide(self, path: str, name: str, data: bytes):
        """Return (action, reason, write) without writing; write is None, ('publish', expected) or ('realign', digest)."""
        if "/" in name:
            folder = self.root.joinpath(*WORKFLOWS, name.split("/", 1)[0])
            st = lstat(folder)
            if st is not None and (is_link_like(st) or not stat.S_ISDIR(st.st_mode)):
                raise PrepareError(f"{rel_path(name.split('/', 1)[0])} must be a real directory, "
                                   "not a file, link or junction.")
        dest = self.root.joinpath(*WORKFLOWS, *name.split("/"))
        recorded = self.manifest.get(path)
        st = lstat(dest)
        if st is None:
            return "installed", "installed" if recorded is None else "reinstalled", ("publish", None)
        if recorded is None:
            return "skipped-untracked", "untracked", None
        if not is_regular(st):
            return "skipped-modified", "not-regular", None
        current = sha256(dest.read_bytes())
        if current != recorded:
            if not self.force:
                return "skipped-modified", "modified", None
            if current == sha256(data):
                return "unchanged", "realigned", ("realign", current)
            return "overwritten", "overwritten", ("publish", current)
        if current == sha256(data):
            return "unchanged", "unchanged", None
        return "upgraded", "upgraded", ("publish", recorded)

    def publish(self, path: str, name: str, data: bytes, expected: str | None):
        """Publish data at path. Return None on success or an (action, reason) when skipped."""
        self.workflows = safe_dir(self.root, WORKFLOWS, create=True)
        folder = safe_dir(self.root, WORKFLOWS + tuple(name.split("/")[:-1]), create=True)
        dest = folder / name.split("/")[-1]
        token = secrets.token_hex(16)
        stage = self.workflows / f".prepare-{token}.stage"
        swap = self.workflows / f".prepare-{token}.swap"
        intended = sha256(data)
        pending = {"version": PENDING_VERSION, "path": path, "expected": expected or "missing",
                   "intended": intended, "stage": stage.name, "swap": swap.name}
        write_atomic(self.pending_path, (json.dumps(pending, indent=2) + "\n").encode("utf-8"))
        write_exclusive(stage, data)
        if sha256(stage.read_bytes()) != intended:
            raise PrepareError(f"Staged content for {path} does not match the bundle.")
        fault("before-publish", name)
        race(dest, name)
        try:
            if expected is None:
                fault("link-error", name)
                try:
                    os.link(stage, dest)
                except FileExistsError:
                    self.finish(stage, swap)
                    return "skipped-untracked", "appeared-during-run"
            else:
                fault("link-error", name)
                os.link(stage, swap)
                st = lstat(dest)
                if not is_regular(st) or sha256(dest.read_bytes()) != expected:
                    self.finish(stage, swap)
                    return "skipped-modified", "changed-during-run"
                os.replace(swap, dest)
                fsync_dir(self.workflows)
        except PrepareError:
            raise
        except OSError as exc:
            self.finish(stage, swap)
            raise PrepareError(f"Cannot publish {path} safely: {exc}. Prepare needs a local file system "
                               "that supports hard links and atomic replacement.") from exc
        fault("after-publish", name)
        self.manifest[path] = intended
        save_manifest(self.manifest_path, self.manifest)
        self.finish(stage, swap)
        return None

    def finish(self, stage: Path, swap: Path) -> None:
        unlink(swap)
        unlink(stage)
        unlink(self.pending_path)

    def recover(self) -> None:
        st = lstat(self.pending_path)
        if st is None:
            return
        try:
            if not is_regular(st):
                raise ValueError("not a regular file")
            pending = load_json(self.pending_path.read_text(encoding="utf-8"))
            valid = (isinstance(pending, dict)
                     and set(pending) == {"version", "path", "expected", "intended", "stage", "swap"}
                     and pending["version"] == PENDING_VERSION
                     and name_of(pending["path"]) is not None
                     and isinstance(pending["intended"], str) and DIGEST.match(pending["intended"])
                     and isinstance(pending["expected"], str)
                     and (pending["expected"] == "missing" or DIGEST.match(pending["expected"]))
                     and all(isinstance(pending[k], str) and SCRATCH.match(pending[k]) for k in ("stage", "swap")))
            if not valid:
                raise ValueError("unsupported version or shape")
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            raise PrepareError(f"Cannot read the interrupted-run record {self.pending_path}: {exc}. "
                               "Inspect it and the workflow it names before removing it.") from exc
        path, intended = pending["path"], pending["intended"]
        workflows = safe_dir(self.root, WORKFLOWS, create=False)
        if workflows is None:
            unlink(self.pending_path)
            return
        dest = workflows / name_of(path)
        stage, swap = workflows / pending["stage"], workflows / pending["swap"]
        if self.manifest.get(path) != intended and self.published(dest, stage, intended):
            self.manifest[path] = intended
            save_manifest(self.manifest_path, self.manifest)
        self.finish(stage, swap)

    @staticmethod
    def published(dest: Path, stage: Path, intended: str) -> bool:
        if not (is_regular(lstat(dest)) and is_regular(lstat(stage))):
            return False
        return os.path.samefile(dest, stage) and sha256(dest.read_bytes()) == intended


def validate_report(report, force: bool) -> None:
    if not isinstance(report, dict) or set(report) != {"force", "files"} or not isinstance(report["files"], list):
        raise PrepareError("The report must be a JSON object with exactly the keys force and files, "
                           "files holding a list.")
    if not isinstance(report["force"], bool) or report["force"] != force:
        raise PrepareError(f"The report's force flag must be the boolean {str(force).lower()}, "
                           "matching this run.")
    if not report["files"]:
        raise PrepareError("The report lists no files.")
    previous = None
    for entry in report["files"]:
        if not isinstance(entry, dict) or set(entry) != {"path", "action", "reason"}:
            raise PrepareError("Each report entry must have exactly path, action and reason.")
        path = entry["path"]
        if name_of(path) is None:
            raise PrepareError(f"Report path {path!r} is not a .github/workflows file.")
        if previous is not None and path <= previous:
            raise PrepareError(f"Report paths must be unique and sorted; {path!r} follows {previous!r}.")
        previous = path
        if entry["action"] not in ACTIONS:
            raise PrepareError(f"Report action {entry['action']!r} for {path} is not supported.")
        if entry["action"] == "overwritten" and not force:
            raise PrepareError(f"Report action 'overwritten' for {path} requires force mode.")
        if not isinstance(entry["reason"], str) or not entry["reason"].strip():
            raise PrepareError(f"Report entry for {path} has no reason.")


def emit(data: dict) -> None:
    sys.stdout.buffer.write(json.dumps(data, ensure_ascii=False).encode("utf-8") + b"\n")
    sys.stdout.flush()


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) == 2 else None
    try:
        if mode == "apply":
            emit(Prepare(Path.cwd(), Path(__file__), force_mode()).run())
        elif mode == "validate":
            force = force_mode()
            text = os.environ.get("PREPARE_REPORT")
            if text is None:
                raise PrepareError("PREPARE_REPORT is not set.")
            try:
                report = load_json(text)
            except ValueError as exc:
                raise PrepareError(f"The report is not valid JSON: {exc}") from exc
            validate_report(report, force)
            emit({"valid": True, "files": len(report["files"])})
        else:
            sys.stderr.write("usage: prepare.py apply|validate  (optional env PREPARE_FORCE=true|false)\n")
            return 2
    except PrepareError as exc:
        sys.stderr.write(f"prepare: error: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

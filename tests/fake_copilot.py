"""Test-only stand-in for the Copilot CLI, run by Spec Kit's command step in tests/test_sync.py.

Usage (as Spec Kit runs it): copilot -p "/speckit-factory-status <ids>" [extra args] --yolo

Each call appends its argument list as one JSON line to $FAKE_COPILOT_LOG. The call's script is
the next entry of the JSON list in $FAKE_COPILOT_SCRIPT (a missing file or an exhausted list means
the default entry {}). An entry may hold:
- "status": {"<spec dir>": "<Status>"}: rewrites the `**Status**:` line of <spec dir>/spec.md;
- "write": {"<path>": "<text>"}: writes a file relative to the project root;
- "stdout": "<text>": printed verbatim; by default one "<id> unchanged" line per requested ID;
- "exit": <code>: the exit code (default 0).
Output is plain text, like Copilot's normal (non-JSON) output.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

PROMPT = re.compile(r"^/speckit-factory-status(?:\s+(?P<ids>.*))?$", re.DOTALL)
STATUS_LINE = re.compile(rb"^\*\*Status\*\*: .*$", re.MULTILINE)


def write_launcher(directory: Path, name: str = "copilot", script: Path | None = None) -> Path:
    """Write a `name` launcher for `script` (default: this file) and return its path."""
    script = script or Path(__file__).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        launcher = directory / f"{name}.cmd"
        launcher.write_text(f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
    else:
        launcher = directory / name
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)
    return launcher


def next_entry() -> dict:
    path = os.environ.get("FAKE_COPILOT_SCRIPT")
    if not path or not Path(path).is_file():
        return {}
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    cursor = Path(path + ".cursor")
    index = int(cursor.read_text()) if cursor.is_file() else 0
    cursor.write_text(str(index + 1))
    return entries[index] if index < len(entries) else {}


def main(argv: list[str]) -> int:
    log = os.environ.get("FAKE_COPILOT_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(argv) + "\n")
    prompt = argv[argv.index("-p") + 1] if "-p" in argv[:-1] else ""
    match = PROMPT.match(prompt.strip())
    if not match:
        print(f"unexpected prompt: {prompt!r}", file=sys.stderr)
        return 3
    ids = (match.group("ids") or "").split()
    entry = next_entry()
    for spec, status in entry.get("status", {}).items():
        path = Path(spec) / "spec.md"
        path.write_bytes(STATUS_LINE.sub(f"**Status**: {status}".encode("utf-8"), path.read_bytes(), count=1))
    for name, text in entry.get("write", {}).items():
        Path(name).write_text(text, encoding="utf-8")
    sys.stdout.write(entry.get("stdout", "".join(f"{spec_id} unchanged\n" for spec_id in ids)))
    return int(entry.get("exit", 0))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

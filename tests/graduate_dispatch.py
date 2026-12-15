"""Test-only fixture dispatcher for the derived graduate workflow.

Usage: python graduate_dispatch.py <step key>

Reads the next queued outcome for <step key> from $GRADUATE_FIXTURES/<key>.json,
advances a persisted cursor, appends the call to dispatch.log and writes the
outcome to stdout. A fixture of the form {"raw": "..."} is written verbatim so
tests can produce malformed or noisy output.
"""

import json
import os
import sys
from pathlib import Path


def main(key: str) -> int:
    root = Path(os.environ["GRADUATE_FIXTURES"])
    queue_file = root / f"{key}.json"
    cursor_file = root / f"{key}.cursor"
    if not queue_file.is_file():
        sys.stderr.write(f"no fixtures queued for {key}\n")
        return 3
    queue = json.loads(queue_file.read_text(encoding="utf-8"))
    index = int(cursor_file.read_text()) if cursor_file.is_file() else 0
    if index >= len(queue):
        sys.stderr.write(f"fixtures for {key} are exhausted after {index} calls\n")
        return 3
    cursor_file.write_text(str(index + 1))
    with (root / "dispatch.log").open("a", encoding="utf-8") as log:
        log.write(json.dumps({"key": key, "index": index, "args": os.environ.get("GRADUATE_ARGS")}) + "\n")
    fixture = queue[index]
    if isinstance(fixture, dict) and set(fixture) == {"raw"}:
        sys.stdout.write(fixture["raw"])
    else:
        sys.stdout.write(json.dumps(fixture, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

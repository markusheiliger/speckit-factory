"""Test-only fixture dispatcher that stands in for phase.py in the derived graduate workflow.

Usage: python graduate_dispatch.py

Reads the request file named by $GRADUATE_REQUEST, takes the next queued fixture for the
request's phase from $GRADUATE_FIXTURES/<phase>.json, advances a persisted cursor, appends the
request to dispatch.log, and writes the fixture to the request's outcome file and to stdout.

Fixture forms:
- an outcome object: written as JSON;
- {"raw": "..."}: written verbatim, to produce malformed or truncated output;
- {"crash": <code>}: exits with <code> without writing an outcome, like a killed or failed step.
"""

import json
import os
import sys
from pathlib import Path


def main() -> int:
    root = Path(os.environ["GRADUATE_FIXTURES"])
    request = json.loads(Path(os.environ["GRADUATE_REQUEST"]).read_text(encoding="utf-8"))
    phase = request["phase"]
    queue_file = root / f"{phase}.json"
    cursor_file = root / f"{phase}.cursor"
    if not queue_file.is_file():
        sys.stderr.write(f"no fixtures queued for {phase}\n")
        return 3
    queue = json.loads(queue_file.read_text(encoding="utf-8"))
    index = int(cursor_file.read_text()) if cursor_file.is_file() else 0
    if index >= len(queue):
        sys.stderr.write(f"fixtures for {phase} are exhausted after {index} calls\n")
        return 3
    cursor_file.write_text(str(index + 1))
    with (root / "dispatch.log").open("a", encoding="utf-8") as log:
        log.write(json.dumps({"key": phase, "index": index, "round": request["round"],
                              "continuation": request["continuation"], "args": request["prompt"]}) + "\n")
    fixture = queue[index]
    if isinstance(fixture, dict) and set(fixture) == {"crash"}:
        return int(fixture["crash"])
    if isinstance(fixture, dict) and set(fixture) == {"raw"}:
        text = fixture["raw"]
    else:
        text = json.dumps(fixture, ensure_ascii=True)
    Path(request["outcome"]).write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

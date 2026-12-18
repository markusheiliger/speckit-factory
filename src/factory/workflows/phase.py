"""Dispatch a native Graduate skill and publish its terminal response on stdout."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def decode(text):
    return json.loads(text, object_pairs_hook=object_pairs, parse_constant=invalid_constant)


def phase_outcome(stdout, phase, diagnostics):
    events = [decode(line) for line in stdout.split("\n") if line.strip()]
    if not all(isinstance(event, dict) for event in events):
        raise ValueError("Expected Copilot JSONL events")
    results = [event for event in events if event.get("type") == "result"]
    if len(results) != 1 or events[-1] is not results[0] or results[0].get("exitCode") != 0:
        raise ValueError("Missing or unsuccessful terminal Copilot result")
    messages = [event["data"] for event in events if event.get("type") == "assistant.message"]
    if not messages or not all(isinstance(message, dict) for message in messages) or messages[-1].get("toolRequests"):
        raise ValueError("Missing terminal assistant response")
    for message in messages[:-1]:
        content = message.get("content")
        if not content:
            continue
        print(content, file=diagnostics)
        try:
            prior = decode(content)
        except ValueError:
            continue
        if isinstance(prior, dict) and ("phase" in prior or "outcome" in prior):
            raise ValueError("More than one phase outcome")
    outcome = decode(messages[-1].get("content", ""))
    if not isinstance(outcome, dict) or outcome.get("phase") != phase:
        raise ValueError(f"Expected one {phase} phase object")
    return outcome


def evaluate_failed_phase() -> None:
    feature = os.environ.get("GRADUATE_FEATURE")
    if not feature:
        print("Cannot evaluate the failed phase without its resolved feature directory.", file=sys.stderr)
        return
    try:
        script = Path.cwd() / ".specify" / "extensions" / "factory" / "scripts" / "status.py"
        payload = {"feature_dir": str(Path(feature).absolute()), "outcome": "failed"}
        result = subprocess.run(
            [sys.executable, str(script), "complete"], input=json.dumps(payload),
            capture_output=True, encoding="utf-8", timeout=5, check=False,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Status evaluation after phase failure could not complete: {error}", file=sys.stderr)
        return
    if result.stdout:
        print(result.stdout.rstrip(), file=sys.stderr)
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)
    if result.returncode:
        print(f"Status evaluation after phase failure exited with {result.returncode}.", file=sys.stderr)


def main():
    sys.stderr.reconfigure(encoding="utf-8")
    child_started = False
    try:
        phase = os.environ["GRADUATE_PHASE"]
        if not re.fullmatch("clarify|plan|tasks|analyze", phase):
            raise ValueError("Unknown Graduate phase")
        executable = shutil.which("copilot.exe" if os.name == "nt" else "copilot")
        if not executable:
            raise ValueError("Copilot executable not found")
        prompt = f"/speckit-{phase} {os.environ['GRADUATE_ARGS']} "
        if phase == "analyze":
            prompt += (
                "The artifact analysis is read-only. Execute the configured Analyze evidence hooks "
                "and provide verified finding counts to the after-hook on success. "
            )
        prompt += (
            "Keep progress, findings and hook diagnostics out of the final response; "
            "that response must contain only the requested JSON object, without Markdown."
        )
        args = [executable, "-p", prompt, "--output-format", "json"]
        approval = os.environ.get("SPECKIT_COPILOT_ALLOW_ALL_TOOLS", os.environ.get("SPECKIT_ALLOW_ALL_TOOLS"))
        if approval != "0":
            args.append("--yolo")
        child_started = True
        result = subprocess.run(
            args,
            env={**os.environ, "FACTORY_GRADUATE_PHASE": phase},
            stdin=subprocess.DEVNULL, capture_output=True, timeout=600, check=False,
        )
        if result.stderr:
            sys.stderr.buffer.write(result.stderr)
        result.check_returncode()
        outcome = phase_outcome(result.stdout.decode("utf-8"), phase, sys.stderr)
        if outcome.get("outcome") in ("error", "failed"):
            evaluate_failed_phase()
        elif outcome.get("outcome") not in ("complete", "decision"):
            raise ValueError(f"Unrecognized native phase outcome: {outcome.get('outcome')!r}")
        print(json.dumps(outcome, allow_nan=False, separators=(",", ":")))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(f"Graduate phase output rejected: {error}", file=sys.stderr)
        if child_started:
            evaluate_failed_phase()
        if isinstance(error, subprocess.CalledProcessError) and error.returncode > 0:
            return error.returncode
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

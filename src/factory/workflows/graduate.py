"""Graduate controller: consent, lease, graduation state, transitions and phase requests.

Every subcommand prints exactly one JSON object on stdout and exits 0, or exits 1 with
{"error": ..., "kind": ...}. The Graduate workflow calls begin, next, record and end; the
Graduate command calls consent, status, answer and end.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = 1
PHASES = ("clarify", "plan", "tasks", "analyze")
CLARIFY_LIMIT = 5
REMEDIATION_LIMIT = 5
LEASE_TTL = timedelta(minutes=20)
RESULTS = ("ready", "not_ready_clarification", "not_ready_findings")
STORED_FAILURES = ("invalid_output", "phase_error", "inconsistent_analyze", "budget_exhausted")
ROUTES = {"spec": "clarify", "plan": "plan", "tasks": "tasks"}
ARTIFACT_ORDER = ("spec", "plan", "tasks")
SEVERITIES = ("CRITICAL", "HIGH")
STATE_KEYS = {
    "schema", "feature", "regenerate_confirmed", "next", "clarify_answered", "remediation_round",
    "findings", "pending", "answers", "in_flight", "last_analyze", "failure", "result", "history",
}
CONSENT_KEYS = {"schema", "user", "scope", "granted_at"}

CONSENT_TEXT = (
    "Graduate runs each phase (Clarify, Plan, Tasks and Analyze) in its own Copilot CLI process "
    "that you cannot see or type into. Every tool call in those processes, including shell commands "
    "and file writes in this project, is approved automatically, unless "
    "SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0 is set. Phase output and your answers are kept in local run "
    "state in this project, so your answers must not contain secrets. This consent applies to you, "
    "as this OS user, in this clone and all of its worktrees, until you revoke it with "
    "/speckit-factory-graduate revoke-consent."
)


class ControllerError(Exception):
    def __init__(self, kind: str, message: str, **details):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.details = details


class PhaseFailure(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


def now() -> datetime:
    return datetime.now(timezone.utc)


def timestamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_timestamp(text) -> datetime | None:
    if not isinstance(text, str):
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def decode(text: str):
    return json.loads(text, object_pairs_hook=strict_pairs, parse_constant=reject_constant)


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def is_count(value, limit: int | None = None) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0 and (
        limit is None or value <= limit)


# --- Local storage -----------------------------------------------------------------------------

def local_dir(root: Path) -> Path:
    folder = root / ".specify" / "factory" / "local"
    folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.is_file():
        write_atomic(ignore, "*\n")
    return folder


def normalize_feature(root: Path, feature: str | None) -> str:
    if not feature or not feature.strip():
        raise ControllerError("usage", "A feature directory is required (--feature or GRADUATE_FEATURE).")
    path = Path(feature.strip())
    if not path.is_absolute():
        path = root / path
    try:
        relative = path.resolve().relative_to(root.resolve())
    except ValueError:
        raise ControllerError("usage", f"The feature directory {feature} is not inside the project.") from None
    if not relative.parts:
        raise ControllerError("usage", "The feature directory must not be the project root.")
    return relative.as_posix()


def feature_key(feature: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", feature.lower()).strip("-")[-48:].strip("-") or "feature"
    return f"{slug}-{hashlib.sha256(feature.encode('utf-8')).hexdigest()[:8]}"


def graduation_dir(root: Path, feature: str) -> Path:
    return local_dir(root) / "graduate" / feature_key(feature)


# --- Graduation state ----------------------------------------------------------------------------

def new_state(feature: str, regenerate: bool) -> dict:
    return {
        "schema": SCHEMA, "feature": feature, "regenerate_confirmed": regenerate, "next": "clarify",
        "clarify_answered": 0, "remediation_round": 0, "findings": [], "pending": None,
        "answers": None, "in_flight": None, "last_analyze": None, "failure": None,
        "result": None, "history": [],
    }


def validate_state(state, feature: str) -> dict:
    def fail(reason):
        raise ControllerError("state_invalid", f"The graduation state is invalid: {reason}. Delete it to start over.")

    if not isinstance(state, dict) or set(state) != STATE_KEYS:
        fail("unexpected or missing fields")
    if state["schema"] != SCHEMA or isinstance(state["schema"], bool):
        fail("unknown schema")
    if state["feature"] != feature:
        fail("it belongs to another feature")
    if not isinstance(state["regenerate_confirmed"], bool):
        fail("regenerate_confirmed is not a boolean")
    if state["next"] is not None and state["next"] not in PHASES:
        fail("next is not a phase")
    if not is_count(state["clarify_answered"], CLARIFY_LIMIT):
        fail("clarify_answered is out of range")
    if not is_count(state["remediation_round"], REMEDIATION_LIMIT):
        fail("remediation_round is out of range")
    if not isinstance(state["findings"], list) or not isinstance(state["history"], list):
        fail("findings or history is not a list")
    pending = state["pending"]
    if pending is not None:
        if not isinstance(pending, dict) or set(pending) != {"phase", "round", "questions"} \
                or pending["phase"] not in PHASES:
            fail("pending is malformed")
        try:
            validate_questions(pending["questions"])
        except PhaseFailure as error:
            fail(error.message)
    answers = state["answers"]
    if answers is not None and (pending is None or not isinstance(answers, dict)
                                or not all(isinstance(v, str) for v in answers.values())):
        fail("answers are malformed")
    in_flight = state["in_flight"]
    if in_flight is not None and (not isinstance(in_flight, dict) or set(in_flight) != {"phase", "round"}
                                  or in_flight["phase"] not in PHASES):
        fail("in_flight is malformed")
    failure = state["failure"]
    if failure is not None and (not isinstance(failure, dict)
                                or set(failure) != {"phase", "round", "kind", "message", "run"}
                                or failure["kind"] not in STORED_FAILURES):
        fail("failure is malformed")
    if state["result"] is not None and state["result"] not in RESULTS:
        fail("result is unknown")
    if state["last_analyze"] is not None and not isinstance(state["last_analyze"], dict):
        fail("last_analyze is malformed")
    return state


def load_state(folder: Path, feature: str) -> dict | None:
    path = folder / "state.json"
    if not path.exists():
        return None
    try:
        state = decode(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ControllerError("state_invalid", f"The graduation state cannot be read: {error}. Delete it to start over.") from None
    return validate_state(state, feature)


def save_state(folder: Path, state: dict) -> None:
    write_atomic(folder / "state.json", json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def archive_state(folder: Path) -> None:
    archive = folder / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    stamp = now().strftime("%Y%m%dT%H%M%SZ")
    os.replace(folder / "state.json", archive / f"state-{stamp}-{secrets.token_hex(2)}.json")


# --- Lease ---------------------------------------------------------------------------------------

def read_lease(folder: Path) -> dict | None:
    try:
        lease = decode((folder / "lease.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {"holder": None, "renewed_at": None}
    if not isinstance(lease, dict):
        return {"holder": None, "renewed_at": None}
    return {"holder": lease.get("holder"), "renewed_at": lease.get("renewed_at")}


def lease_fresh(lease: dict | None) -> bool:
    renewed = parse_timestamp(lease.get("renewed_at")) if lease else None
    return renewed is not None and now() - renewed < LEASE_TTL


def lease_summary(lease: dict | None) -> dict | None:
    if not lease or not lease_fresh(lease):
        return None
    renewed = parse_timestamp(lease["renewed_at"])
    return {"renewed_at": lease["renewed_at"], "expires_at": timestamp(renewed + LEASE_TTL)}


def lease_held_error(lease: dict) -> ControllerError:
    summary = lease_summary(lease) or {}
    return ControllerError(
        "lease_held",
        "Another Graduate run is in progress for this feature. Wait for it to finish or stop it; "
        f"its lease expires at {summary.get('expires_at', 'an unknown time')}.",
        lease=summary,
    )


def write_lease(folder: Path, holder: str) -> None:
    write_atomic(folder / "lease.json", dumps({"holder": holder, "renewed_at": timestamp(now())}) + "\n")


def acquire_lease(folder: Path, holder: str) -> None:
    path = folder / "lease.json"
    folder.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        lease = read_lease(folder)
        if lease and lease.get("holder") != holder and lease_fresh(lease):
            raise lease_held_error(lease) from None
        write_lease(folder, holder)
        return
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(dumps({"holder": holder, "renewed_at": timestamp(now())}) + "\n")


def renew_lease(folder: Path, holder: str) -> None:
    lease = read_lease(folder)
    if not lease or lease.get("holder") != holder:
        if lease and lease_fresh(lease):
            raise lease_held_error(lease)
        raise ControllerError("lease_held", "This run no longer holds the graduation lease.")
    write_lease(folder, holder)


def release_lease(folder: Path, holder: str) -> bool:
    lease = read_lease(folder)
    if not lease or lease.get("holder") != holder:
        return False
    try:
        (folder / "lease.json").unlink()
    except FileNotFoundError:
        return False
    return True


# --- Consent -------------------------------------------------------------------------------------

def os_identity() -> str:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        function = ctypes.WinDLL("secur32").GetUserNameExW
        function.argtypes = [ctypes.c_int, wintypes.LPWSTR, ctypes.POINTER(wintypes.ULONG)]
        function.restype = wintypes.BOOLEAN
        name_sam_compatible = 2
        size = wintypes.ULONG(512)
        buffer = ctypes.create_unicode_buffer(size.value)
        if not function(name_sam_compatible, buffer, ctypes.byref(size)) or not buffer.value:
            raise ControllerError("consent_missing", "The current OS user could not be determined.")
        return buffer.value
    import pwd

    uid = os.geteuid()
    try:
        return f"{pwd.getpwuid(uid).pw_name} (uid {uid})"
    except KeyError:
        return f"uid {uid}"


def git_common_dir(start: Path) -> Path | None:
    for folder in (start, *start.parents):
        dotgit = folder / ".git"
        if dotgit.is_dir():
            return dotgit.resolve()
        if not dotgit.is_file():
            continue
        try:
            first = dotgit.read_text(encoding="utf-8").splitlines()[0]
        except (OSError, UnicodeDecodeError, IndexError):
            continue
        if not first.startswith("gitdir:") or not first[7:].strip():
            continue
        gitdir = folder / first[7:].strip()
        if not gitdir.is_dir():
            continue
        commondir = gitdir / "commondir"
        if not commondir.exists():
            return gitdir.resolve()
        try:
            common = gitdir / commondir.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            continue
        if common.is_dir():
            return common.resolve()
    return None


def consent_dir(root: Path) -> Path:
    common = git_common_dir(root.resolve())
    if common is not None:
        return common / "speckit-factory" / "consent"
    return local_dir(root) / "consent"


def consent_scope() -> str:
    return hashlib.sha256(CONSENT_TEXT.encode("utf-8")).hexdigest()


def consent_path(root: Path, identity: str) -> Path:
    return consent_dir(root) / f"{hashlib.sha256(identity.encode('utf-8')).hexdigest()[:16]}.json"


def consent_state(root: Path) -> str:
    identity = os_identity()
    try:
        record = decode(consent_path(root, identity).read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return "missing"
    if not isinstance(record, dict) or set(record) != CONSENT_KEYS or record["schema"] != SCHEMA \
            or isinstance(record["schema"], bool) or record["user"] != identity \
            or not isinstance(record["scope"], str) or parse_timestamp(record["granted_at"]) is None:
        return "missing"
    return "valid" if record["scope"] == consent_scope() else "stale"


def require_consent(root: Path) -> None:
    state = consent_state(root)
    if state == "valid":
        return
    reason = ("Your recorded Graduate consent no longer matches what Graduate asks consent for"
              if state == "stale" else "No Graduate consent is recorded for you in this clone")
    raise ControllerError(
        f"consent_{state}",
        f"{reason}. Run /speckit-factory-graduate to review and give consent; "
        "this workflow does not run any phase without it.",
    )


def grant_consent(root: Path) -> dict:
    identity = os_identity()
    path = consent_path(root, identity)
    write_atomic(path, dumps({"schema": SCHEMA, "user": identity, "scope": consent_scope(),
                              "granted_at": timestamp(now())}) + "\n")
    return {"consent": "valid", "user": identity}


def revoke_consent(root: Path) -> dict:
    try:
        consent_path(root, os_identity()).unlink()
    except FileNotFoundError:
        return {"removed": False}
    return {"removed": True}


# --- Phase outcomes ------------------------------------------------------------------------------

def validate_questions(questions) -> None:
    if not isinstance(questions, list) or not questions:
        raise PhaseFailure("invalid_output", "A decision must contain at least one question.")
    seen = set()
    for question in questions:
        if not isinstance(question, dict):
            raise PhaseFailure("invalid_output", "Every question must be an object.")
        qid, prompt = question.get("id"), question.get("prompt")
        if not isinstance(qid, str) or not qid.strip() or qid in seen:
            raise PhaseFailure("invalid_output", "Every question needs a unique, non-empty id.")
        if not isinstance(prompt, str) or not prompt.strip():
            raise PhaseFailure("invalid_output", f"Question {qid} has no prompt.")
        if "choices" in question:
            choices = question["choices"]
            if not isinstance(choices, list) or not choices or not all(isinstance(c, str) and c for c in choices):
                raise PhaseFailure("invalid_output", f"Question {qid} has invalid choices.")
        seen.add(qid)


def expected_route(findings: list) -> str:
    artifacts = [finding["artifact"] for finding in findings]
    for artifact in ARTIFACT_ORDER:
        if artifact in artifacts:
            return ROUTES[artifact]
    return "none"


def validate_analysis(outcome: dict) -> None:
    def inconsistent(reason):
        raise PhaseFailure("inconsistent_analyze", f"The Analyze result is inconsistent: {reason}.")

    for key in ("critical", "high", "medium", "low"):
        if not is_count(outcome.get(key)):
            inconsistent(f"{key} is not a non-negative integer")
    if outcome.get("route") not in ("clarify", "plan", "tasks", "none"):
        inconsistent("route is missing or unknown")
    findings = outcome.get("findings")
    if not isinstance(findings, list):
        inconsistent("findings is not a list")
    for finding in findings:
        if not isinstance(finding, dict) or finding.get("severity") not in SEVERITIES \
                or finding.get("artifact") not in ARTIFACT_ORDER \
                or not isinstance(finding.get("id"), str) or not isinstance(finding.get("summary"), str):
            inconsistent("a finding has an unknown severity or artifact, or no id or summary")
    if sum(f["severity"] == "CRITICAL" for f in findings) != outcome["critical"] \
            or sum(f["severity"] == "HIGH" for f in findings) != outcome["high"]:
        inconsistent("the findings do not match the CRITICAL and HIGH counts")
    blocking = outcome["critical"] + outcome["high"] > 0
    if (outcome["route"] == "none") == blocking:
        inconsistent("route none must match zero CRITICAL and HIGH findings")
    if outcome["route"] != expected_route(findings):
        inconsistent(f"route must be {expected_route(findings)}, the earliest affected artifact")
    if "report" in outcome and not isinstance(outcome["report"], str):
        inconsistent("report is not text")


def validate_outcome(outcome, phase: str, continuation: bool) -> dict:
    if not isinstance(outcome, dict):
        raise PhaseFailure("invalid_output", "The phase did not return one JSON object.")
    if outcome.get("phase") != phase:
        raise PhaseFailure("invalid_output", f"Expected a {phase} result, got {outcome.get('phase')!r}.")
    kind = outcome.get("outcome")
    if kind == "error":
        message = outcome.get("message")
        raise PhaseFailure("phase_error", message if isinstance(message, str) and message else "The phase failed.")
    if kind == "decision":
        if continuation:
            raise PhaseFailure("invalid_output", "The phase asked again after its answers were applied.")
        validate_questions(outcome.get("questions"))
    elif kind == "complete":
        if phase == "analyze":
            validate_analysis(outcome)
    else:
        raise PhaseFailure("invalid_output", f"Unknown phase outcome {kind!r}.")
    return outcome


def read_outcome(folder: Path, phase: str, continuation: bool) -> dict:
    path = folder / "outcome.json"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise PhaseFailure("invalid_output", "The phase produced no result.") from None
    except (OSError, UnicodeDecodeError) as error:
        raise PhaseFailure("invalid_output", f"The phase result cannot be read: {error}") from None
    try:
        outcome = decode(text)
    except ValueError as error:
        raise PhaseFailure("invalid_output", f"The phase result is not one valid JSON object: {error}") from None
    return validate_outcome(outcome, phase, continuation)


def apply_outcome(state: dict, outcome: dict, continuation: bool) -> None:
    phase = outcome["phase"]
    round_ = state["remediation_round"]
    if outcome["outcome"] == "decision":
        state["pending"] = {"phase": phase, "round": round_, "questions": outcome["questions"]}
        state["answers"] = None
        if phase == "clarify" and state["clarify_answered"] >= CLARIFY_LIMIT:
            state["result"], state["next"] = "not_ready_clarification", None
        return
    state["pending"], state["answers"] = None, None
    if phase == "clarify":
        if continuation:
            state["clarify_answered"] += 1
        else:
            state["next"] = "plan"
    elif phase == "plan":
        state["next"] = "tasks"
    elif phase == "tasks":
        state["next"] = "analyze"
    else:
        state["last_analyze"] = outcome
        if outcome["route"] == "none":
            state["result"], state["next"] = "ready", None
        elif round_ >= REMEDIATION_LIMIT:
            state["result"], state["next"] = "not_ready_findings", None
        else:
            state["remediation_round"] = round_ + 1
            state["findings"] = outcome["findings"]
            state["next"] = outcome["route"]
            if outcome["route"] == "clarify":
                state["clarify_answered"] = 0


# --- Prompts -------------------------------------------------------------------------------------

TAIL = ("Work non-interactively and never ask questions in prose. "
        "Your final output must be exactly one JSON object and nothing else.")
QUESTION = ('{"id":"<unique id>","prompt":"<question with your recommended answer>",'
            '"choices":["<optional choice>"]}')
ANALYZE_RESULT = (
    'Reply {"phase":"analyze","outcome":"complete","critical":<int>,"high":<int>,"medium":<int>,'
    '"low":<int>,"route":"<clarify|plan|tasks|none>","findings":[{"id":"<id>","severity":"<CRITICAL|HIGH>",'
    '"artifact":"<spec|plan|tasks>","summary":"<text>"}],"report":"<full report>"}. Counts are JSON '
    "integers. findings lists every CRITICAL and HIGH finding with the earliest artifact it affects. "
    "route is clarify if any finding affects spec, else plan if any affects plan, else tasks; it is "
    "none exactly when critical and high are both 0."
)


def decision_clause(phase: str) -> str:
    return ("If a user decision is required before you can finish, do not perform any work that depends "
            f'on it; reply {{"phase":"{phase}","outcome":"decision","questions":[{QUESTION}]}} '
            "(omit choices for free text).")


def continuation_clause(state: dict) -> str:
    pending = state["pending"]
    request = {"phase": pending["phase"], "outcome": "decision", "questions": pending["questions"]}
    return (f"This continues your earlier request {dumps(request)}. "
            f"The user's answers payload is {dumps({'answers': state['answers']})}. "
            "Use each answer exactly as given. Do not request another decision.")


def build_prompt(state: dict, phase: str, continuation: bool) -> str:
    parts = [f"Graduate feature directory: {state['feature']}."]
    findings = state["findings"] if state["remediation_round"] else []
    if findings and phase != "analyze":
        parts.append(f"Analyze findings to remediate: {dumps(findings)}.")
    complete = f'reply {{"phase":"{phase}","outcome":"complete"}}'
    if phase == "clarify":
        if continuation:
            target = "and resolve the listed specification findings" if findings else ""
            parts += [continuation_clause(state),
                      f"Apply the user's answers to spec.md {target}".rstrip() + f". When finished, {complete}."]
        elif findings:
            parts.append(
                "Identify the clarification questions needed to resolve the listed findings that affect "
                "the specification. If you need user decisions, do not edit any file and reply "
                f'{{"phase":"clarify","outcome":"decision","questions":[{QUESTION}]}} (omit choices for '
                f"free text). Otherwise resolve the findings in spec.md and {complete}.")
        else:
            parts.append(
                "Discovery only: identify clarification questions for spec.md without editing any file. "
                f'If there are none, {complete}. Otherwise reply {{"phase":"clarify","outcome":"decision",'
                f'"questions":[...]}} with at most 5 questions, each {QUESTION} (omit choices for free text).')
    elif phase in ("plan", "tasks"):
        work = ("Create or update plan.md and its design artifacts." if phase == "plan"
                else "Create or update tasks.md from the current design artifacts.")
        parts.append(work)
        parts.append(continuation_clause(state) if continuation else decision_clause(phase))
        parts.append(f"When finished, {complete}.")
    else:
        parts.append("Analyze spec.md, plan.md and tasks.md read-only.")
        parts.append(continuation_clause(state) if continuation else decision_clause(phase))
        parts.append(ANALYZE_RESULT)
    parts.append(TAIL)
    return " ".join(parts)


# --- Subcommands ---------------------------------------------------------------------------------

def is_continuation(state: dict) -> bool:
    return state["answers"] is not None and state["pending"] is not None


def phase_due(state: dict) -> bool:
    return state["result"] is None and state["next"] is not None and (
        state["pending"] is None or state["answers"] is not None)


def record_failure(state: dict, kind: str, message: str, holder: str, phase=None, round_=None) -> None:
    state["failure"] = {
        "phase": phase if phase is not None else state["next"],
        "round": round_ if round_ is not None else state["remediation_round"],
        "kind": kind, "message": message, "run": holder,
    }
    state["history"].append({"phase": state["failure"]["phase"], "round": state["failure"]["round"],
                             "outcome": kind})


def command_begin(root: Path, feature: str, holder: str | None, regenerate: str | None) -> dict:
    require_consent(root)
    if not (root / feature / "spec.md").is_file():
        raise ControllerError("usage", f"{feature}/spec.md does not exist.")
    folder = graduation_dir(root, feature)
    state = load_state(folder, feature)
    holder = holder or secrets.token_hex(16)
    acquire_lease(folder, holder)
    try:
        if state is not None and state["result"] is not None:
            archive_state(folder)
            state = None
        if state is None:
            existing = [name for name in ("plan.md", "tasks.md") if (root / feature / name).exists()]
            confirmed = (regenerate or "").strip().lower() == "confirmed"
            if existing and not confirmed:
                raise ControllerError(
                    "regenerate_unconfirmed",
                    f"{' and '.join(existing)} already exist; confirm regeneration with regenerate=confirmed.")
            state = new_state(feature, confirmed)
        elif state["in_flight"] is not None:
            state["history"].append({**state["in_flight"], "outcome": "interrupted"})
            state["in_flight"] = None
        save_state(folder, state)
    except ControllerError:
        release_lease(folder, holder)
        raise
    return {"holder": holder}


def command_next(root: Path, feature: str, holder: str) -> dict:
    folder = graduation_dir(root, feature)
    state = load_state(folder, feature)
    if state is None:
        raise ControllerError("state_invalid", "No graduation is in progress; start it with begin.")
    renew_lease(folder, holder)
    failed_here = state["failure"] is not None and state["failure"]["run"] == holder
    if failed_here or not phase_due(state):
        return {"action": "stop"}
    phase = state["next"]
    continuation = is_continuation(state)
    if continuation and state["pending"]["phase"] != phase:
        raise ControllerError("state_invalid", "Pending answers belong to another phase.")
    outcome_path = folder / "outcome.json"
    if outcome_path.exists():
        outcome_path.unlink()
    request = {"phase": phase, "round": state["remediation_round"], "continuation": continuation,
               "prompt": build_prompt(state, phase, continuation), "outcome": str(outcome_path.resolve())}
    request_path = folder / "request.json"
    write_atomic(request_path, json.dumps(request, ensure_ascii=False, indent=2) + "\n")
    state["in_flight"] = {"phase": phase, "round": state["remediation_round"]}
    save_state(folder, state)
    return {"action": "phase", "request": str(request_path.resolve())}


def command_record(root: Path, feature: str, holder: str) -> dict:
    folder = graduation_dir(root, feature)
    state = load_state(folder, feature)
    if state is None or state["in_flight"] is None:
        raise ControllerError("state_invalid", "No phase request is outstanding.")
    renew_lease(folder, holder)
    phase, round_ = state["in_flight"]["phase"], state["in_flight"]["round"]
    continuation = is_continuation(state)
    try:
        outcome = read_outcome(folder, phase, continuation)
    except PhaseFailure as failure:
        record_failure(state, failure.kind, failure.message, holder, phase, round_)
        state["in_flight"] = None
        save_state(folder, state)
        return {"recorded": "failure", "kind": failure.kind}
    state["failure"] = None
    apply_outcome(state, outcome, continuation)
    state["history"].append({"phase": phase, "round": round_, "outcome": outcome["outcome"]})
    state["in_flight"] = None
    save_state(folder, state)
    return {"recorded": outcome["outcome"], "next": state["next"], "result": state["result"]}


def command_end(root: Path, feature: str, holder: str) -> dict:
    folder = graduation_dir(root, feature)
    lease = read_lease(folder)
    if not holder or not lease or lease.get("holder") != holder:
        return {"released": False}
    state = load_state(folder, feature)
    try:
        if state is None:
            return {"released": True}
        if state["in_flight"] is not None:
            in_flight = state["in_flight"]
            raise ControllerError("phase_error", f"The {in_flight['phase']} phase (round {in_flight['round']}) "
                                  "did not finish. Run Graduate again to continue.")
        failure = state["failure"]
        if failure is not None and failure["run"] == holder:
            raise ControllerError(failure["kind"], failure["message"])
        if phase_due(state):
            record_failure(state, "budget_exhausted",
                           "The workflow reached its iteration budget before the graduation finished. "
                           "Run Graduate again to continue.", holder)
            save_state(folder, state)
            raise ControllerError("budget_exhausted", state["failure"]["message"])
        return {"released": True, "result": state["result"]}
    finally:
        release_lease(folder, holder)


def status_name(state: dict | None, lease: dict | None) -> str:
    if state is None:
        return "new"
    if state["result"] is not None:
        return "done"
    if lease_fresh(lease):
        return "running"
    if state["in_flight"] is not None:
        return "interrupted"
    if state["failure"] is not None:
        return "failed"
    if state["pending"] is not None and state["answers"] is None:
        return "waiting"
    return "ready_to_run"


def command_status(root: Path, feature: str) -> dict:
    folder = graduation_dir(root, feature)
    state = load_state(folder, feature)
    lease = read_lease(folder)
    name = status_name(state, lease)
    failure = None
    if name == "interrupted":
        failure = {**state["in_flight"], "kind": "phase_error",
                   "message": "The phase did not finish; the run was interrupted."}
    elif state is not None and state["failure"] is not None:
        failure = {key: state["failure"][key] for key in ("phase", "round", "kind", "message")}
    analyze = state["last_analyze"] if state else None
    return {
        "feature": feature,
        "state": name,
        "next": state["next"] if state else "clarify",
        "remediation_round": state["remediation_round"] if state else 0,
        "clarify_answered": state["clarify_answered"] if state else 0,
        "pending": state["pending"] if state and (state["answers"] is None or state["result"]) else None,
        "failure": failure,
        "result": state["result"] if state else None,
        "analyze": None if analyze is None else {
            key: analyze.get(key) for key in ("critical", "high", "medium", "low", "route", "findings", "report")},
        "artifacts": {name_: (root / feature / f"{name_}.md").exists() for name_ in ("spec", "plan", "tasks")},
        "lease": lease_summary(lease),
    }


def validate_answers(pending: dict, payload) -> dict:
    if not isinstance(payload, dict) or set(payload) != {"answers"} or not isinstance(payload["answers"], dict):
        raise ControllerError("invalid_answers", 'The payload must be {"answers": {"<question id>": "<answer>"}}.')
    answers = payload["answers"]
    questions = {question["id"]: question for question in pending["questions"]}
    if set(answers) != set(questions):
        missing = sorted(set(questions) - set(answers))
        extra = sorted(set(answers) - set(questions))
        raise ControllerError("invalid_answers",
                              f"Answer exactly the pending questions (missing: {missing}, unknown: {extra}).")
    for qid, answer in answers.items():
        if not isinstance(answer, str) or not answer:
            raise ControllerError("invalid_answers", f"The answer to {qid} must be non-empty text.")
        choices = questions[qid].get("choices")
        if choices and answer not in choices:
            raise ControllerError("invalid_answers", f"The answer to {qid} must be one of {choices}.")
    return answers


def command_answer(root: Path, feature: str, payload_text: str) -> dict:
    folder = graduation_dir(root, feature)
    state = load_state(folder, feature)
    if state is None or state["pending"] is None or state["result"] is not None:
        raise ControllerError("invalid_answers", "No questions are waiting for answers.")
    if lease_fresh(read_lease(folder)):
        raise lease_held_error(read_lease(folder))
    try:
        payload = decode(payload_text)
    except ValueError as error:
        raise ControllerError("invalid_answers", f"The answers are not valid JSON: {error}") from None
    state["answers"] = validate_answers(state["pending"], payload)
    save_state(folder, state)
    return {"recorded": sorted(state["answers"])}


def run(argv: list[str], root: Path | None = None) -> tuple[int, dict]:
    parser = argparse.ArgumentParser(prog="graduate.py", add_help=False)
    parser.add_argument("subcommand")
    parser.add_argument("action", nargs="?")
    parser.add_argument("--feature", default=os.environ.get("GRADUATE_FEATURE"))
    parser.add_argument("--holder", default=os.environ.get("GRADUATE_HOLDER"))
    parser.add_argument("--regenerate", default=os.environ.get("GRADUATE_REGENERATE"))
    parser.add_argument("--payload")
    root = (root or Path.cwd()).resolve()
    try:
        try:
            args = parser.parse_args(argv)
        except SystemExit:
            raise ControllerError("usage", "Usage: graduate.py <subcommand> [options]") from None
        if args.subcommand == "consent":
            handlers = {"status": lambda: {"consent": consent_state(root), "text": CONSENT_TEXT},
                        "grant": lambda: grant_consent(root), "revoke": lambda: revoke_consent(root)}
            if args.action not in handlers:
                raise ControllerError("usage", "Usage: graduate.py consent status|grant|revoke")
            return 0, handlers[args.action]()
        if args.action is not None:
            raise ControllerError("usage", f"Unexpected argument {args.action!r}.")
        feature = normalize_feature(root, args.feature)
        if args.subcommand == "status":
            return 0, command_status(root, feature)
        if args.subcommand == "answer":
            payload = args.payload if args.payload is not None else sys.stdin.read()
            return 0, command_answer(root, feature, payload)
        if args.subcommand == "begin":
            return 0, command_begin(root, feature, args.holder, args.regenerate)
        if args.subcommand in ("next", "record", "end"):
            if not args.holder:
                raise ControllerError("usage", "A holder token is required (--holder or GRADUATE_HOLDER).")
            handler = {"next": command_next, "record": command_record, "end": command_end}[args.subcommand]
            return 0, handler(root, feature, args.holder)
        raise ControllerError("usage", f"Unknown subcommand {args.subcommand!r}.")
    except ControllerError as error:
        return 1, {"error": error.message, "kind": error.kind, **error.details}


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    code, result = run(sys.argv[1:])
    print(dumps(result))
    if code:
        print(f"Graduate: {result['error']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())

import re
from pathlib import PurePosixPath

from backend.storage import get_investigation, get_trace


SAFE_EVENT_ATTRIBUTES = {
    "round",
    "prompt_tokens",
    "completion_tokens",
    "tool_call_count",
    "match_count",
    "file_count",
    "content_characters",
    "cached",
    "truncated",
    "result_status",
    "report_source",
    "stop_reason",
    "report_length",
}


def _safe_path(value):
    if not isinstance(value, str) or not value.strip():
        return None

    normalized = value.replace("\\", "/")

    if "\x00" in normalized or normalized.startswith("/"):
        return None

    if re.match(r"^[a-zA-Z]:", normalized) or normalized.startswith("//"):
        return None

    path = PurePosixPath(normalized)

    if ".." in path.parts or str(path) in {"", "."}:
        return None

    return str(path)


def _safe_event_attributes(event):
    attributes = event.get("attributes") or {}

    if not isinstance(attributes, dict):
        return {}

    return {
        key: value
        for key, value in attributes.items()
        if key in SAFE_EVENT_ATTRIBUTES
        and isinstance(value, (str, int, float, bool, type(None)))
    }


def _summarize_tool_result(tool_name, result):
    if not isinstance(result, dict):
        return {"result_type": type(result).__name__}

    if "error" in result:
        return {
            "outcome": "error",
            "error_present": True,
        }

    summary = {"outcome": "recorded"}

    if tool_name == "read_repository_file":
        path = _safe_path(result.get("path"))
        if path:
            summary["path"] = path

        content = result.get("content")
        if isinstance(content, str):
            summary["content_characters"] = len(content)

        summary["truncated"] = bool(result.get("truncated", False))

    elif tool_name == "list_repository_files":
        files = result.get("files", [])
        safe_files = [
            path for value in files
            if (path := _safe_path(value)) is not None
        ] if isinstance(files, list) else []

        summary["file_count"] = len(safe_files)
        summary["files"] = safe_files[:100]
        summary["truncated"] = bool(result.get("truncated", False))

    elif tool_name == "search_repository":
        matches = result.get("matches", [])
        references = []

        if isinstance(matches, list):
            for match in matches:
                if not isinstance(match, dict):
                    continue

                path = _safe_path(match.get("path"))
                line = match.get("line")

                if (
                    path
                    and isinstance(line, int)
                    and not isinstance(line, bool)
                    and line > 0
                ):
                    references.append({"path": path, "line": line})

        summary["match_count"] = len(references)
        summary["matches"] = references[:100]
        summary["truncated"] = bool(result.get("truncated", False))

    return summary


def build_incident_replay(investigation_id):
    investigation = get_investigation(investigation_id)

    if investigation is None:
        return None

    trace = get_trace(investigation_id)
    result = investigation.get("result") or {}

    if not isinstance(result, dict):
        result = {}

    events = trace.get("events", []) if trace else []
    if not isinstance(events, list):
        events = []

    evidence = result.get("evidence", [])
    if not isinstance(evidence, list):
        evidence = []

    tool_events = [
        event for event in events
        if isinstance(event, dict)
        and event.get("event_type") == "tool_call"
    ]

    evidence_by_event = {}
    for index, event in enumerate(tool_events):
        if index < len(evidence) and isinstance(evidence[index], dict):
            evidence_by_event[event.get("event_id")] = evidence[index]

    ordered_events = sorted(
        enumerate(events),
        key=lambda item: (
            item[1].get("started_at") or "",
            item[0]
        ) if isinstance(item[1], dict) else ("", item[0])
    )

    steps = []
    first_failure = None

    for sequence, (_, event) in enumerate(ordered_events, start=1):
        if not isinstance(event, dict) or not event.get("event_id"):
            continue

        event_id = event["event_id"]
        event_type = event.get("event_type", "unknown")
        status = event.get("status", "unknown")

        step = {
            "sequence": len(steps) + 1,
            "event_id": event_id,
            "parent_event_id": event.get("parent_event_id"),
            "event_type": event_type,
            "name": event.get("name") or event_type,
            "status": status,
            "started_at": event.get("started_at"),
            "ended_at": event.get("ended_at"),
            "duration_ms": event.get("duration_ms"),
            "attributes": _safe_event_attributes(event),
        }

        if event_type == "tool_call":
            evidence_item = evidence_by_event.get(event_id)

            if evidence_item:
                tool_name = evidence_item.get("tool", step["name"])
                arguments = evidence_item.get("arguments") or {}
                tool_result = evidence_item.get("result")

                step["tool"] = tool_name
                step["input"] = {
                    "argument_keys": sorted(arguments.keys())
                    if isinstance(arguments, dict) else []
                }

                if isinstance(arguments, dict):
                    path = _safe_path(arguments.get("path"))
                    if path:
                        step["input"]["path"] = path

                step["output"] = _summarize_tool_result(
                    tool_name,
                    tool_result
                )

                if step["output"].get("outcome") == "error":
                    status = "error"
                    step["status"] = status

        failed = status in {"error", "failed"}
        if failed and first_failure is None:
            first_failure = {
                "sequence": len(steps) + 1,
                "event_id": event_id,
                "event_type": event_type,
                "name": step["name"],
                "status": status,
            }

        steps.append(step)

    return {
        "investigation_id": investigation_id,
        "trace_available": trace is not None,
        "trace_status": trace.get("status") if trace else None,
        "started_at": trace.get("started_at") if trace else None,
        "ended_at": trace.get("ended_at") if trace else None,
        "report_source": result.get("report_source"),
        "stop_reason": result.get("stop_reason"),
        "metrics": result.get("metrics", {}),
        "steps": steps,
        "first_failure": first_failure,
        "summary": {
            "step_count": len(steps),
            "failure_detected": first_failure is not None,
            "replay_mode": "recorded",
            "agent_reexecuted": False,
        },
    }

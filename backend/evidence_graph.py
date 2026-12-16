
from pathlib import PurePosixPath

from backend.storage import get_investigation, get_trace


def _safe_relative_path(value):
    if not isinstance(value, str) or not value.strip():
        return None

    path = PurePosixPath(value.replace("\\", "/"))

    if path.is_absolute() or ".." in path.parts:
        return None

    normalized = str(path)

    if normalized in {"", "."}:
        return None

    return normalized


def build_evidence_graph(investigation_id: str):
    investigation = get_investigation(investigation_id)

    if investigation is None:
        return None

    result = investigation.get("result") or {}
    trace = get_trace(investigation_id)

    nodes = []
    edges = []
    node_ids = set()
    edge_ids = set()

    def add_node(node):
        if node["id"] not in node_ids:
            nodes.append(node)
            node_ids.add(node["id"])

    def add_edge(source, target, relationship, provenance):
        edge_id = f"{source}:{relationship}:{target}"

        if source == target or edge_id in edge_ids:
            return

        edge_ids.add(edge_id)
        edges.append({
            "id": edge_id,
            "source": source,
            "target": target,
            "relationship": relationship,
            "provenance": provenance
        })

    investigation_node_id = f"investigation:{investigation_id}"

    repository = investigation.get("repository") or ""

    add_node({
        "id": investigation_node_id,
        "type": "investigation",
        "label": investigation_id[:8],
        "status": "recorded",
        "details": {
            "created_at": investigation.get("created_at"),
            "repository": PurePosixPath(
                repository.replace("\\", "/")
            ).name
        }
    })

    if trace is None:
        return {
            "investigation_id": investigation_id,
            "nodes": nodes,
            "edges": edges,
            "summary": {
                "node_count": len(nodes),
                "edge_count": len(edges),
                "trace_available": False,
                "findings_available": False
            }
        }

    events = trace.get("events") or []
    event_ids = set()

    for event in events:
        event_id = event.get("event_id")

        if not event_id:
            continue

        graph_id = f"event:{event_id}"
        event_ids.add(event_id)

        attributes = event.get("attributes") or {}

        add_node({
            "id": graph_id,
            "type": "trace_event",
            "label": event.get("name") or event.get("event_type", "event"),
            "status": event.get("status", "unknown"),
            "details": {
                "event_type": event.get("event_type"),
                "started_at": event.get("started_at"),
                "ended_at": event.get("ended_at"),
                "duration_ms": event.get("duration_ms")
            }
        })

        parent_id = event.get("parent_event_id")

        if parent_id and parent_id in event_ids:
            add_edge(
                f"event:{parent_id}",
                graph_id,
                "executed",
                "persisted_trace_parent"
            )

    root_event_id = trace.get("root_event_id")

    if root_event_id in event_ids:
        add_edge(
            investigation_node_id,
            f"event:{root_event_id}",
            "has_trace",
            "persisted_trace"
        )

    evidence_items = result.get("evidence") or []
    tool_events = [
        event for event in events
        if event.get("event_type") == "tool_call"
    ]

    for index, item in enumerate(evidence_items):
        if not isinstance(item, dict):
            continue

        tool_event = tool_events[index] if index < len(tool_events) else None

        if tool_event is None:
            continue

        tool_event_id = tool_event.get("event_id")

        if tool_event_id not in event_ids:
            continue

        tool_node_id = f"event:{tool_event_id}"
        result_data = item.get("result") or {}

        if not isinstance(result_data, dict):
            continue

        tool_name = item.get("tool", "unknown_tool")
        tool_status = (
            "error" if "error" in result_data else "observed"
        )

        evidence_node_id = f"evidence:{tool_event_id}"

        evidence_label = (
            f"{tool_name}: failed"
            if tool_status == "error"
            else f"{tool_name}: recorded result"
        )

        add_node({
            "id": evidence_node_id,
            "type": "evidence",
            "label": evidence_label,
            "status": tool_status,
            "details": {
                "source_tool": tool_name,
                "evidence_kind": "tool_result",
                "cached": bool((tool_event.get("attributes") or {}).get("cached", False))
            }
        })

        add_edge(
            tool_node_id,
            evidence_node_id,
            "produced",
            "recorded_tool_execution"
        )

        if tool_status == "error":
            continue

        paths = []

        if tool_name == "read_repository_file":
            path = _safe_relative_path(result_data.get("path"))

            if path:
                paths.append((path, None, "read"))

        elif tool_name == "list_repository_files":
            for path_value in result_data.get("files", [])[:200]:
                path = _safe_relative_path(path_value)

                if path:
                    paths.append((path, None, "listed"))

        elif tool_name == "search_repository":
            for match in result_data.get("matches", [])[:200]:
                if not isinstance(match, dict):
                    continue

                path = _safe_relative_path(match.get("path"))
                line = match.get("line")

                if (
                    path
                    and isinstance(line, int)
                    and not isinstance(line, bool)
                    and line > 0
                ):
                    paths.append((path, line, "matched"))

        for path, line, relationship in paths:
            file_node_id = f"file:{path}"

            add_node({
                "id": file_node_id,
                "type": "file",
                "label": path,
                "status": "observed",
                "details": {
                    "repository_relative": True
                }
            })

            if line is not None:
                reference_node_id = (
                    f"reference:{tool_event_id}:{path}:{line}"
                )

                add_node({
                    "id": reference_node_id,
                    "type": "evidence",
                    "label": f"{path}:{line}",
                    "status": "observed",
                    "details": {
                        "evidence_kind": "search_match",
                        "line": line,
                        "source_tool": tool_name
                    }
                })

                add_edge(
                    evidence_node_id,
                    reference_node_id,
                    "contains_reference",
                    "recorded_search_result"
                )

                add_edge(
                    reference_node_id,
                    file_node_id,
                    "located_in",
                    "recorded_repository_path"
                )
            else:
                add_edge(
                    evidence_node_id,
                    file_node_id,
                    relationship,
                    "recorded_tool_result"
                )

    report_event = next(
        (
            event for event in events
            if event.get("event_type") == "report"
        ),
        None
    )

    if report_event:
        report_node_id = f"report:{investigation_id}"

        add_node({
            "id": report_node_id,
            "type": "report",
            "label": "Investigation report",
            "status": result.get("report_source", "unknown"),
            "details": {
                "report_source": result.get("report_source"),
                "stop_reason": result.get("stop_reason"),
                "length": len(result.get("report") or "")
            }
        })

        add_edge(
            f"event:{report_event['event_id']}",
            report_node_id,
            "generated",
            "persisted_report_event"
        )

    return {
        "investigation_id": investigation_id,
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "trace_available": True,
            "findings_available": False
        }
    }

import uuid

import backend.storage as storage
from agent.tracing import TraceRecorder
from backend.evidence_graph import build_evidence_graph


def test_graph_builds_trace_and_repository_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    investigation_id = str(uuid.uuid4())
    trace = TraceRecorder(investigation_id)

    model_id = trace.start_event(
        "model_call",
        "test-model",
        parent_event_id=trace.root_event_id
    )
    trace.end_event(model_id, "success")

    tool_id = trace.start_event(
        "tool_call",
        "search_repository",
        parent_event_id=model_id
    )
    trace.end_event(tool_id, "success", {"match_count": 1})

    report_id = trace.start_event(
        "report",
        "investigation_report",
        parent_event_id=trace.root_event_id
    )
    trace.end_event(report_id, "success")
    trace.finish("completed")

    result = {
        "investigation_id": investigation_id,
        "trace_id": investigation_id,
        "report": "A test report.",
        "report_source": "model",
        "stop_reason": "model_completed",
        "evidence": [
            {
                "tool": "search_repository",
                "arguments": {"query": "secret"},
                "result": {
                    "matches": [
                        {
                            "path": "src/main.py",
                            "line": 12,
                            "text": "secret_value = True"
                        }
                    ],
                    "truncated": False
                }
            }
        ],
        "trace_events": trace.events
    }

    storage.save_investigation(str(tmp_path), "Test issue", result)

    graph = build_evidence_graph(investigation_id)

    node_types = {node["type"] for node in graph["nodes"]}
    relationships = {edge["relationship"] for edge in graph["edges"]}

    assert graph["summary"]["trace_available"] is True
    assert graph["summary"]["findings_available"] is False
    assert {"investigation", "trace_event", "evidence", "file", "report"} <= node_types
    assert {"has_trace", "executed", "produced", "contains_reference", "located_in", "generated"} <= relationships

    file_node = next(
        node for node in graph["nodes"]
        if node["type"] == "file"
    )
    assert file_node["label"] == "src/main.py"

    reference_node = next(
        node for node in graph["nodes"]
        if node["details"].get("evidence_kind") == "search_match"
    )
    assert reference_node["details"]["line"] == 12

    serialized = str(graph)
    assert "secret_value" not in serialized
    assert '"query"' not in serialized


def test_graph_marks_failed_tool_without_creating_file_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    investigation_id = str(uuid.uuid4())
    trace = TraceRecorder(investigation_id)

    tool_id = trace.start_event(
        "tool_call",
        "read_repository_file",
        parent_event_id=trace.root_event_id
    )
    trace.end_event(tool_id, "error")

    trace.finish("completed_with_fallback")

    storage.save_investigation(
        str(tmp_path),
        "Test issue",
        {
            "investigation_id": investigation_id,
            "trace_id": investigation_id,
            "report": "Fallback report",
            "evidence": [
                {
                    "tool": "read_repository_file",
                    "arguments": {"path": "missing.py"},
                    "result": {"error": "File not found"}
                }
            ],
            "trace_events": trace.events
        }
    )

    graph = build_evidence_graph(investigation_id)

    evidence_nodes = [
        node for node in graph["nodes"]
        if node["type"] == "evidence"
    ]

    assert len(evidence_nodes) == 1
    assert evidence_nodes[0]["status"] == "error"
    assert not any(node["type"] == "file" for node in graph["nodes"])


def test_graph_handles_legacy_investigation_without_trace(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    with storage.connect() as connection:
        connection.execute(
            """
            INSERT INTO investigations
            (investigation_id, repository, issue, result_json)
            VALUES (?, ?, ?, ?)
            """,
            (
                "legacy-graph",
                str(tmp_path),
                "Legacy issue",
                '{"report":"Old report"}'
            )
        )

    graph = build_evidence_graph("legacy-graph")

    assert graph is not None
    assert graph["summary"]["trace_available"] is False
    assert graph["summary"]["node_count"] == 1
    assert graph["edges"] == []


def test_graph_rejects_unknown_investigation():
    assert build_evidence_graph("does-not-exist") is None


def test_graph_does_not_expose_absolute_or_traversal_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    investigation_id = str(uuid.uuid4())
    trace = TraceRecorder(investigation_id)

    tool_id = trace.start_event(
        "tool_call",
        "read_repository_file",
        parent_event_id=trace.root_event_id
    )
    trace.end_event(tool_id, "success")
    trace.finish("completed")

    storage.save_investigation(
        str(tmp_path),
        "Path safety test",
        {
            "investigation_id": investigation_id,
            "trace_id": investigation_id,
            "report": "Report",
            "evidence": [
                {
                    "tool": "read_repository_file",
                    "arguments": {},
                    "result": {
                        "path": "../../outside.py",
                        "content": "private content"
                    }
                }
            ],
            "trace_events": trace.events
        }
    )

    graph = build_evidence_graph(investigation_id)

    assert not any(node["type"] == "file" for node in graph["nodes"])
    assert "../../outside.py" not in str(graph)
    assert "private content" not in str(graph)

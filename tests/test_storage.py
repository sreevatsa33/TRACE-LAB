import uuid

import backend.storage as storage
from agent.tracing import TraceRecorder


def test_trace_persistence_and_retrieval(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    investigation_id = str(uuid.uuid4())
    trace = TraceRecorder(investigation_id)

    model_id = trace.start_event(
        "model_call",
        "test-model",
        parent_event_id=trace.root_event_id,
        attributes={"prompt_tokens": 10}
    )
    trace.end_event(model_id, "success", {"completion_tokens": 5})
    trace.finish("completed")

    result = {
        "investigation_id": investigation_id,
        "trace_id": investigation_id,
        "report": "Test report",
        "trace_events": trace.events
    }

    storage.save_investigation(
        str(tmp_path),
        "Test issue",
        result
    )

    retrieved = storage.get_trace(investigation_id)

    assert retrieved is not None
    assert retrieved["trace_id"] == investigation_id
    assert retrieved["status"] == "completed"
    assert len(retrieved["events"]) == 2
    assert retrieved["events"][1]["parent_event_id"] == trace.root_event_id
    assert retrieved["events"][1]["attributes"]["prompt_tokens"] == 10

    investigation = storage.get_investigation(investigation_id)
    assert investigation["result"]["report"] == "Test report"


def test_database_initialization_is_repeatable(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")

    storage.initialize_database()
    storage.initialize_database()

    assert storage.DATABASE_PATH.exists()


def test_legacy_investigations_remain_readable(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    with storage.connect() as connection:
        connection.execute(
            """
            INSERT INTO investigations
            (investigation_id, repository, issue, result_json)
            VALUES (?, ?, ?, ?)
            """,
            ("legacy-1", "/tmp/repository", "Old issue", '{"report":"Old report"}')
        )

    result = storage.get_investigation("legacy-1")

    assert result is not None
    assert result["result"]["report"] == "Old report"
    assert storage.get_trace("legacy-1") is None
def test_investigation_listing_search_and_pagination(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    for index in range(3):
        investigation_id = f"investigation-{index}"
        trace = TraceRecorder(investigation_id)
        trace.finish("completed" if index != 1 else "failed")

        storage.save_investigation(
            str(tmp_path / f"repo-{index}"),
            f"Problem number {index}",
            {
                "investigation_id": investigation_id,
                "trace_id": investigation_id,
                "report": f"Report {index}",
                "trace_events": trace.events,
                "metrics": {
                    "duration_seconds": 1.5,
                    "model_calls": 2,
                    "tool_calls": 3,
                    "total_tokens": 100
                }
            }
        )

    first_page = storage.list_investigations(limit=2, offset=0)
    second_page = storage.list_investigations(limit=2, offset=2)

    assert first_page["total"] == 3
    assert len(first_page["items"]) == 2
    assert len(second_page["items"]) == 1

    failed = storage.list_investigations(status="failed")
    assert failed["total"] == 1
    assert failed["items"][0]["severity"] == "critical"

    searched = storage.list_investigations(search="Problem number 2")
    assert searched["total"] == 1
    assert searched["items"][0]["investigation_id"] == "investigation-2"


def test_dashboard_summary_uses_recorded_trace_status(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    statuses = [
        "completed",
        "completed",
        "completed_with_fallback",
        "failed"
    ]

    for index, status in enumerate(statuses):
        investigation_id = f"summary-{index}"
        trace = TraceRecorder(investigation_id)
        trace.finish(status)

        storage.save_investigation(
            str(tmp_path),
            f"Issue {index}",
            {
                "investigation_id": investigation_id,
                "trace_id": investigation_id,
                "report": f"Report {index}",
                "trace_events": trace.events
            }
        )

    summary = storage.get_dashboard_summary()

    assert summary["total"] == 4
    assert summary["completed"] == 2
    assert summary["completed_with_fallback"] == 1
    assert summary["failed"] == 1
    assert summary["unknown"] == 0
    assert summary["success_rate"] == 50.0
    assert summary["severity_counts"] == {
        "critical": 1,
        "medium": 1,
        "low": 2,
        "unknown": 0
    }


def test_dashboard_summary_handles_empty_database(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "test.db")
    storage.initialize_database()

    summary = storage.get_dashboard_summary()

    assert summary["total"] == 0
    assert summary["success_rate"] == 0.0
    assert summary["severity_counts"]["critical"] == 0
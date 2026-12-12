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

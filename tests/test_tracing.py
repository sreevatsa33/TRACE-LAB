from agent.tracing import TraceRecorder


def test_trace_events_have_parent_relationships():
    trace = TraceRecorder("trace-1")
    root_id = trace.root_event_id

    model_id = trace.start_event(
        "model_call",
        "test-model",
        parent_event_id=root_id
    )

    tool_id = trace.start_event(
        "tool_call",
        "read_repository_file",
        parent_event_id=model_id,
        attributes={"path": "main.py"}
    )

    trace.end_event(tool_id, "success", {"result": "read"})
    trace.end_event(model_id, "success")
    trace.finish("completed")

    assert len(trace.events) == 3
    assert trace.events[0]["event_id"] == root_id
    assert trace.events[1]["parent_event_id"] == root_id
    assert trace.events[2]["parent_event_id"] == model_id
    assert all(event["trace_id"] == "trace-1" for event in trace.events)
    assert all(event["ended_at"] is not None for event in trace.events)
    assert all(event["duration_ms"] >= 0 for event in trace.events)


def test_trace_event_rejects_double_completion():
    trace = TraceRecorder("trace-2")
    event_id = trace.start_event("tool_call", "test")

    trace.end_event(event_id)

    try:
        trace.end_event(event_id)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected completed events to reject a second completion")


def test_trace_event_rejects_unknown_id():
    trace = TraceRecorder("trace-3")

    try:
        trace.end_event("missing-event")
    except KeyError:
        pass
    else:
        raise AssertionError("Expected unknown event IDs to be rejected")

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend import incident_replay


def test_replay_reconstructs_recorded_steps_and_first_failure(monkeypatch):
    investigation = {
        "result": {
            "report_source": "fallback",
            "stop_reason": "tool_error",
            "metrics": {"model_calls": 1, "tool_calls": 1},
            "evidence": [
                {
                    "tool": "read_repository_file",
                    "arguments": {"path": "src/main.py"},
                    "result": {"error": "File not found"},
                }
            ],
        }
    }

    trace = {
        "status": "completed_with_fallback",
        "started_at": "2026-12-18T10:00:00Z",
        "ended_at": "2026-12-18T10:00:02Z",
        "events": [
            {
                "event_id": "root",
                "parent_event_id": None,
                "event_type": "trace",
                "name": "investigation",
                "status": "completed_with_fallback",
                "started_at": "2026-12-18T10:00:00Z",
                "attributes": {},
            },
            {
                "event_id": "model",
                "parent_event_id": "root",
                "event_type": "model_call",
                "name": "test-model",
                "status": "success",
                "started_at": "2026-12-18T10:00:01Z",
                "attributes": {"prompt_tokens": 120, "secret": "hidden"},
            },
            {
                "event_id": "tool",
                "parent_event_id": "model",
                "event_type": "tool_call",
                "name": "read_repository_file",
                "status": "error",
                "started_at": "2026-12-18T10:00:02Z",
                "attributes": {"cached": False},
            },
        ],
    }

    monkeypatch.setattr(
        incident_replay,
        "get_investigation",
        lambda _: investigation
    )
    monkeypatch.setattr(
        incident_replay,
        "get_trace",
        lambda _: trace
    )

    replay = incident_replay.build_incident_replay("test-id")

    assert replay["summary"]["replay_mode"] == "recorded"
    assert replay["summary"]["agent_reexecuted"] is False
    assert replay["summary"]["step_count"] == 3
    assert replay["first_failure"]["event_id"] == "tool"
    assert replay["steps"][1]["attributes"] == {"prompt_tokens": 120}
    assert replay["steps"][2]["input"]["path"] == "src/main.py"
    assert replay["steps"][2]["output"]["outcome"] == "error"


def test_replay_does_not_expose_prompts_contents_or_tool_arguments(monkeypatch):
    investigation = {
        "result": {
            "evidence": [
                {
                    "tool": "search_repository",
                    "arguments": {
                        "query": "private search prompt",
                        "path": "../../outside.py",
                    },
                    "result": {
                        "matches": [
                            {
                                "path": "src/app.py",
                                "line": 8,
                                "text": "private source snippet",
                            }
                        ]
                    },
                }
            ]
        }
    }

    trace = {
        "events": [
            {
                "event_id": "tool",
                "event_type": "tool_call",
                "name": "search_repository",
                "status": "success",
                "started_at": "2026-12-18T10:00:00Z",
                "attributes": {
                    "query": "private event attribute",
                    "match_count": 1,
                },
            }
        ]
    }

    monkeypatch.setattr(
        incident_replay,
        "get_investigation",
        lambda _: investigation
    )
    monkeypatch.setattr(
        incident_replay,
        "get_trace",
        lambda _: trace
    )

    replay = incident_replay.build_incident_replay("test-id")
    serialized = str(replay)

    assert "private search prompt" not in serialized
    assert "private source snippet" not in serialized
    assert "private event attribute" not in serialized
    assert "../../outside.py" not in serialized
    assert replay["steps"][0]["output"]["matches"] == [
        {"path": "src/app.py", "line": 8}
    ]


def test_replay_handles_investigation_without_trace(monkeypatch):
    monkeypatch.setattr(
        incident_replay,
        "get_investigation",
        lambda _: {"result": {"evidence": []}}
    )
    monkeypatch.setattr(
        incident_replay,
        "get_trace",
        lambda _: None
    )

    replay = incident_replay.build_incident_replay("legacy-id")

    assert replay["trace_available"] is False
    assert replay["steps"] == []
    assert replay["first_failure"] is None


def test_replay_returns_none_for_unknown_investigation(monkeypatch):
    monkeypatch.setattr(
        incident_replay,
        "get_investigation",
        lambda _: None
    )

    assert incident_replay.build_incident_replay("missing") is None

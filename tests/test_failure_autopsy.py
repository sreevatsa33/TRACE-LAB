import asyncio

from agent.engine import InvestigationEngine
from backend.failure_autopsy import build_failure_autopsy


class FailingProvider:
    model = "test-model"

    async def chat(self, messages, tools):
        raise ConnectionError("Sensitive provider URL or credentials must not leak")


class SuccessfulProvider:
    model = "test-model"

    def __init__(self):
        self.calls = 0

    async def chat(self, messages, tools):
        self.calls += 1

        if self.calls == 1:
            return {
                "choices": [{
                    "message": {
                        "tool_calls": [{
                            "id": "call_1",
                            "function": {
                                "name": "read_repository_file",
                                "arguments": '{"path": "../outside.py"}'
                            }
                        }]
                    }
                }],
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 4
                }
            }

        return {
            "choices": [{
                "message": {
                    "content": "The investigation completed with limited evidence."
                }
            }],
            "usage": {
                "prompt_tokens": 20,
                "completion_tokens": 8
            }
        }


def test_provider_failure_returns_persistable_failed_result(tmp_path):
    engine = InvestigationEngine(FailingProvider())

    result = asyncio.run(
        engine.investigate(str(tmp_path), "Investigate a provider failure")
    )

    root = result["trace_events"][0]
    model_event = next(
        event for event in result["trace_events"]
        if event["event_type"] == "model_call"
    )

    assert root["status"] == "failed"
    assert model_event["status"] == "error"
    assert result["stop_reason"] == "provider_error"
    assert result["report_source"] == "fallback"
    assert result["failure"]["category"] == "model_provider"
    assert result["failure_autopsy"]["classification"] == "model_provider_failure"
    assert result["failure_autopsy"]["severity"] == "critical"
    assert result["failure_autopsy"]["recovered"] is False
    assert "Sensitive provider URL" not in str(result["trace_events"])
    assert "Sensitive provider URL" not in str(result["failure_autopsy"])
    assert result["metrics"]["model_calls"] == 0
    assert result["metrics"]["token_usage_available"] is False


def test_failed_tool_call_is_distinguished_from_investigation_failure(tmp_path):
    engine = InvestigationEngine(SuccessfulProvider())

    result = asyncio.run(
        engine.investigate(str(tmp_path), "Inspect a file")
    )

    assert result["trace_events"][0]["status"] == "completed"
    assert result["report_source"] == "model"
    assert result["failure_autopsy"]["classification"] == "tool_failure_recovered"
    assert result["failure_autopsy"]["severity"] == "medium"
    assert result["failure_autopsy"]["recovered"] is True
    assert len(result["failure_autopsy"]["failed_events"]) == 1


def test_legacy_fallback_result_can_be_autopsied():
    result = {
        "report_source": "fallback",
        "stop_reason": "empty_model_response",
        "trace_events": [{
            "event_type": "trace",
            "status": "completed_with_fallback",
            "attributes": {}
        }]
    }

    autopsy = build_failure_autopsy(result)

    assert autopsy["classification"] == "incomplete_analysis"
    assert autopsy["severity"] == "medium"
    assert autopsy["primary_failure"]["stop_reason"] == "empty_model_response"


def test_successful_result_has_no_failure():
    result = {
        "report_source": "model",
        "stop_reason": "model_completed",
        "trace_events": [{
            "event_type": "trace",
            "status": "completed",
            "attributes": {}
        }]
    }

    autopsy = build_failure_autopsy(result)

    assert autopsy["classification"] == "no_failure_detected"
    assert autopsy["severity"] == "low"
    assert autopsy["failed_events"] == []


def test_failed_investigation_persists_with_trace_and_autopsy(tmp_path, monkeypatch):
    import backend.storage as storage

    monkeypatch.setattr(storage, "DATABASE_PATH", tmp_path / "failure.db")
    storage.initialize_database()

    engine = InvestigationEngine(FailingProvider())
    result = asyncio.run(
        engine.investigate(str(tmp_path), "Investigate a provider failure")
    )

    storage.save_investigation(
        str(tmp_path),
        "Investigate a provider failure",
        result
    )

    investigation = storage.get_investigation(result["investigation_id"])
    trace = storage.get_trace(result["investigation_id"])

    assert investigation is not None
    assert investigation["result"]["failure"]["category"] == "model_provider"
    assert investigation["result"]["failure_autopsy"]["classification"] == "model_provider_failure"

    assert trace is not None
    assert trace["status"] == "failed"
    assert any(
        event["event_type"] == "model_call" and event["status"] == "error"
        for event in trace["events"]
    )

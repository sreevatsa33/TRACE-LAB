import asyncio

from agent.engine import InvestigationEngine, build_fallback_report


class FakeProvider:
    def __init__(self, responses):
        self.responses = iter(responses)

    async def chat(self, messages, tools):
        return next(self.responses)


def test_fallback_report_summarizes_successful_evidence():
    evidence = [
        {
            "tool": "list_repository_files",
            "arguments": {},
            "result": {"files": ["main.py", "README.md"], "truncated": False}
        },
        {
            "tool": "read_repository_file",
            "arguments": {"path": "main.py"},
            "result": {
                "path": "main.py",
                "content": "def main():\n    return True\n",
                "truncated": False
            }
        },
        {
            "tool": "search_repository",
            "arguments": {"query": "return"},
            "result": {
                "matches": [
                    {"path": "main.py", "line": 2, "text": "    return True"}
                ],
                "truncated": False
            }
        }
    ]

    report = build_fallback_report(evidence, "empty_model_response")

    assert "2 repository files" in report
    assert "`main.py`: successfully read 2 lines" in report
    assert "`main.py:2`" in report
    assert "No root cause is asserted" in report


def test_fallback_report_records_tool_errors():
    evidence = [
        {
            "tool": "read_repository_file",
            "arguments": {"path": "/outside/main.py"},
            "result": {"error": "Absolute paths are not permitted"}
        }
    ]

    report = build_fallback_report(evidence, "empty_model_response")

    assert "Absolute paths are not permitted" in report
    assert "No source files were successfully read" in report


def test_investigation_generates_fallback_after_empty_model_response(tmp_path):
    source = tmp_path / "sample.py"
    source.write_text("value = 1\n", encoding="utf-8")

    provider = FakeProvider([
        {
            "choices": [{
                "message": {
                    "tool_calls": [{
                        "id": "call_1",
                        "function": {
                            "name": "read_repository_file",
                            "arguments": '{"path": "sample.py"}'
                        }
                    }]
                }
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}
        },
        {
            "choices": [{
                "message": {"content": None}
            }],
            "usage": {"prompt_tokens": 20, "completion_tokens": 0}
        }
    ])

    engine = InvestigationEngine(provider)
    result = asyncio.run(
        engine.investigate(str(tmp_path), "Inspect sample.py")
    )

    assert result["report_source"] == "fallback"
    assert result["stop_reason"] == "empty_model_response"
    assert "`sample.py`: successfully read 1 lines" in result["report"]
    assert result["metrics"]["model_calls"] == 2
    assert result["metrics"]["tool_calls"] == 1
    assert len(result["evidence"]) == 1
    assert result["trace_id"] == result["investigation_id"]
    assert result["metrics"]["trace_events_count"] == len(result["trace_events"])
    assert result["trace_events"][0]["event_type"] == "trace"
    assert result["trace_events"][0]["status"] == "completed_with_fallback"
    assert any(event["event_type"] == "model_call" for event in result["trace_events"])
    assert any(event["event_type"] == "tool_call" for event in result["trace_events"])
    assert any(event["event_type"] == "report" for event in result["trace_events"])

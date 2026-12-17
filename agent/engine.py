import json
import time
import uuid

from agent.providers.openai_compatible import OpenAICompatibleProvider
from agent.tools.repository import TOOL_DEFINITIONS, execute_tool
from agent.tracing import TraceRecorder
from backend.failure_autopsy import build_failure_autopsy
from backend.observability import sentry_span


SYSTEM_PROMPT = """
You are TRACE-LAB, a repository incident investigation agent.

Investigate the user's reported issue using only the approved repository tools.

Rules:
- Begin by understanding the repository structure.
- Search for relevant implementation and tests.
- The list_repository_files tool accepts an optional path argument. If supplied, it MUST be the exact repository path provided in the user message. Its limit argument is optional. The search_repository tool requires query and optionally accepts limit. The read_repository_file tool requires a repository-relative path. Do not invent arguments.
- Inspect relevant source files and perform targeted searches before producing your final report.
- Never claim to have executed tests or commands.
- Never invent file contents, line numbers, or evidence.
- Distinguish confirmed findings from hypotheses.
- Cite repository-relative file paths and line numbers when available.
- If evidence is insufficient, say so explicitly.
- The backend always supplies the repository path. Never claim that it was not provided.
- Reconcile every successful tool result before writing the report.
- Do not claim that no matching files or evidence exist when successful file reads contain relevant evidence.

Return a structured Markdown investigation report containing:
1. Executive summary
2. Relevant repository architecture
3. Findings and supporting evidence
4. Likely root cause
5. Recommended next steps
6. Remaining uncertainties
"""


def build_tool_trace_attributes(
    name: str,
    arguments: dict,
    result: dict,
    cached: bool
) -> dict:
    attributes = {
        "tool": name,
        "cached": cached,
        "argument_keys": sorted(arguments.keys())
    }

    if name == "read_repository_file":
        attributes["path"] = arguments.get("path")

    if name == "search_repository":
        attributes["match_count"] = len(result.get("matches", []))

    if name == "list_repository_files":
        attributes["file_count"] = len(result.get("files", []))

    if name == "read_repository_file" and isinstance(result.get("content"), str):
        attributes["content_characters"] = len(result["content"])

    if "truncated" in result:
        attributes["truncated"] = bool(result["truncated"])

    attributes["result_status"] = "error" if "error" in result else "success"

    return attributes


def provider_failure_summary(error: Exception) -> str:
    error_type = type(error).__name__

    if "Timeout" in error_type:
        return "The model provider request timed out before returning a response."

    if error_type == "ConnectError":
        return "TRACE-LAB could not establish a connection to the model provider."

    if error_type == "HTTPStatusError":
        status_code = getattr(
            getattr(error, "response", None),
            "status_code",
            None
        )
        if status_code is not None:
            return (
                "The model provider rejected the request "
                f"with HTTP status {status_code}."
            )
        return "The model provider returned an unsuccessful HTTP response."

    if error_type == "JSONDecodeError":
        return "The model provider response could not be decoded as JSON."

    return f"The model provider request failed ({error_type})."


def build_fallback_report(
    evidence: list,
    stop_reason: str,
    failure: dict | None = None
) -> str:
    successful_reads = []
    successful_searches = []
    successful_lists = []
    failures = []

    for item in evidence:
        result = item.get("result") or {}
        tool = item.get("tool", "unknown")

        if "error" in result:
            failures.append(
                f"- `{tool}` with arguments "
                f"`{json.dumps(item.get('arguments', {}), ensure_ascii=False)}`: "
                f"{result['error']}"
            )
            continue

        if tool == "read_repository_file":
            content = result.get("content")
            path = result.get("path")

            if isinstance(content, str) and path:
                line_count = len(content.splitlines())
                successful_reads.append(
                    (path, line_count, result.get("truncated", False))
                )

        elif tool == "search_repository":
            successful_searches.append(result)

        elif tool == "list_repository_files":
            successful_lists.append(result)

    lines = [
        "## Investigation status",
        "",
        "The model did not produce a usable final report. TRACE-LAB generated "
        "this execution summary from the recorded tool evidence.",
        "",
        f"**Stopping reason:** `{stop_reason}`",
        "",
        "This is an evidence inventory, not a model-authored root-cause analysis.",
        ""
    ]

    if failure:
        lines.extend([
            "## Execution failure",
            "",
            failure.get("summary", "The model provider request failed."),
            "",
            f"**Failure type:** `{failure.get('error_type', 'UnknownError')}`",
            ""
        ])

    lines.append("## Repository structure")

    if successful_lists:
        latest = successful_lists[-1]
        files = latest.get("files", [])
        lines.append(f"- Successfully listed {len(files)} repository files.")
        for path in files:
            lines.append(f"  - `{path}`")
        if latest.get("truncated"):
            lines.append("- The file listing was truncated.")
    else:
        lines.append("- No successful repository file listing was recorded.")

    lines.extend(["", "## Source files inspected"])

    if successful_reads:
        for path, line_count, truncated in successful_reads:
            suffix = "; content truncated" if truncated else ""
            lines.append(
                f"- `{path}`: successfully read {line_count} lines{suffix}."
            )
    else:
        lines.append("- No source files were successfully read.")

    lines.extend(["", "## Search results"])

    if successful_searches:
        for result in successful_searches:
            matches = result.get("matches", [])
            if not matches:
                lines.append("- A search completed with no matching lines.")
            else:
                for match in matches:
                    lines.append(
                        f"- `{match.get('path', 'unknown')}:"
                        f"{match.get('line', '?')}`: `{match.get('text', '')}`"
                    )
            if result.get("truncated"):
                lines.append("- Search results were truncated.")
    else:
        lines.append("- No successful repository search was recorded.")

    lines.extend(["", "## Tool failures"])

    if failures:
        lines.extend(failures)
    else:
        lines.append("- No tool failures were recorded.")

    lines.extend([
        "",
        "## Findings and limitations",
        "",
        "- The successful operations above confirm which repository data TRACE-LAB retrieved.",
        "- The available evidence has not been converted into verified code-level findings because the model did not provide a usable analysis.",
        "- No root cause is asserted by this fallback report.",
        "",
        "## Recommended next steps",
        "",
        "- Retry the investigation with a model that can complete the analysis.",
        "- Ensure the requested source files and targeted searches are successfully inspected.",
        "- Verify any proposed finding against the repository source before treating it as confirmed."
    ])

    return "\n".join(lines)


class InvestigationEngine:
    def __init__(
        self,
        provider: OpenAICompatibleProvider,
        max_tool_rounds: int = 6
    ):
        self.provider = provider
        self.max_tool_rounds = max_tool_rounds

    async def investigate(self, repository: str, issue: str) -> dict:
        with sentry_span(
            "trace-lab.investigation",
            {
                "trace_lab.model": getattr(self.provider, "model", "model"),
                "trace_lab.operation": "investigation"
            }
        ):
            return await self._investigate(repository, issue)

    async def _investigate(self, repository: str, issue: str) -> dict:
        investigation_id = str(uuid.uuid4())
        started = time.perf_counter()

        trace = TraceRecorder(
            investigation_id,
            {"repository_name": repository.rstrip("/").rsplit("/", 1)[-1]}
        )

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Repository path: {repository}\n"
                    f"Investigation request: {issue}"
                )
            }
        ]

        evidence = []
        model_calls = 0
        tool_calls = 0
        input_tokens = 0
        output_tokens = 0
        usage_reported_calls = 0
        report = ""
        stop_reason = "unknown"
        report_source = "fallback"
        failure = None

        try:
            for round_number in range(self.max_tool_rounds + 1):
                model_event_id = trace.start_event(
                    "model_call",
                    getattr(self.provider, "model", "model"),
                    parent_event_id=trace.root_event_id,
                    attributes={"round": round_number + 1}
                )

                try:
                    with sentry_span(
                        "trace-lab.model_call",
                        {
                            "trace_lab.round": round_number + 1,
                            "trace_lab.model": getattr(
                                self.provider,
                                "model",
                                "model"
                            )
                        }
                    ):
                        response = await self.provider.chat(
                            messages,
                            TOOL_DEFINITIONS
                        )

                except Exception as error:
                    error_type = type(error).__name__

                    failure = {
                        "category": "model_provider",
                        "stage": "model_call",
                        "error_type": error_type,
                        "summary": provider_failure_summary(error),
                        "recovered": False
                    }

                    trace.end_event(
                        model_event_id,
                        status="error",
                        attributes={
                            "error_type": error_type,
                            "failure_category": "model_provider"
                        }
                    )

                    stop_reason = "provider_error"
                    break

                model_calls += 1

                usage = response.get("usage") or {}
                has_usage = (
                    "prompt_tokens" in usage
                    or "completion_tokens" in usage
                )

                prompt_tokens = usage.get("prompt_tokens", 0) or 0
                completion_tokens = usage.get("completion_tokens", 0) or 0

                if has_usage:
                    usage_reported_calls += 1

                input_tokens += prompt_tokens
                output_tokens += completion_tokens

                choices = response.get("choices") or []

                if not choices:
                    stop_reason = "model_returned_no_choices"
                    trace.end_event(
                        model_event_id,
                        status="incomplete",
                        attributes={
                            "prompt_tokens": prompt_tokens,
                            "completion_tokens": completion_tokens
                        }
                    )
                    break

                message = choices[0].get("message") or {}
                calls = message.get("tool_calls") or []

                trace.end_event(
                    model_event_id,
                    status=(
                        "success"
                        if calls or message.get("content")
                        else "incomplete"
                    ),
                    attributes={
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                        "tool_call_count": len(calls)
                    }
                )

                if not calls:
                    content = message.get("content")

                    if isinstance(content, str) and content.strip():
                        report = content.strip()
                        report_source = "model"
                        stop_reason = "model_completed"
                    else:
                        stop_reason = "empty_model_response"

                    break

                messages.append(message)

                if round_number == self.max_tool_rounds:
                    stop_reason = "tool_execution_limit"
                    break

                batch_results = {}

                for call in calls:
                    tool_calls += 1
                    function = call.get("function", {})
                    name = function.get("name", "")
                    arguments = {}
                    cached = False

                    tool_event_id = trace.start_event(
                        "tool_call",
                        name or "unknown_tool",
                        parent_event_id=model_event_id
                    )

                    try:
                        arguments = json.loads(
                            function.get("arguments") or "{}"
                        )

                        if not isinstance(arguments, dict):
                            raise ValueError(
                                "Tool arguments must be an object"
                            )

                        cache_key = json.dumps(
                            [name, arguments],
                            sort_keys=True
                        )

                        if cache_key in batch_results:
                            result = batch_results[cache_key]
                            cached = True
                        else:
                            with sentry_span(
                                "trace-lab.tool_call",
                                {"trace_lab.tool": name}
                            ):
                                result = execute_tool(
                                    name,
                                    arguments,
                                    repository
                                )

                            batch_results[cache_key] = result

                        if isinstance(result, dict) and "error" in result:
                            tool_status = "error"
                        else:
                            tool_status = "success"

                    except Exception as error:
                        result = {"error": str(error)}
                        tool_status = "error"

                    evidence.append({
                        "tool": name,
                        "arguments": arguments,
                        "result": result
                    })

                    trace.end_event(
                        tool_event_id,
                        status=tool_status,
                        attributes=build_tool_trace_attributes(
                            name,
                            arguments,
                            result,
                            cached
                        )
                    )

                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "content": json.dumps(
                            result,
                            ensure_ascii=False
                        )
                    })

            if not report:
                report = build_fallback_report(
                    evidence,
                    stop_reason,
                    failure
                )

            report_event_id = trace.start_event(
                "report",
                "investigation_report",
                parent_event_id=trace.root_event_id,
                attributes={"report_source": report_source}
            )

            trace.end_event(
                report_event_id,
                status="success",
                attributes={
                    "stop_reason": stop_reason,
                    "report_length": len(report)
                }
            )

            if failure:
                root_status = "failed"
            elif report_source == "model":
                root_status = "completed"
            else:
                root_status = "completed_with_fallback"

            root_attributes = {
                "report_source": report_source,
                "stop_reason": stop_reason
            }

            if failure:
                root_attributes["failure_category"] = failure["category"]
                root_attributes["failure_stage"] = failure["stage"]

            trace.finish(root_status, root_attributes)

        except Exception as error:
            trace.finish(
                "failed",
                {"failure_category": "unexpected_execution_error"}
            )
            raise

        elapsed = time.perf_counter() - started

        result = {
            "investigation_id": investigation_id,
            "trace_id": trace.trace_id,
            "report": report,
            "report_source": report_source,
            "stop_reason": stop_reason,
            "failure": failure,
            "evidence": evidence,
            "trace_events": trace.events,
            "metrics": {
                "duration_seconds": round(elapsed, 4),
                "model_calls": model_calls,
                "tool_calls": tool_calls,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "token_usage_available": usage_reported_calls > 0,
                "usage_reported_calls": usage_reported_calls,
                "trace_events_count": len(trace.events)
            }
        }

        result["failure_autopsy"] = build_failure_autopsy(result)

        return result

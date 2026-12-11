import json
import time
import uuid

from agent.providers.openai_compatible import OpenAICompatibleProvider
from agent.tools.repository import TOOL_DEFINITIONS, execute_tool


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


def build_fallback_report(evidence: list, stop_reason: str) -> str:
    successful_reads = []
    successful_searches = []
    successful_lists = []
    failures = []

    for item in evidence:
        result = item.get("result") or {}
        tool = item.get("tool", "unknown")

        if "error" in result:
            failures.append(
                f"- `{tool}` with arguments `{json.dumps(item.get('arguments', {}), ensure_ascii=False)}`: {result['error']}"
            )
            continue

        if tool == "read_repository_file":
            content = result.get("content")
            path = result.get("path")

            if isinstance(content, str) and path:
                line_count = len(content.splitlines())
                successful_reads.append((path, line_count, result.get("truncated", False)))

        elif tool == "search_repository":
            successful_searches.append(result)

        elif tool == "list_repository_files":
            successful_lists.append(result)

    lines = [
        "## Investigation status",
        "",
        "The model did not produce a usable final report. TRACE-LAB generated this execution summary from the recorded tool evidence.",
        "",
        f"**Stopping reason:** `{stop_reason}`",
        "",
        "This is an evidence inventory, not a model-authored root-cause analysis.",
        "",
        "## Repository structure"
    ]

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
            lines.append(f"- `{path}`: successfully read {line_count} lines{suffix}.")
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
    def __init__(self, provider: OpenAICompatibleProvider, max_tool_rounds: int = 6):
        self.provider = provider
        self.max_tool_rounds = max_tool_rounds

    async def investigate(self, repository: str, issue: str) -> dict:
        investigation_id = str(uuid.uuid4())
        started = time.perf_counter()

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
        report = ""
        stop_reason = "unknown"
        report_source = "fallback"

        for round_number in range(self.max_tool_rounds + 1):
            response = await self.provider.chat(messages, TOOL_DEFINITIONS)
            model_calls += 1

            usage = response.get("usage") or {}
            input_tokens += usage.get("prompt_tokens", 0) or 0
            output_tokens += usage.get("completion_tokens", 0) or 0

            choices = response.get("choices") or []

            if not choices:
                stop_reason = "model_returned_no_choices"
                break

            message = choices[0].get("message") or {}
            calls = message.get("tool_calls") or []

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

                try:
                    arguments = json.loads(function.get("arguments") or "{}")

                    if not isinstance(arguments, dict):
                        raise ValueError("Tool arguments must be an object")

                    cache_key = json.dumps([name, arguments], sort_keys=True)

                    if cache_key in batch_results:
                        result = batch_results[cache_key]
                    else:
                        result = execute_tool(name, arguments, repository)
                        batch_results[cache_key] = result
                except Exception as error:
                    result = {"error": str(error)}

                evidence.append({
                    "tool": name,
                    "arguments": arguments,
                    "result": result
                })

                messages.append({
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "content": json.dumps(result, ensure_ascii=False)
                })

        if not report:
            report = build_fallback_report(evidence, stop_reason)

        elapsed = time.perf_counter() - started

        return {
            "investigation_id": investigation_id,
            "report": report,
            "report_source": report_source,
            "stop_reason": stop_reason,
            "evidence": evidence,
            "metrics": {
                "duration_seconds": round(elapsed, 4),
                "model_calls": model_calls,
                "tool_calls": tool_calls,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens
            }
        }

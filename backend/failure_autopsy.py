def build_failure_autopsy(result: dict, trace: dict | None = None) -> dict:
    events = (
        (trace or {}).get("events")
        or result.get("trace_events")
        or []
    )

    root = next(
        (event for event in events if event.get("event_type") == "trace"),
        {}
    )

    root_status = (trace or {}).get("status") or root.get("status", "unknown")
    failure = result.get("failure") or {}
    failed_events = [
        event for event in events
        if event.get("status") == "error"
    ]

    model_failures = [
        event for event in failed_events
        if event.get("event_type") == "model_call"
    ]

    tool_failures = [
        event for event in failed_events
        if event.get("event_type") == "tool_call"
    ]

    stop_reason = result.get("stop_reason", "unknown")
    report_source = result.get("report_source", "unknown")

    if failure.get("category") == "model_provider" or model_failures:
        classification = "model_provider_failure"
        severity = "critical"
        title = "Model provider request failed"
        summary = failure.get(
            "summary",
            "A model call failed before the investigation could complete."
        )
        recovered = False
        primary_failure = {
            "stage": "model_call",
            "category": "model_provider",
            "error_type": failure.get("error_type", "UnknownError")
        }
        actions = [
            "Check whether the configured model provider is reachable.",
            "Verify the provider endpoint, model availability, and authentication configuration.",
            "Retry the investigation after the provider is available."
        ]

    elif tool_failures:
        recovered = root_status in {"completed", "completed_with_fallback"}
        classification = (
            "tool_failure_recovered" if recovered else "tool_execution_failure"
        )
        severity = "medium" if recovered else "critical"
        title = (
            "Tool failure observed; investigation continued"
            if recovered else "Tool execution failed"
        )
        summary = (
            "At least one repository tool call failed. The investigation "
            "continued, so this failure did not prevent the overall execution "
            "from producing its recorded outcome."
            if recovered else
            "A repository tool call failed and the investigation did not "
            "complete successfully."
        )
        first = tool_failures[0]
        primary_failure = {
            "stage": "tool_call",
            "category": "tool_execution",
            "tool": first.get("name", "unknown_tool")
        }
        actions = [
            "Inspect the failed tool event and its recorded result.",
            "Check the requested repository path or search arguments.",
            "Retry the affected operation after correcting the input or repository state."
        ]

    elif root_status == "completed_with_fallback" or report_source == "fallback":
        classification = "incomplete_analysis"
        severity = "medium"
        title = "Investigation completed with fallback"
        summary = (
            "The model did not produce a usable final analysis. "
            "TRACE-LAB recorded an evidence-based execution summary instead."
        )
        recovered = False
        primary_failure = {
            "stage": "analysis",
            "category": "incomplete_model_analysis",
            "stop_reason": stop_reason
        }
        actions = [
            "Inspect the model-call events for incomplete or empty responses.",
            "Check model compatibility with the configured tool-calling interface.",
            "Retry the investigation and verify that the model returns a usable final response."
        ]

    elif root_status == "failed":
        classification = "execution_failure"
        severity = "critical"
        title = "Investigation execution failed"
        summary = "The investigation ended with a failed trace."
        recovered = False
        primary_failure = {
            "stage": "execution",
            "category": "unknown_execution_failure"
        }
        actions = [
            "Inspect the trace events to identify the last successful operation.",
            "Review the backend logs for the underlying exception.",
            "Retry after addressing the execution failure."
        ]

    else:
        classification = "no_failure_detected"
        severity = "low"
        title = "No execution failure detected"
        summary = "The recorded investigation completed without a failed execution event."
        recovered = True
        primary_failure = None
        actions = []

    event_summaries = []

    for event in events:
        if event.get("status") != "error":
            continue

        attributes = event.get("attributes") or {}

        event_summaries.append({
            "event_id": event.get("event_id"),
            "event_type": event.get("event_type"),
            "name": event.get("name"),
            "status": event.get("status"),
            "started_at": event.get("started_at"),
            "duration_ms": event.get("duration_ms"),
            "error_type": attributes.get("error_type"),
            "failure_category": attributes.get("failure_category")
        })

    return {
        "classification": classification,
        "severity": severity,
        "title": title,
        "summary": summary,
        "recovered": recovered,
        "root_status": root_status,
        "stop_reason": stop_reason,
        "report_source": report_source,
        "primary_failure": primary_failure,
        "failed_events": event_summaries,
        "recommended_actions": actions
    }

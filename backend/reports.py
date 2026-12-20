import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from backend.reliability_fingerprint import build_fingerprint

router = APIRouter()
DB_PATH = Path(os.getenv("TRACE_LAB_DB_PATH", "trace_lab.db"))


def get_experiments(investigation_id=None):
    if not DB_PATH.exists():
        return []

    with sqlite3.connect(DB_PATH, timeout=10) as db:
        db.row_factory = sqlite3.Row
        if investigation_id:
            rows = db.execute(
                """
                SELECT id, investigation_id, baseline_model, intervention_model,
                       baseline_status, intervention_status,
                       baseline_latency_ms, intervention_latency_ms,
                       baseline_prompt_tokens, baseline_completion_tokens,
                       intervention_prompt_tokens, intervention_completion_tokens,
                       baseline_error, intervention_error, created_at
                FROM counterfactual_experiments
                WHERE investigation_id = ?
                ORDER BY created_at
                """,
                (investigation_id,),
            ).fetchall()
        else:
            rows = db.execute(
                """
                SELECT id, investigation_id, baseline_model, intervention_model,
                       baseline_status, intervention_status,
                       baseline_latency_ms, intervention_latency_ms,
                       baseline_prompt_tokens, baseline_completion_tokens,
                       intervention_prompt_tokens, intervention_completion_tokens,
                       baseline_error, intervention_error, created_at
                FROM counterfactual_experiments
                ORDER BY created_at
                """
            ).fetchall()

    return [dict(row) for row in rows]


def build_report(investigation_id=None):
    fingerprint = build_fingerprint(investigation_id)
    experiments = get_experiments(investigation_id)

    return {
        "report_type": "TRACE-LAB Reliability and Experiment Report",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "investigation_id": investigation_id,
        "experiment_count": len(experiments),
        "fingerprint": fingerprint,
        "experiments": experiments,
        "privacy": {
            "prompts_included": False,
            "model_outputs_included": False,
            "included_data": "Experiment configuration, execution status, measured latency, provider-reported token usage, and error types.",
        },
    }


def render_markdown(report):
    fingerprint = report["fingerprint"]
    overall = fingerprint["overall"]

    def value(item, suffix=""):
        return "Unavailable" if item is None else f"{item}{suffix}"

    lines = [
        "# TRACE-LAB Reliability and Experiment Report",
        "",
        f"- Generated: {report['generated_at']}",
        f"- Investigation: {report['investigation_id'] or 'All investigations'}",
        f"- Experiments: {report['experiment_count']}",
        f"- Model runs: {fingerprint['run_count']}",
        "",
        "## Overall reliability",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Success rate | {value(overall['success_rate'], '%')} |",
        f"| Failure rate | {value(overall['failure_rate'], '%')} |",
        f"| Successful runs | {overall['successes']} |",
        f"| Failed runs | {overall['failures']} |",
        f"| p50 latency | {value(overall['latency_p50_ms'], ' ms')} |",
        f"| p95 latency | {value(overall['latency_p95_ms'], ' ms')} |",
        f"| Prompt tokens | {value(overall['prompt_tokens'])} |",
        f"| Completion tokens | {value(overall['completion_tokens'])} |",
        f"| Total tokens | {value(overall['total_tokens'])} |",
        f"| Estimated cost (USD) | {value(overall['estimated_cost_usd'])} |",
        "",
        "## Model profiles",
        "",
        "| Model | Runs | Success rate | p50 latency | p95 latency | Total tokens |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    for model in fingerprint["models"]:
        lines.append(
            f"| {model['model']} | {model['runs']} | "
            f"{value(model['success_rate'], '%')} | "
            f"{value(model['latency_p50_ms'], ' ms')} | "
            f"{value(model['latency_p95_ms'], ' ms')} | "
            f"{value(model['total_tokens'])} |"
        )

    lines.extend(["", "## Failure distribution", ""])
    if fingerprint["failure_distribution"]:
        for error, count in fingerprint["failure_distribution"].items():
            lines.append(f"- `{error}`: {count}")
    else:
        lines.append("No recorded failures.")

    lines.extend([
        "",
        "## Experiment records",
        "",
        "| Experiment | Baseline | Intervention | Baseline status | Intervention status |",
        "|---|---|---|---|---|",
    ])

    for experiment in report["experiments"]:
        lines.append(
            f"| `{experiment['id']}` | {experiment['baseline_model']} | "
            f"{experiment['intervention_model']} | "
            f"{experiment['baseline_status']} | "
            f"{experiment['intervention_status']} |"
        )

    lines.extend(["", "## Measurement coverage", ""])
    for name, description in fingerprint["coverage"].items():
        lines.append(f"- **{name.replace('_', ' ').title()}:** {description}")

    lines.extend([
        "",
        "## Privacy and interpretation",
        "",
        "This report excludes prompts and model outputs. Token counts are included only "
        "when reported by the provider. Cost is calculated only when explicit pricing "
        "configuration is available. Missing measurements are not treated as zero. "
        "Retry and recovery metrics are unavailable unless the underlying system records them.",
        "",
        "---",
        "Generated by TRACE-LAB.",
    ])

    return "\n".join(lines) + "\n"


@router.get("/reports/reliability")
def export_reliability_report(
    investigation_id: str | None = None,
    format: str = Query(default="markdown", pattern="^(markdown|json)$"),
):
    report = build_report(investigation_id)

    if investigation_id and not report["experiments"]:
        raise HTTPException(status_code=404, detail="No experiments found for this investigation")

    if format == "json":
        content = json.dumps(report, indent=2)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="trace-lab-report.json"'},
        )

    return Response(
        content=render_markdown(report),
        media_type="text/markdown",
        headers={"Content-Disposition": 'attachment; filename="trace-lab-report.md"'},
    )

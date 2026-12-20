import os
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()
DB_PATH = Path(os.getenv("TRACE_LAB_DB_PATH", "trace_lab.db"))


def percentile(values, percentile_value):
    if not values:
        return None
    values = sorted(values)
    position = (len(values) - 1) * percentile_value
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    fraction = position - lower
    return round(values[lower] + (values[upper] - values[lower]) * fraction, 2)


def connect():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def build_fingerprint(investigation_id=None):
    if not DB_PATH.exists():
        return {
            "experiment_count": 0,
            "run_count": 0,
            "overall": empty_profile(),
            "models": [],
            "failure_distribution": {},
            "coverage": coverage(),
        }

    with connect() as db:
        if investigation_id:
            rows = db.execute(
                "SELECT * FROM counterfactual_experiments WHERE investigation_id = ? ORDER BY created_at",
                (investigation_id,),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM counterfactual_experiments ORDER BY created_at"
            ).fetchall()

    runs = []
    model_runs = defaultdict(list)
    failures = Counter()

    for row in rows:
        record = dict(row)
        for side in ("baseline", "intervention"):
            model = record[f"{side}_model"]
            run = {
                "model": model,
                "status": record[f"{side}_status"],
                "latency_ms": record[f"{side}_latency_ms"],
                "prompt_tokens": record[f"{side}_prompt_tokens"],
                "completion_tokens": record[f"{side}_completion_tokens"],
                "error": record[f"{side}_error"],
            }
            runs.append(run)
            model_runs[model].append(run)
            if run["status"] != "success":
                failures[run["error"] or "Unknown"] += 1

    input_rate = configured_rate("TRACE_LAB_INPUT_COST_PER_1M_USD")
    output_rate = configured_rate("TRACE_LAB_OUTPUT_COST_PER_1M_USD")

    return {
        "experiment_count": len(rows),
        "run_count": len(runs),
        "overall": profile(runs, input_rate, output_rate),
        "models": [
            {
                "model": model,
                **profile(model_runs[model], input_rate, output_rate),
            }
            for model in sorted(model_runs)
        ],
        "failure_distribution": dict(failures),
        "coverage": coverage(),
    }


def configured_rate(name):
    raw = os.getenv(name)
    if raw is None:
        return None
    try:
        value = float(raw)
        return value if value >= 0 else None
    except ValueError:
        return None


def empty_profile():
    return {
        "runs": 0,
        "successes": 0,
        "failures": 0,
        "success_rate": None,
        "failure_rate": None,
        "latency_p50_ms": None,
        "latency_p95_ms": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "estimated_cost_usd": None,
    }


def profile(runs, input_rate, output_rate):
    if not runs:
        return empty_profile()

    successes = sum(run["status"] == "success" for run in runs)
    failures = len(runs) - successes
    latencies = [
        run["latency_ms"] for run in runs
        if run["latency_ms"] is not None
    ]
    prompt_values = [run["prompt_tokens"] for run in runs]
    completion_values = [run["completion_tokens"] for run in runs]

    prompt_tokens = (
        sum(prompt_values)
        if all(value is not None for value in prompt_values)
        else None
    )
    completion_tokens = (
        sum(completion_values)
        if all(value is not None for value in completion_values)
        else None
    )
    total_tokens = (
        prompt_tokens + completion_tokens
        if prompt_tokens is not None and completion_tokens is not None
        else None
    )

    estimated_cost = None
    if (
        input_rate is not None
        and output_rate is not None
        and prompt_tokens is not None
        and completion_tokens is not None
    ):
        estimated_cost = round(
            prompt_tokens * input_rate / 1_000_000
            + completion_tokens * output_rate / 1_000_000,
            8,
        )

    return {
        "runs": len(runs),
        "successes": successes,
        "failures": failures,
        "success_rate": round(successes / len(runs) * 100, 2),
        "failure_rate": round(failures / len(runs) * 100, 2),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "estimated_cost_usd": estimated_cost,
    }


def coverage():
    return {
        "latency": "Measured from experiment execution.",
        "tokens": "Provider-reported usage only; null when unavailable.",
        "cost": "Calculated only when both per-million-token rates are configured.",
        "retries": "Unavailable: retry events are not recorded by the current experiment schema.",
        "recovery": "Unavailable: recovery events are not recorded by the current experiment schema.",
        "tool_success": "Unavailable: Day 11 records model runs, not tool execution events.",
    }


@router.get("/reliability/fingerprint")
def reliability_fingerprint(investigation_id: str | None = None):
    return build_fingerprint(investigation_id)

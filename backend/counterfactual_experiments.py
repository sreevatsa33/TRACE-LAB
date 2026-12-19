import json
import os
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()
DB_PATH = Path(os.getenv("TRACE_LAB_DB_PATH", "trace_lab.db"))
BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").rstrip("/")
API_KEY = os.getenv("OPENAI_API_KEY", "ollama")


class ExperimentRequest(BaseModel):
    investigation_id: str = Field(min_length=1, max_length=128)
    prompt: str = Field(min_length=1, max_length=12000)
    baseline_model: str = Field(default="qwen2.5:3b", min_length=1, max_length=128)
    intervention_model: str = Field(min_length=1, max_length=128)
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=512, ge=1, le=4096)


def connect():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS counterfactual_experiments (
                id TEXT PRIMARY KEY,
                investigation_id TEXT NOT NULL,
                baseline_model TEXT NOT NULL,
                intervention_model TEXT NOT NULL,
                temperature REAL NOT NULL,
                max_tokens INTEGER NOT NULL,
                baseline_status TEXT NOT NULL,
                intervention_status TEXT NOT NULL,
                baseline_latency_ms REAL,
                intervention_latency_ms REAL,
                baseline_prompt_tokens INTEGER,
                baseline_completion_tokens INTEGER,
                intervention_prompt_tokens INTEGER,
                intervention_completion_tokens INTEGER,
                baseline_error TEXT,
                intervention_error TEXT,
                created_at TEXT NOT NULL
            )
        """)
        db.commit()


def execute_model(model, prompt, temperature, max_tokens):
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode()
    request = Request(
        f"{BASE_URL}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urlopen(request, timeout=120) as response:
            result = json.loads(response.read())
        latency = round((time.perf_counter() - started) * 1000, 2)
        content = result["choices"][0]["message"].get("content")
        usage = result.get("usage") or {}
        if not content:
            raise ValueError("Provider returned an empty response")
        return {
            "status": "success",
            "latency_ms": latency,
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "error": None,
        }
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, IndexError) as exc:
        return {
            "status": "failed",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "prompt_tokens": None,
            "completion_tokens": None,
            "error": type(exc).__name__,
        }


@router.post("/experiments")
def create_experiment(payload: ExperimentRequest):
    initialize()
    baseline = execute_model(
        payload.baseline_model, payload.prompt,
        payload.temperature, payload.max_tokens,
    )
    intervention = execute_model(
        payload.intervention_model, payload.prompt,
        payload.temperature, payload.max_tokens,
    )
    experiment_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    with connect() as db:
        db.execute("""
            INSERT INTO counterfactual_experiments (
                id, investigation_id, baseline_model, intervention_model,
                temperature, max_tokens, baseline_status, intervention_status,
                baseline_latency_ms, intervention_latency_ms,
                baseline_prompt_tokens, baseline_completion_tokens,
                intervention_prompt_tokens, intervention_completion_tokens,
                baseline_error, intervention_error, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            experiment_id, payload.investigation_id,
            payload.baseline_model, payload.intervention_model,
            payload.temperature, payload.max_tokens,
            baseline["status"], intervention["status"],
            baseline["latency_ms"], intervention["latency_ms"],
            baseline["prompt_tokens"], baseline["completion_tokens"],
            intervention["prompt_tokens"], intervention["completion_tokens"],
            baseline["error"], intervention["error"], created_at,
        ))
        db.commit()

    return {
        "id": experiment_id,
        "investigation_id": payload.investigation_id,
        "created_at": created_at,
        "baseline": {"model": payload.baseline_model, **baseline},
        "intervention": {"model": payload.intervention_model, **intervention},
        "comparison": {
            "latency_delta_ms": (
                round(intervention["latency_ms"] - baseline["latency_ms"], 2)
                if baseline["latency_ms"] is not None and intervention["latency_ms"] is not None
                else None
            ),
            "prompt_token_delta": (
                intervention["prompt_tokens"] - baseline["prompt_tokens"]
                if intervention["prompt_tokens"] is not None and baseline["prompt_tokens"] is not None
                else None
            ),
            "completion_token_delta": (
                intervention["completion_tokens"] - baseline["completion_tokens"]
                if intervention["completion_tokens"] is not None and baseline["completion_tokens"] is not None
                else None
            ),
            "both_succeeded": baseline["status"] == intervention["status"] == "success",
        },
        "privacy": "Prompts and model outputs are not stored.",
    }


@router.get("/experiments")
def list_experiments(investigation_id: str | None = None):
    initialize()
    with connect() as db:
        if investigation_id:
            rows = db.execute(
                "SELECT * FROM counterfactual_experiments WHERE investigation_id = ? ORDER BY created_at DESC",
                (investigation_id,),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM counterfactual_experiments ORDER BY created_at DESC"
            ).fetchall()
    return {"experiments": [dict(row) for row in rows]}


@router.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: str):
    initialize()
    with connect() as db:
        row = db.execute(
            "SELECT * FROM counterfactual_experiments WHERE id = ?",
            (experiment_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return dict(row)


initialize()

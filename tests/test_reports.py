import sqlite3

import pytest
from fastapi import HTTPException

import backend.reports as reports
import backend.reliability_fingerprint as fingerprint


def seed_database(path):
    db = sqlite3.connect(path)
    db.execute("""
        CREATE TABLE counterfactual_experiments (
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
    db.execute("""
        INSERT INTO counterfactual_experiments VALUES (
            'exp-1', 'inv-1', 'model-a', 'model-b', 0.2, 512,
            'success', 'failed', 120, 240, 20, 10, NULL, NULL,
            NULL, 'HTTPError', '2026-12-20'
        )
    """)
    db.commit()
    db.close()


@pytest.fixture
def report_db(tmp_path, monkeypatch):
    path = tmp_path / "reports.db"
    seed_database(path)
    monkeypatch.setattr(reports, "DB_PATH", path)
    monkeypatch.setattr(fingerprint, "DB_PATH", path)
    return path


def test_build_report_contains_experiment_and_fingerprint(report_db):
    report = reports.build_report("inv-1")

    assert report["experiment_count"] == 1
    assert report["fingerprint"]["run_count"] == 2
    assert report["experiments"][0]["id"] == "exp-1"
    assert report["privacy"]["prompts_included"] is False
    assert report["privacy"]["model_outputs_included"] is False


def test_markdown_report_contains_metrics_and_coverage(report_db):
    report = reports.build_report("inv-1")
    markdown = reports.render_markdown(report)

    assert "# TRACE-LAB Reliability and Experiment Report" in markdown
    assert "model-a" in markdown
    assert "model-b" in markdown
    assert "HTTPError" in markdown
    assert "Retry" in markdown
    assert "p95 latency" in markdown
    assert "prompts and model outputs" in markdown


def test_json_export_returns_download(report_db):
    response = reports.export_reliability_report("inv-1", "json")

    assert response.media_type == "application/json"
    assert "attachment" in response.headers["content-disposition"]
    assert '"experiment_count": 1' in response.body.decode()


def test_markdown_export_returns_download(report_db):
    response = reports.export_reliability_report("inv-1", "markdown")

    assert response.media_type == "text/markdown"
    assert "trace-lab-report.md" in response.headers["content-disposition"]
    assert "Overall reliability" in response.body.decode()


def test_missing_investigation_returns_404(report_db):
    with pytest.raises(HTTPException) as error:
        reports.export_reliability_report("missing", "markdown")

    assert error.value.status_code == 404


def test_unfiltered_report_can_be_generated(report_db):
    report = reports.build_report()

    assert report["experiment_count"] == 1
    assert report["investigation_id"] is None

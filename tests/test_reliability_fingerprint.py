import sqlite3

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
            'one', 'inv-1', 'model-a', 'model-b', 0.2, 512,
            'success', 'failed', 100, 300, 20, 10, NULL, NULL,
            NULL, 'HTTPError', '2026-12-20'
        )
    """)
    db.execute("""
        INSERT INTO counterfactual_experiments VALUES (
            'two', 'inv-1', 'model-a', 'model-b', 0.2, 512,
            'success', 'success', 200, 400, 25, 15, 30, 20,
            NULL, NULL, '2026-12-20'
        )
    """)
    db.commit()
    db.close()


def test_fingerprint_calculates_real_run_metrics(tmp_path, monkeypatch):
    path = tmp_path / "experiments.db"
    seed_database(path)
    monkeypatch.setattr(fingerprint, "DB_PATH", path)

    result = fingerprint.build_fingerprint("inv-1")

    assert result["experiment_count"] == 2
    assert result["run_count"] == 4
    assert result["overall"]["successes"] == 3
    assert result["overall"]["failures"] == 1
    assert result["overall"]["success_rate"] == 75
    assert result["overall"]["failure_rate"] == 25
    assert result["overall"]["latency_p50_ms"] == 250
    assert result["overall"]["prompt_tokens"] is None
    assert result["overall"]["total_tokens"] is None
    assert result["failure_distribution"] == {"HTTPError": 1}


def test_model_profiles_are_separated(tmp_path, monkeypatch):
    path = tmp_path / "experiments.db"
    seed_database(path)
    monkeypatch.setattr(fingerprint, "DB_PATH", path)

    result = fingerprint.build_fingerprint("inv-1")
    models = {item["model"]: item for item in result["models"]}

    assert models["model-a"]["runs"] == 2
    assert models["model-a"]["success_rate"] == 100
    assert models["model-b"]["runs"] == 2
    assert models["model-b"]["success_rate"] == 50


def test_cost_requires_explicit_pricing_and_complete_usage(tmp_path, monkeypatch):
    path = tmp_path / "experiments.db"
    seed_database(path)
    monkeypatch.setattr(fingerprint, "DB_PATH", path)
    monkeypatch.setenv("TRACE_LAB_INPUT_COST_PER_1M_USD", "1")
    monkeypatch.setenv("TRACE_LAB_OUTPUT_COST_PER_1M_USD", "2")

    result = fingerprint.build_fingerprint("inv-1")

    assert result["overall"]["estimated_cost_usd"] is None
    assert result["coverage"]["cost"].startswith("Calculated only")


def test_retry_and_recovery_are_not_fabricated(tmp_path, monkeypatch):
    path = tmp_path / "experiments.db"
    seed_database(path)
    monkeypatch.setattr(fingerprint, "DB_PATH", path)

    result = fingerprint.build_fingerprint("inv-1")

    assert "Unavailable" in result["coverage"]["retries"]
    assert "Unavailable" in result["coverage"]["recovery"]


def test_empty_fingerprint(tmp_path, monkeypatch):
    path = tmp_path / "experiments.db"
    seed_database(path)
    monkeypatch.setattr(fingerprint, "DB_PATH", path)

    result = fingerprint.build_fingerprint("missing")

    assert result["experiment_count"] == 0
    assert result["run_count"] == 0
    assert result["overall"]["success_rate"] is None

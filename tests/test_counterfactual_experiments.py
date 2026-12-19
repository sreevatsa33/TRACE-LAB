import backend.counterfactual_experiments as experiments


def test_experiment_executes_both_models_and_persists(monkeypatch, tmp_path):
    monkeypatch.setattr(experiments, "DB_PATH", tmp_path / "experiments.db")
    calls = []

    def fake_execute(model, prompt, temperature, max_tokens):
        calls.append(model)
        return {
            "status": "success",
            "latency_ms": 100 if model == "baseline" else 75,
            "prompt_tokens": 20,
            "completion_tokens": 10 if model == "baseline" else 8,
            "error": None,
        }

    monkeypatch.setattr(experiments, "execute_model", fake_execute)
    payload = experiments.ExperimentRequest(
        investigation_id="investigation-test",
        prompt="Synthetic test task",
        baseline_model="baseline",
        intervention_model="intervention",
    )
    result = experiments.create_experiment(payload)

    assert calls == ["baseline", "intervention"]
    assert result["comparison"]["latency_delta_ms"] == -25
    assert result["comparison"]["completion_token_delta"] == -2
    assert result["comparison"]["both_succeeded"] is True

    stored = experiments.get_experiment(result["id"])
    assert stored["investigation_id"] == "investigation-test"
    assert stored["baseline_model"] == "baseline"
    assert stored["intervention_model"] == "intervention"


def test_failed_run_is_recorded_without_fabricated_usage(monkeypatch, tmp_path):
    monkeypatch.setattr(experiments, "DB_PATH", tmp_path / "failed.db")
    results = iter([
        {
            "status": "success", "latency_ms": 100,
            "prompt_tokens": 10, "completion_tokens": 5, "error": None,
        },
        {
            "status": "failed", "latency_ms": 50,
            "prompt_tokens": None, "completion_tokens": None,
            "error": "HTTPError",
        },
    ])
    monkeypatch.setattr(
        experiments, "execute_model",
        lambda *args: next(results),
    )
    payload = experiments.ExperimentRequest(
        investigation_id="failure-test",
        prompt="Synthetic failure test",
        baseline_model="baseline",
        intervention_model="intervention",
    )
    result = experiments.create_experiment(payload)

    assert result["intervention"]["status"] == "failed"
    assert result["intervention"]["completion_tokens"] is None
    assert result["comparison"]["completion_token_delta"] is None
    assert result["comparison"]["both_succeeded"] is False


def test_unknown_experiment_returns_404(monkeypatch, tmp_path):
    from fastapi import HTTPException

    monkeypatch.setattr(experiments, "DB_PATH", tmp_path / "empty.db")
    try:
        experiments.get_experiment("missing")
    except HTTPException as exc:
        assert exc.status_code == 404
    else:
        raise AssertionError("Expected 404 for unknown experiment")

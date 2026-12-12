import sys
from contextlib import contextmanager
from types import SimpleNamespace

from backend import observability


def test_sentry_disabled_without_dsn(monkeypatch):
    monkeypatch.setattr(observability, "_sentry_sdk", None)

    assert observability.initialize_sentry("") is False
    assert observability.sentry_enabled() is False

    with observability.sentry_span("test.span") as span:
        assert span is None


def test_sentry_initialization_and_span(monkeypatch):
    calls = {}

    @contextmanager
    def fake_start_span(name, attributes):
        calls["span_name"] = name
        calls["span_attributes"] = attributes
        yield SimpleNamespace()

    fake_sdk = SimpleNamespace(
        init=lambda **kwargs: calls.update({"init": kwargs}),
        start_span=fake_start_span
    )

    monkeypatch.setattr(observability, "_sentry_sdk", None)
    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sdk)

    assert observability.initialize_sentry(
        "https://example@sentry.invalid/1",
        "test"
    ) is True

    assert observability.sentry_enabled()
    assert calls["init"]["traces_sample_rate"] == 1.0
    assert calls["init"]["default_integrations"] is False
    assert calls["init"]["auto_enabling_integrations"] is False

    with observability.sentry_span(
        "trace-lab.model_call",
        {"trace_lab.round": 1}
    ):
        pass

    assert calls["span_name"] == "trace-lab.model_call"
    assert calls["span_attributes"]["trace_lab.round"] == 1

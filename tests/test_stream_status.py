import importlib
from contextlib import nullcontext
from types import SimpleNamespace
from typing import Any

import pytest

stream_module = importlib.import_module("examples.openai.02_ask_ai_stream")


def run_stream(monkeypatch: pytest.MonkeyPatch, events: list[Any]) -> tuple[int, list[tuple[str, dict[str, Any]]]]:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    monkeypatch.setattr(stream_module, "get_required_env", lambda name: "test-model")
    monkeypatch.setattr(stream_module, "log_event", record_event)
    monkeypatch.setattr(
        stream_module,
        "build_client",
        lambda: SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: nullcontext(iter(events)))),
    )

    return stream_module.main(), logged


def test_completed_stream_returns_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [
        SimpleNamespace(type="response.output_text.delta", delta="ok"),
        SimpleNamespace(
            type="response.completed",
            response=SimpleNamespace(
                id="resp_ok",
                usage=SimpleNamespace(input_tokens=1, output_tokens=2),
            ),
        ),
    ]

    exit_code, logged = run_stream(monkeypatch, events)

    assert exit_code == 0
    assert [event for event, _ in logged] == ["response_ok"]


def test_refused_stream_returns_one(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [
        SimpleNamespace(type="response.refusal.delta", delta="no"),
        SimpleNamespace(
            type="response.completed",
            response=SimpleNamespace(
                id="resp_refused",
                usage=SimpleNamespace(input_tokens=1, output_tokens=2),
            ),
        ),
    ]

    exit_code, logged = run_stream(monkeypatch, events)

    assert exit_code == 1
    assert [event for event, _ in logged] == ["response_refused"]
    assert logged[0][1]["refusal_len"] == 2


def test_failed_stream_returns_one(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [
        SimpleNamespace(
            type="response.failed",
            response=SimpleNamespace(
                id="resp_failed",
                usage=None,
                error=SimpleNamespace(message="failed", code="server_error"),
            ),
        ),
    ]

    exit_code, logged = run_stream(monkeypatch, events)

    assert exit_code == 1
    assert logged[0][0] == "stream_response_failed"
    assert logged[0][1]["error_code"] == "server_error"


def test_incomplete_stream_returns_one(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [
        SimpleNamespace(
            type="response.incomplete",
            response=SimpleNamespace(
                id="resp_incomplete",
                usage=None,
                incomplete_details=SimpleNamespace(reason="max_output_tokens"),
            ),
        ),
    ]

    exit_code, logged = run_stream(monkeypatch, events)

    assert exit_code == 1
    assert logged[0][0] == "stream_response_incomplete"
    assert logged[0][1]["error"] == "max_output_tokens"


def test_error_event_returns_one(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [
        SimpleNamespace(
            type="error",
            error=SimpleNamespace(message="stream error", code="bad_stream"),
        ),
    ]

    exit_code, logged = run_stream(monkeypatch, events)

    assert exit_code == 1
    assert logged[0][0] == "stream_error"
    assert logged[0][1]["error_code"] == "bad_stream"


def test_stream_without_completion_returns_one(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [SimpleNamespace(type="response.output_text.delta", delta="partial")]

    exit_code, logged = run_stream(monkeypatch, events)

    assert exit_code == 1
    assert logged[0][0] == "response_error"
    assert logged[0][1]["error_type"] == "stream_ended_without_completion"


def test_missing_model_returns_one(monkeypatch: pytest.MonkeyPatch) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    def missing_model(name: str) -> str:
        raise RuntimeError(f"{name} не задан в окружении")

    monkeypatch.setattr(stream_module, "get_required_env", missing_model)
    monkeypatch.setattr(stream_module, "log_event", record_event)

    assert stream_module.main() == 1
    assert logged[0][0] == "env_error"

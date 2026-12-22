import logging
from types import SimpleNamespace
from typing import Any

import pytest
from openai import (
    APIConnectionError,
    APIError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)

from examples.openai import api_errors


def make_request() -> Any:
    return SimpleNamespace(headers={}, method="POST", url="https://example.test/v1/responses")


def make_response(status_code: int = 400) -> Any:
    return SimpleNamespace(
        request=make_request(),
        status_code=status_code,
        headers={"x-request-id": "req_test"},
        history=[],
        next_request=None,
    )


@pytest.mark.parametrize(
    ("error_class", "expected_event"),
    [
        (BadRequestError, "bad_request"),
        (AuthenticationError, "auth_error"),
        (RateLimitError, "rate_limit"),
        (APIStatusError, "api_status_error"),
    ],
)
def test_log_status_error_maps_event_and_fields(
    monkeypatch: pytest.MonkeyPatch,
    error_class: type[APIStatusError],
    expected_event: str,
) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    monkeypatch.setattr(api_errors, "log_event", record_event)
    error = error_class(
        "test error",
        response=make_response(status_code=429),
        body={"code": "test_code"},
    )

    event = api_errors.log_api_error(error, model="test-model", file_name="test.py")

    assert event == expected_event
    assert logged[0][0] == expected_event
    assert logged[0][1]["level"] == logging.ERROR
    assert logged[0][1]["status_code"] == 429
    assert logged[0][1]["request_id"] == "req_test"
    assert logged[0][1]["body"] == {"code": "test_code"}


def test_log_connection_error_includes_cause(monkeypatch: pytest.MonkeyPatch) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    monkeypatch.setattr(api_errors, "log_event", record_event)
    error = APIConnectionError(message="connection error", request=make_request())
    error.__cause__ = RuntimeError("dns failure")

    event = api_errors.log_api_error(error, model="test-model", file_name="test.py")

    assert event == "connection_error"
    assert logged[0][1]["cause"] == "dns failure"


def test_log_generic_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    logged: list[tuple[str, dict[str, Any]]] = []

    def record_event(event: str, **fields: Any) -> None:
        logged.append((event, fields))

    monkeypatch.setattr(api_errors, "log_event", record_event)
    error = APIError("generic error", make_request(), body={"code": "test_code"})

    event = api_errors.log_api_error(error, model="test-model", file_name="test.py")

    assert event == "api_error"
    assert logged[0][0] == "api_error"

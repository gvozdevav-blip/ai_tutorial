import logging

from openai import (
    APIConnectionError,
    APIError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)

from examples.common.logging_config import log_event


def log_api_error(error: APIError, *, model: str, file_name: str) -> str:
    """Записать ошибку OpenAI и вернуть имя события."""
    if isinstance(error, BadRequestError):
        event = "bad_request"
    elif isinstance(error, AuthenticationError):
        event = "auth_error"
    elif isinstance(error, RateLimitError):
        event = "rate_limit"
    elif isinstance(error, APIConnectionError):
        event = "connection_error"
    elif isinstance(error, APIStatusError):
        event = "api_status_error"
    else:
        event = "api_error"

    fields: dict[str, object] = {}

    body = getattr(error, "body", None)
    if body is not None:
        fields["body"] = body

    request_id = getattr(error, "request_id", None)
    if request_id is not None:
        fields["request_id"] = request_id

    if isinstance(error, APIStatusError):
        fields["status_code"] = error.status_code

    if isinstance(error, APIConnectionError):
        fields["cause"] = str(error.__cause__) if error.__cause__ else None

    log_event(
        event,
        level=logging.ERROR,
        file_name=file_name,
        model=model,
        error=str(error),
        **fields,
    )
    return event

import logging
import time
from pathlib import Path
from textwrap import dedent

from openai import APIError

from examples.common.env import get_required_env
from examples.common.logging_config import log_event
from examples.openai.api_errors import log_api_error
from examples.openai.config import build_client

file_name = Path(__file__).name

SYSTEM = dedent("""
    - Отвечай кратко
    - Отвечай по-русски
    - Если не знаешь, что ответить, то не выдумывай
""").strip()


def main() -> int:
    try:
        model = get_required_env("MODEL")
        client = build_client()
    except RuntimeError as e:
        log_event("env_error", level=logging.ERROR, file_name=file_name, error=str(e))
        return 1

    started = time.perf_counter()
    try:
        resp = client.responses.create(
            model=model,
            instructions=SYSTEM,
            input="Какая погода в России, Коломенский район, деревня Колодкино",
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        log_event(
            "response_ok",
            level=logging.INFO,
            file_name=file_name,
            model=resp.model,
            latency_ms=latency_ms,
            input_token=getattr(resp.usage, "input_tokens", None),
            output_token=getattr(resp.usage, "output_tokens", None),
        )

        print(resp.output_text)
        return 0
    except APIError as e:
        log_api_error(e, model=model, file_name=file_name)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

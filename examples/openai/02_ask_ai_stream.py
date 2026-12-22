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

DEFAULT_PROMPT = "Какой компьютер потянет GTA 6?"



def main() -> int:
    try:
        model = get_required_env("MODEL")
        client = build_client()
    except RuntimeError as e:
        log_event("env_error", level=logging.ERROR, file_name=file_name, error=str(e))
        return 1

    chunks: list[str] = []
    refusal_chunks: list[str] = []
    is_completed = False
    refused = False
    exception_logged = False
    event_name = "response_error"
    error_type = "stream_ended_without_completion"
    error = None
    error_code = None
    usage = None
    response_id = None

    answer_ai = ""
    started = time.perf_counter()
    try:
        with client.responses.create(
            model=model,
            instructions=SYSTEM,
            input=DEFAULT_PROMPT,
            stream=True,
        ) as stream:
            for event in stream:
                # Пришёл ответ модели
                if event.type == "response.output_text.delta":
                    print(event.delta, end="", flush=True)
                    chunks.append(event.delta)
                # Модель отклонила запрос (например, из-за нарушения политики безопасности)
                elif event.type == "response.refusal.delta":
                    print(event.delta, end="", flush=True)
                    refusal_chunks.append(event.delta)
                    refused = True
                # Ответ успешно завершён
                elif event.type == "response.completed":
                    usage = event.response.usage
                    response_id = getattr(event.response, "id", None)
                    is_completed = True
                # Ответ завершён, но неполный
                elif event.type == "response.incomplete":
                    usage = event.response.usage
                    response_id = getattr(event.response, "id", None)
                    incomplete_details = getattr(event.response, "incomplete_details", None)
                    event_name = "stream_response_incomplete"
                    error_type = "response.incomplete"
                    error = getattr(incomplete_details, "reason", None)
                # Ответ не выполнен
                elif event.type == "response.failed":
                    usage = event.response.usage
                    response_id = getattr(event.response, "id", None)
                    response_error = getattr(event.response, "error", None)
                    event_name = "stream_response_failed"
                    error_type = "response.failed"
                    error = getattr(response_error, "message", None)
                    error_code = getattr(response_error, "code", None)
                # Произошла ошибка
                elif event.type == "error":
                    event_name = "stream_error"
                    error_type = "error"
                    event_error = getattr(event, "error", None)
                    error = getattr(event_error, "message", None) or getattr(event, "message", None)
                    error_code = getattr(event_error, "code", None) or getattr(event, "code", None)

    except APIError as e:
        exception_logged = True
        log_api_error(e, model=model, file_name=file_name)
        return 1
    finally:
        print("\n\n")
        latency_ms = round((time.perf_counter() - started) * 1000, 2)

        if is_completed and refused:
            answer_ai = "".join(chunks)
            refusal_ai = "".join(refusal_chunks)
            log_event(
                "response_refused",
                level=logging.WARNING,
                file_name=file_name,
                model=model,
                response_id=response_id,
                latency_ms=latency_ms,
                answer_len=len(answer_ai),
                refusal_len=len(refusal_ai),
                input_token=getattr(usage, "input_tokens", None) if usage else None,
                output_token=getattr(usage, "output_tokens", None) if usage else None,
            )
        elif is_completed:
            answer_ai = "".join(chunks)
            log_event(
                "response_ok",
                level=logging.INFO,
                file_name=file_name,
                model=model,
                response_id=response_id,
                latency_ms=latency_ms,
                answer_len=len(answer_ai),
                input_token=getattr(usage, "input_tokens", None) if usage else None,
                output_token=getattr(usage, "output_tokens", None) if usage else None,
            )
        elif not exception_logged:
            # Стрим завершился без response.completed и без явного исключения
            fields = {
                "file_name": file_name,
                "model": model,
                "response_id": response_id,
                "latency_ms": latency_ms,
                "error_type": error_type,
                "error": error,
                "answer_len": len("".join(chunks)),
                "refusal_len": len("".join(refusal_chunks)),
                "input_token": getattr(usage, "input_tokens", None) if usage else None,
                "output_token": getattr(usage, "output_tokens", None) if usage else None,
            }
            if error_code is not None:
                fields["error_code"] = error_code
            log_event(event_name, level=logging.WARNING, **fields)

    return 0 if is_completed and not refused else 1


if __name__ == "__main__":
    raise SystemExit(main())

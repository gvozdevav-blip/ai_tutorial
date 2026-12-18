import time
import logging
from os import getenv

from openai import OpenAI
from openai import (APIError, BadRequestError, AuthenticationError, RateLimitError, APIConnectionError, APIStatusError)
from dotenv import load_dotenv
from login_config import log_event


load_dotenv()
client = OpenAI(
    api_key=getenv("API_KEY"),
    base_url=getenv("BASE_URL"),
    timeout=30,
    max_retries=3,
)

SYSTEM = """
    - Отвечай кратко
    - Отвечай по-русски
    - Если не знаешь, что ответить, то не выдумывай
"""

def main():
    model = getenv("DEEPSEEK")
    started = time.perf_counter()
    try:
        
        resp = client.responses.create(
            model = model,
            instructions = SYSTEM,
            input = "Какая погода в России, Коломенский район, деревня Колодкино",
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        log_event(
            "response_ok",
            level=logging.INFO,
            file_name= "01_ask_ai.py",
            model = resp.model,
            latency_ms = latency_ms,
            input_token = resp.usage.input_tokens,
            output_token = resp.usage.output_tokens,
        )
        
        print(resp.output_text)
    except BadRequestError as e:
        # 400: неверные параметры запроса (например, неподдерживаемый тип инструмента)
        log_event("bad_request", level=logging.ERROR, file_name= "01_ask_ai.py", model=model, error=str(e), body=e.body, request_id = e.request_id)

    except AuthenticationError as e:
        # 401: неверный API-ключ
        log_event("auth_error", level=logging.ERROR, file_name= "01_ask_ai.py", model=model, error=str(e), body=e.body)

    except RateLimitError as e:
        # 429: превышен лимит запросов
        log_event("rate_limit", level=logging.ERROR, file_name= "01_ask_ai.py", model=model, error=str(e), body=e.body)

    except APIConnectionError as e:
        # Проблемы с сетью или таймаут
        log_event("connection_error", level=logging.ERROR, file_name= "01_ask_ai.py", model=model, error=str(e), body=e.body, cause=str(e.__cause__))

    except APIStatusError as e:
        # Все остальные ответы с кодом не 2xx
        log_event(
            "api_status_error",
            level=logging.ERROR,
            file_name= "01_ask_ai.py",
            model=model,
            status_code=e.status_code,
            error=str(e),
            body=e.body,
            request_id=e.request_id,
        )

    except APIError as e:
        # Общий запасной вариант
        log_event("api_error", level=logging.ERROR, file_name= "01_ask_ai.py", model=model, error=str(e), body=e.body)


if __name__=="__main__":
    main()
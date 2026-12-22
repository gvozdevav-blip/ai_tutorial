# Учебный проект по работе с API LLM-провайдеров

Небольшой проект с примерами работы с Python SDK разных провайдеров. Сейчас в нём показаны обычный запрос к модели, потоковый вывод ответа и структурированное извлечение данных через OpenAI SDK. Числовые префиксы в именах файлов задают рекомендуемый порядок изучения.

## Возможности

- `examples/openai/01_ask_ai.py` — отправляет запрос и выводит готовый ответ. [Методичка](examples/openai/01_ask_ai.md).
- `examples/openai/02_ask_ai_stream.py` — выводит ответ по мере генерации. [Методичка](examples/openai/02_ask_ai_stream.md).
- `examples/openai/03_structured_output.py` — извлекает данные заказа в Pydantic-модель и выводит JSON. [Методичка](examples/openai/03_structured_output.md).
- Структурированное JSON-логирование в файл и консоль.
- Обработка основных ошибок API, ошибок валидации и корректные коды возврата процесса.

## Требования

- Python 3.12 — версия зафиксирована в `.python-version`.
- [uv](https://docs.astral.sh/uv/) для установки зависимостей.
- API-ключ и базовый URL совместимого провайдера.

## Установка

1. Установите зависимости:

   ```bash
   uv sync
   ```

2. Создайте локальный файл `.env` из шаблона:

   ```bash
   cp .env.example .env
   ```

3. Заполните переменные в `.env`:

   ```dotenv
   API_KEY=your_api_key_here
   BASE_URL=https://api.openai.com/v1
   MODEL=your_model_name
   ```

Файл `.env` содержит секреты и уже исключён из Git. Не добавляйте его в репозиторий.

## Переменные окружения

| Переменная | Обязательна | Назначение |
| --- | --- | --- |
| `API_KEY` | Да | API-ключ провайдера |
| `BASE_URL` | Да | Базовый URL API, например `https://api.openai.com/v1` |
| `MODEL` | Да | Идентификатор используемой модели |
| `LOG_FILE` | Нет | Путь к лог-файлу, по умолчанию `ai.log` |
| `LOG_LEVEL` | Нет | Уровень логирования, по умолчанию `INFO` |

## Запуск

Обычный запрос:

```bash
uv run python -m examples.openai.01_ask_ai
```

Потоковый ответ:

```bash
uv run python -m examples.openai.02_ask_ai_stream
```

Структурированное извлечение данных:

```bash
uv run python -m examples.openai.03_structured_output
```

Все примеры возвращают:

- `0` — запрос успешно выполнен и модель вернула корректный ответ;
- `1` — ошибка конфигурации или API, отказ модели, неуспешное завершение потока либо ошибка валидации структурированного ответа.

Это позволяет использовать их в shell-скриптах и CI: например, команда `uv run python -m examples.openai.01_ask_ai && echo OK` выполнит `echo` только при успешном запросе.

## Логи

События записываются в `ai.log` в формате JSON и дублируются в консоль. Успешный потоковый ответ логируется как `response_ok`, отказ модели — отдельно как `response_refused`. Файл автоматически ротируется при достижении 5 МБ, хранится до трёх резервных копий. Логи не должны содержать API-ключи и другие секреты.

## Тесты

Запуск тестов:

```bash
uv run pytest
```

## Проверка кода

```bash
uv run ruff check .
uv run ruff format --check .
uv run pyright
```

## Структура проекта

```text
.
├── examples/
│   ├── __init__.py
│   ├── common/
│   │   ├── __init__.py
│   │   ├── env.py
│   │   └── logging_config.py
│   └── openai/
│       ├── __init__.py
│       ├── 01_ask_ai.py
│       ├── 01_ask_ai.md
│       ├── 02_ask_ai_stream.py
│       ├── 02_ask_ai_stream.md
│       ├── 03_structured_output.py
│       ├── 03_structured_output.md
│       ├── api_errors.py
│       └── config.py
├── .env.example
├── .python-version
├── pyproject.toml
├── pyrightconfig.json
├── tests/
│   ├── test_api_errors.py
│   ├── test_logging_config.py
│   ├── test_stream_status.py
│   └── test_structured_output.py
└── uv.lock
```

- `examples/common/env.py` читает обязательные переменные окружения.
- `examples/common/logging_config.py` настраивает логирование и формирует структурированные события.
- `examples/openai/api_errors.py` централизованно обрабатывает ошибки OpenAI SDK.
- `examples/openai/config.py` создаёт клиент OpenAI.

В дальнейшем рядом с `examples/openai` можно добавить `examples/anthropic` с примерами для Anthropic SDK.

import json
import logging
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from os import getenv

_logger: logging.Logger | None = None


def setup_logging(log_file: str | None = None) -> logging.Logger:
    """Настроить и вернуть логгер приложения."""
    logger = logging.getLogger("tutorial")
    logger.setLevel(getenv("LOG_LEVEL", "INFO"))

    # Защита от дублирования handler'ов при повторном вызове
    if logger.handlers:
        return logger

    handler = RotatingFileHandler(
        log_file or getenv("LOG_FILE", "ai.log"),
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("%(message)s"))

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(message)s"))

    logger.addHandler(handler)
    logger.addHandler(console)
    logger.propagate = False
    return logger


def get_logger() -> logging.Logger:
    """Вернуть логгер, создав его при первом обращении."""
    global _logger
    if _logger is None:
        _logger = setup_logging()
    return _logger


def serialize_record(record: dict[str, object]) -> str:
    """Сериализовать событие, не прерывая программу из-за поля лога."""
    try:
        return json.dumps(record, ensure_ascii=False, default=str)
    except (TypeError, ValueError) as error:
        fallback = {
            "timestamp": record.get("timestamp"),
            "level": record.get("level"),
            "file_name": record.get("file_name"),
            "event": record.get("event"),
            "serialization_error": str(error),
        }
        return json.dumps(fallback, ensure_ascii=False, default=str)


def log_event(event: str, level: int = logging.INFO, file_name: str | None = None, **fields: object) -> None:
    """Записать структурированное событие в лог."""
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "level": logging.getLevelName(level),
        "file_name": file_name,
        "event": event,
        **fields,
    }
    get_logger().log(level, serialize_record(record))

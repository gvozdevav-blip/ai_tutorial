import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from os import getenv


LOG_FILE = getenv("LOG_FILE", "ai.log")
LOG_LEVEL = getenv("LOG_LEVEL", "INFO")

def setup_logging(log_file: str = LOG_FILE) -> logging.Logger:
    """Настроить и вернуть логгер ask_ai."""
    logger = logging.getLogger("ask_ai")
    logger.setLevel(LOG_LEVEL)

    # Защита от дублирования handler'ов при повторном вызове
    if logger.handlers:
        return logger

    handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("%(message)s"))

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(message)s"))

    logger.addHandler(handler)
    logger.addHandler(console)
    return logger


logger = setup_logging()


def log_event(event: str, level: int = logging.INFO, file_name:str = None, **fields):
    """Записать структурированное событие в лог."""
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": logging.getLevelName(level),
        "file_name": file_name,
        "event": event,
        **fields,
    }
    logger.log(level, json.dumps(record, ensure_ascii=False))
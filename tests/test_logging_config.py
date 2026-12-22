import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from examples.common import logging_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_python(script: str, *, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=cwd,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def test_import_does_not_create_log_file(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    env.pop("LOG_FILE", None)
    env.pop("LOG_LEVEL", None)

    run_python("import examples.common.logging_config", cwd=tmp_path, env=env)

    assert not (tmp_path / "ai.log").exists()


def test_first_log_event_creates_log_file(tmp_path: Path) -> None:
    log_file = tmp_path / "test.log"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    env["LOG_FILE"] = str(log_file)
    env["LOG_LEVEL"] = "INFO"

    run_python(
        "from examples.common.logging_config import log_event; log_event('test_event')",
        cwd=tmp_path,
        env=env,
    )

    record = json.loads(log_file.read_text(encoding="utf-8"))
    assert record["event"] == "test_event"


def test_log_event_serializes_non_json_values(monkeypatch: pytest.MonkeyPatch) -> None:
    messages: list[str] = []

    class CapturingLogger:
        def log(self, level: int, message: str) -> None:
            messages.append(message)

    monkeypatch.setattr(logging_config, "get_logger", lambda: CapturingLogger())

    logging_config.log_event(
        "test_event",
        payload=object(),
        raw=b"bytes",
    )

    record = json.loads(messages[0])
    assert isinstance(record["payload"], str)
    assert record["raw"] == "b'bytes'"


def test_log_event_falls_back_on_circular_data(monkeypatch: pytest.MonkeyPatch) -> None:
    messages: list[str] = []

    class CapturingLogger:
        def log(self, level: int, message: str) -> None:
            messages.append(message)

    monkeypatch.setattr(logging_config, "get_logger", lambda: CapturingLogger())
    circular: list[Any] = []
    circular.append(circular)

    logging_config.log_event("circular_event", circular=circular)

    record = json.loads(messages[0])
    assert record["event"] == "circular_event"
    assert "serialization_error" in record
    assert "circular" not in record

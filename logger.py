"""
Simple logger module.

Levels:
    0 - informational messages
    1 - non-critical errors
    2 - critical errors (also logged to 'critical_errors.log')
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Final

_messages: int = 0
_errors: int = 0
_critical_errors: int = 0

_CRITICAL_ERROR_LOG_FILE: Final[Path] = Path("critical_errors.log")


def messages_count() -> int:
    """Return the number of informational messages logged."""
    return _messages


def errors_count() -> int:
    """Return the number of non-critical errors logged."""
    return _errors


def critical_errors_count() -> int:
    """Return the number of critical errors logged."""
    return _critical_errors


def log(level: int, message: str) -> None:
    """
    Log a message with a given severity level.

    Args:
        level: 0 for info, 1 for error, 2 for critical error.
        message: Human-readable text describing the event.

    Behavior:
        - All messages are printed to stdout with a timestamp.
        - Level 2 messages are additionally appended to 'critical_errors.log'.
    """
    global _messages, _errors, _critical_errors

    now_str = datetime.now().isoformat(sep=" ", timespec="seconds")

    if level == 0:
        _messages += 1
        print(f"{now_str}: {message}")
    elif level == 1:
        _errors += 1
        print(f"{now_str} Error: {message}")
    elif level == 2:
        _critical_errors += 1
        formatted = f"{now_str} Error: {message}"
        print(formatted)
        _log_critical_error_to_file(formatted)
    else:
        print(f"Unknown level: {level}. Message: {message}")


def _log_critical_error_to_file(message: str) -> None:
    """
    Append a critical error message to the dedicated log file.
    """
    try:
        with _CRITICAL_ERROR_LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(message + "\n")
    except Exception as exc:  # noqa: BLE001
        print(f"Failed to log critical error to file: {exc}")

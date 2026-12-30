"""Structured logging utilities for PROJECT ULTRON."""

from __future__ import annotations

import logging
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable, Optional

LogCallback = Callable[[str, str, str], None]  # (timestamp, level, message)


class CallbackLogHandler(logging.Handler):
    """Forwards log records to a UI or listener callback in a clean format."""

    def __init__(self, callback: LogCallback) -> None:
        super().__init__()
        self._callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        try:
            ts = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
            level = getattr(record, "ultron_level", record.levelname)
            msg = self.format(record)
            self._callback(ts, level, msg)
        except Exception:
            self.handleError(record)


def setup_logging(
    log_dir: Path,
    level: str = "INFO",
    ui_callback: Optional[LogCallback] = None,
) -> logging.Logger:
    """Configure root 'ultron' logger with console, rotating file, and optional UI callback."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "ultron.log"

    logger = logging.getLogger("ultron")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()
    logger.propagate = False

    file_fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = RotatingFileHandler(
        log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(file_fmt)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(file_fmt)
    logger.addHandler(console_handler)

    if ui_callback is not None:
        cb_handler = CallbackLogHandler(ui_callback)
        cb_handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(cb_handler)

    return logger


def get_logger(name: str = "ultron") -> logging.Logger:
    """Return a child logger under the 'ultron' namespace."""
    if name == "ultron" or name.startswith("ultron."):
        return logging.getLogger(name)
    return logging.getLogger(f"ultron.{name}")

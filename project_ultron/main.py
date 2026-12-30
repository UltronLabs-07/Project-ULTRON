"""Entry point for PROJECT ULTRON v1.0 desktop AI assistant."""

from __future__ import annotations

import argparse
import sys

import pyautogui
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from ai.ai_engine import UltronAIEngine
from config import get_config
from interface.main_window import UltronMainWindow
from utils.logger import setup_logging


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PROJECT ULTRON v1.0")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Launch UI, verify core initialization, and exit cleanly after 1.5s.",
    )
    args = parser.parse_args(argv)

    cfg = get_config()
    setup_logging(log_dir=cfg.log_dir, level=cfg.log_level)

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = cfg.pyautogui_pause

    app = QApplication(sys.argv)
    app.setApplicationName(cfg.app_name)
    app.setApplicationVersion(cfg.version)

    engine = UltronAIEngine(config=cfg)
    window = UltronMainWindow(engine=engine)
    app.aboutToQuit.connect(window.shutdown_workers)
    window.show()

    if args.smoke_test:
        QTimer.singleShot(1500, window.close)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

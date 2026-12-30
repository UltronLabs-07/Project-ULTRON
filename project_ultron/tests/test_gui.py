"""GUI smoke tests for PROJECT ULTRON PySide6 widgets."""

import os

import pytest
from PySide6.QtWidgets import QApplication

from ai.ai_engine import UltronAIEngine
from interface.main_window import UltronMainWindow


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app


def test_main_window_instantiates_and_updates_states(qapp):
    engine = UltronAIEngine()
    win = UltronMainWindow(engine=engine, enable_voice=False)
    assert win.windowTitle() == "PROJECT ULTRON v1.0"

    for state in ("idle", "listening", "processing", "executing", "speaking", "halted"):
        win.ai_core.set_state(state)
        assert win.ai_core.state() == state

    assert win.voice_btn.text() == "VOICE: MUTED"
    assert win.terminal.mic_btn.text() == "SPEAK"

    win.terminal._fill_command("Open Notepad and write Hello World.")
    assert "Hello World" in win.terminal.input_box.toPlainText()
    win.terminal.clear_input()
    assert win.terminal.input_box.toPlainText() == ""

    win._trigger_emergency_stop()
    assert engine.stop_manager.is_triggered() is True
    assert win.ai_core.state() == "halted"
    win.close()

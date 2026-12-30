"""Command terminal input widget with history navigation and quick-command chips."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class _TerminalEdit(QPlainTextEdit):
    """Multi-line command box where Enter submits and Up/Down cycles command history."""

    submitRequested = Signal()
    historyUp = Signal()
    historyDown = Signal()
    typingActivity = Signal(bool)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        mods = event.modifiers()

        if key in (Qt.Key_Return, Qt.Key_Enter) and not (mods & Qt.ShiftModifier):
            event.accept()
            self.submitRequested.emit()
            return

        if key == Qt.Key_Up and not self.toPlainText().strip():
            event.accept()
            self.historyUp.emit()
            return

        if key == Qt.Key_Up and self.textCursor().blockNumber() == 0:
            event.accept()
            self.historyUp.emit()
            return

        if key == Qt.Key_Down and self.textCursor().blockNumber() == self.blockCount() - 1:
            event.accept()
            self.historyDown.emit()
            return

        super().keyPressEvent(event)
        self.typingActivity.emit(bool(self.toPlainText().strip()))


class CommandTerminalWidget(QFrame):
    """ULTRON command terminal with input, history, clear, voice mic, and execute trigger."""

    commandSubmitted = Signal(str)
    typingChanged = Signal(bool)
    voiceListenRequested = Signal()

    QUICK_COMMANDS = (
        ("Hello Ultron", "Hello Ultron"),
        ("Notepad + Space", "Open Notepad and write a paragraph about space."),
        ("Calc 245 × 67", "Open Calculator and calculate 245 * 67."),
        ("Search Solar System", "Open Chrome and search for the solar system."),
        ("Switch Window", "Switch between windows"),
    )

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("MetallicPanel")

        self._history: list[str] = []
        self._history_index: int = -1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        # Header + quick directive chips
        top_row = QHBoxLayout()
        title = QLabel("COMMAND TERMINAL // ULTRON://CMD >")
        title.setObjectName("PanelHeader")
        top_row.addWidget(title)
        top_row.addStretch()

        for label, cmd in self.QUICK_COMMANDS:
            chip = QPushButton(label)
            chip.setObjectName("ChipBtn")
            chip.setToolTip(cmd)
            chip.clicked.connect(lambda _=False, c=cmd: self._fill_command(c))
            top_row.addWidget(chip)
        layout.addLayout(top_row)

        # Input + buttons row
        input_row = QHBoxLayout()
        input_row.setSpacing(10)

        self.input_box = _TerminalEdit()
        self.input_box.setObjectName("TerminalInput")
        self.input_box.setPlaceholderText(
            "Type or click SPEAK (Ctrl+M) to talk to ULTRON — e.g. 'Hello Ultron' or 'Open Notepad and write about space'..."
        )
        self.input_box.setFixedHeight(74)
        self.input_box.submitRequested.connect(self._on_submit)
        self.input_box.historyUp.connect(self._prev_history)
        self.input_box.historyDown.connect(self._next_history)
        self.input_box.typingActivity.connect(self.typingChanged.emit)
        input_row.addWidget(self.input_box, stretch=1)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(6)

        self.send_btn = QPushButton("EXECUTE")
        self.send_btn.setObjectName("ExecuteBtn")
        self.send_btn.clicked.connect(self._on_submit)
        btn_col.addWidget(self.send_btn)

        sub_btn_row = QHBoxLayout()
        sub_btn_row.setSpacing(6)

        self.mic_btn = QPushButton("SPEAK")
        self.mic_btn.setObjectName("SecondaryBtn")
        self.mic_btn.setToolTip("Speak a voice command via microphone (Ctrl+M)")
        self.mic_btn.clicked.connect(self.voiceListenRequested.emit)
        sub_btn_row.addWidget(self.mic_btn)

        self.clear_btn = QPushButton("CLEAR")
        self.clear_btn.setObjectName("SecondaryBtn")
        self.clear_btn.clicked.connect(self.clear_input)
        sub_btn_row.addWidget(self.clear_btn)

        btn_col.addLayout(sub_btn_row)
        input_row.addLayout(btn_col)
        layout.addLayout(input_row)

    def _fill_command(self, cmd: str) -> None:
        self.input_box.setPlainText(cmd)
        self.input_box.setFocus()
        cursor = self.input_box.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input_box.setTextCursor(cursor)
        self.typingChanged.emit(True)

    def clear_input(self) -> None:
        self.input_box.clear()
        self.typingChanged.emit(False)
        self.input_box.setFocus()

    def set_busy(self, busy: bool) -> None:
        self.send_btn.setEnabled(not busy)
        self.mic_btn.setEnabled(not busy)
        self.input_box.setReadOnly(busy)

    def set_listening(self, listening: bool) -> None:
        self.mic_btn.setText("LISTENING..." if listening else "SPEAK")
        self.mic_btn.setEnabled(not listening)
        self.send_btn.setEnabled(not listening)

    def _on_submit(self) -> None:
        if not self.send_btn.isEnabled():
            return
        cmd = self.input_box.toPlainText().strip()
        if not cmd:
            return
        if not self._history or self._history[-1] != cmd:
            self._history.append(cmd)
        self._history_index = len(self._history)
        self.input_box.clear()
        self.typingChanged.emit(False)
        self.commandSubmitted.emit(cmd)

    def _prev_history(self) -> None:
        if not self._history:
            return
        if self._history_index == -1:
            self._history_index = len(self._history) - 1
        elif self._history_index > 0:
            self._history_index -= 1
        self.input_box.setPlainText(self._history[self._history_index])

    def _next_history(self) -> None:
        if not self._history or self._history_index == -1:
            return
        if self._history_index < len(self._history) - 1:
            self._history_index += 1
            self.input_box.setPlainText(self._history[self._history_index])
        else:
            self._history_index = len(self._history)
            self.input_box.clear()

"""Live system log feed widget with timestamps and severity indicators."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Optional

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class SystemLogsWidget(QFrame):
    """Displays timestamped ULTRON activity logs with success/failure indicators."""

    LEVEL_STYLE = {
        "INFO": ("#94A3B8", "INFO"),
        "PLAN": ("#38BDF8", "PLAN"),
        "EXEC": ("#FF2E4D", "EXEC"),
        "ULTRON": ("#FF4D6A", "ULTRON"),
        "SUCCESS": ("#10B981", "OK"),
        "WARNING": ("#F59E0B", "WARN"),
        "ERROR": ("#EF4444", "FAIL"),
        "CRITICAL": ("#FF1E42", "HALT"),
    }

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("MetallicPanel")
        self._count = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        header_row = QHBoxLayout()
        title = QLabel("SYSTEM LOG // LIVE TELEMETRY")
        title.setObjectName("PanelHeader")
        header_row.addWidget(title)
        header_row.addStretch()

        self.count_label = QLabel("0 EVENTS")
        self.count_label.setStyleSheet("color: #64748B; font-size: 10px;")
        header_row.addWidget(self.count_label)

        clear_btn = QPushButton("CLEAR")
        clear_btn.setObjectName("ChipBtn")
        clear_btn.clicked.connect(self.clear_logs)
        header_row.addWidget(clear_btn)
        layout.addLayout(header_row)

        self.log_view = QTextEdit()
        self.log_view.setObjectName("SystemLogFeed")
        self.log_view.setReadOnly(True)
        layout.addWidget(self.log_view, stretch=1)

    def append_log(self, timestamp: str, level: str, message: str) -> None:
        ts = timestamp or datetime.now().strftime("%H:%M:%S")
        lvl_key = level.upper()
        color, tag = self.LEVEL_STYLE.get(lvl_key, ("#94A3B8", lvl_key[:4]))
        safe_msg = html.escape(message)

        line = (
            f'<span style="color:#525B6C;">[{html.escape(ts)}]</span> '
            f'<span style="color:{color}; font-weight:bold;">[{tag}]</span> '
            f'<span style="color:#E2E8F0;">{safe_msg}</span>'
        )
        self.log_view.append(line)
        self._count += 1
        self.count_label.setText(f"{self._count} EVENTS")

        sb = self.log_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def clear_logs(self) -> None:
        self.log_view.clear()
        self._count = 0
        self.count_label.setText("0 EVENTS")

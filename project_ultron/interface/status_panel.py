"""Real-time execution telemetry & action-plan checklist panel."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ai.planner import ActionPlan


class StatusPanelWidget(QFrame):
    """Displays AI status, current task, completed action count, execution state, and plan steps."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("MetallicPanel")

        self._completed_actions = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        header = QLabel("STATUS PANEL // EXECUTION MATRIX")
        header.setObjectName("PanelHeader")
        layout.addWidget(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)

        self.ai_status_val = self._make_metric_row(grid, 0, "AI ENGINE", "PROBING...")
        self.exec_state_val = self._make_metric_row(grid, 1, "STATE", "IDLE")
        self.current_task_val = self._make_metric_row(grid, 2, "CURRENT TASK", "Awaiting directive")
        self.completed_val = self._make_metric_row(grid, 3, "ACTIONS DONE", "0")
        layout.addLayout(grid)

        plan_header = QLabel("ACTIVE ACTION PLAN")
        plan_header.setStyleSheet(
            "color: #94A3B8; font-size: 10px; font-weight: 700; letter-spacing: 1.5px; margin-top: 4px;"
        )
        layout.addWidget(plan_header)

        self.step_list = QListWidget()
        self.step_list.setObjectName("PlanStepList")
        self.step_list.setMinimumHeight(110)
        layout.addWidget(self.step_list, stretch=1)

    def _make_metric_row(self, grid: QGridLayout, row: int, label_text: str, initial: str) -> QLabel:
        key = QLabel(label_text)
        key.setStyleSheet("color: #64748B; font-size: 10px; font-weight: 700; letter-spacing: 1px;")
        val = QLabel(initial)
        val.setStyleSheet("color: #F1F5F9; font-size: 11px; font-weight: 600;")
        val.setWordWrap(False)
        grid.addWidget(key, row, 0, alignment=Qt.AlignLeft | Qt.AlignVCenter)
        grid.addWidget(val, row, 1, alignment=Qt.AlignRight | Qt.AlignVCenter)
        return val

    def set_ai_status(self, text: str, connected: bool) -> None:
        self.ai_status_val.setText(text)
        color = "#10B981" if connected else "#F59E0B"
        self.ai_status_val.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 700;")

    def set_execution_state(self, state: str) -> None:
        upper = state.upper()
        self.exec_state_val.setText(upper)
        color_map = {
            "IDLE": "#94A3B8",
            "LISTENING": "#38BDF8",
            "UNDERSTANDING": "#F59E0B",
            "PLANNING": "#F59E0B",
            "EXECUTING": "#FF1E42",
            "VERIFYING": "#38BDF8",
            "COMPLETED": "#10B981",
            "STOPPED": "#F59E0B",
            "ERROR": "#EF4444",
        }
        color = color_map.get(upper, "#F1F5F9")
        self.exec_state_val.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 800;")

    def set_current_task(self, task: str) -> None:
        short = task if len(task) <= 42 else f"{task[:39]}..."
        self.current_task_val.setText(short)
        self.current_task_val.setToolTip(task)

    def increment_completed_actions(self, delta: int = 1) -> None:
        self._completed_actions += delta
        self.completed_val.setText(str(self._completed_actions))

    def load_plan(self, plan: ActionPlan) -> None:
        self.step_list.clear()
        for step in plan.steps:
            item = QListWidgetItem(f"[ ] {step.index}. {step.description}")
            item.setForeground(QColor("#94A3B8"))
            self.step_list.addItem(item)

    def update_step_status(self, index: int, status: str, description: str) -> None:
        row = index - 1
        if row < 0 or row >= self.step_list.count():
            return
        item = self.step_list.item(row)
        prefix, color = {
            "running": ("[▶]", "#FF2E4D"),
            "done": ("[✓]", "#10B981"),
            "failed": ("[✗]", "#EF4444"),
            "skipped": ("[-]", "#F59E0B"),
        }.get(status, ("[ ]", "#94A3B8"))
        item.setText(f"{prefix} {index}. {description}")
        item.setForeground(QColor(color))
        self.step_list.scrollToItem(item)

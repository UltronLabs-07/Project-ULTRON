"""Animated Ultron Central AI Core visualization widget using QPainter."""

from __future__ import annotations

import math
import random
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QWidget


class AICoreWidget(QWidget):
    """Custom-painted Ultron AI Core with distinct animations for each execution state."""

    STATES = ("idle", "listening", "processing", "executing", "speaking", "halted")

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._state = "idle"
        self._phase = 0.0
        self._scan_y = 0.0
        self._glitch_timer = 0
        self._glitch_dx = 0.0
        self._status_label = "CORE STANDBY"

        self.setMinimumSize(250, 250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 FPS — smooth & lightweight for integrated GPUs
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def state(self) -> str:
        return self._state

    def set_state(self, state: str, label: Optional[str] = None) -> None:
        normalized = state.strip().lower()
        if normalized not in self.STATES:
            normalized = "idle"
        self._state = normalized
        if label is not None:
            self._status_label = label.upper()
        else:
            default_labels = {
                "idle": "CORE STANDBY",
                "listening": "RECEIVING DIRECTIVE",
                "processing": "NEURAL PLANNING",
                "executing": "EXECUTING SEQUENCE",
                "speaking": "VOCAL OUTPUT ACTIVE",
                "halted": "EMERGENCY HALT",
            }
            self._status_label = default_labels[normalized]
        self.update()

    def _tick(self) -> None:
        speed = {
            "idle": 0.04,
            "listening": 0.08,
            "processing": 0.16,
            "executing": 0.22,
            "speaking": 0.19,
            "halted": 0.12,
        }[self._state]
        self._phase += speed
        self._scan_y = (self._scan_y + (0.015 if self._state in {"processing", "executing"} else 0.007)) % 1.0

        # Subtle glitch pulse primarily during processing/executing
        if self._state in {"processing", "executing", "halted"} and random.random() < 0.07:
            self._glitch_timer = 2
            self._glitch_dx = random.uniform(-3.5, 3.5)
        elif self._glitch_timer > 0:
            self._glitch_timer -= 1
            if self._glitch_timer == 0:
                self._glitch_dx = 0.0

        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())
        cx = w / 2.0 + self._glitch_dx
        cy = h / 2.0
        radius = max(70.0, min(w, h) * 0.40)

        # Dark radial chamber background
        bg_grad = QRadialGradient(cx, cy, radius * 1.45)
        if self._state == "halted":
            bg_grad.setColorAt(0.0, QColor(90, 12, 18, 120))
            bg_grad.setColorAt(0.55, QColor(32, 6, 10, 70))
        elif self._state == "executing":
            bg_grad.setColorAt(0.0, QColor(225, 29, 72, 110))
            bg_grad.setColorAt(0.55, QColor(65, 10, 22, 65))
        elif self._state == "processing":
            bg_grad.setColorAt(0.0, QColor(255, 42, 68, 85))
            bg_grad.setColorAt(0.55, QColor(50, 8, 18, 55))
        else:
            bg_grad.setColorAt(0.0, QColor(180, 20, 45, 55))
            bg_grad.setColorAt(0.55, QColor(25, 8, 14, 35))
        bg_grad.setColorAt(1.0, QColor(5, 5, 7, 0))
        painter.fillRect(self.rect(), bg_grad)

        # Subtle HUD grid crosshairs
        grid_pen = QPen(QColor(120, 25, 42, 42), 1.0, Qt.DashLine)
        painter.setPen(grid_pen)
        painter.drawLine(QPointF(cx - radius * 1.2, cy), QPointF(cx + radius * 1.2, cy))
        painter.drawLine(QPointF(cx, cy - radius * 1.2), QPointF(cx, cy + radius * 1.2))

        # Accent color per state
        if self._state == "halted":
            primary = QColor(245, 158, 11) if int(self._phase * 4) % 2 == 0 else QColor(255, 30, 66)
        elif self._state == "listening":
            primary = QColor(255, 65, 92)
        elif self._state == "executing":
            primary = QColor(255, 30, 66)
        else:
            primary = QColor(225, 29, 72)

        # 1. Outer segmented tactical ring
        outer_r = radius * 0.96
        outer_rect = QRectF(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2)
        rot_outer = math.degrees(self._phase * 0.6) % 360
        pen_outer = QPen(QColor(primary.red(), primary.green(), primary.blue(), 170), 2.2)
        painter.setPen(pen_outer)
        for i in range(6):
            start = int((rot_outer + i * 60) * 16)
            painter.drawArc(outer_rect, start, 38 * 16)

        # 2. Counter-rotating inner telemetry ring
        mid_r = radius * 0.77
        mid_rect = QRectF(cx - mid_r, cy - mid_r, mid_r * 2, mid_r * 2)
        rot_mid = -math.degrees(self._phase * 1.1) % 360
        pen_mid = QPen(QColor(255, 80, 105, 140), 1.6)
        painter.setPen(pen_mid)
        for i in range(8):
            start = int((rot_mid + i * 45) * 16)
            painter.drawArc(mid_rect, start, 22 * 16)

        # 3. Animated perimeter audio/neural waveform ring
        wave_r = radius * 0.64
        wave_amp = {
            "idle": 3.0,
            "listening": 8.0,
            "processing": 11.0,
            "executing": 14.0,
            "speaking": 15.0,
            "halted": 4.0,
        }[self._state]
        wave_freq = 12 if self._state in {"executing", "processing"} else 8

        wave_path = QPainterPath()
        segments = 72
        for i in range(segments + 1):
            theta = (i / segments) * 2.0 * math.pi
            ripple = math.sin(theta * wave_freq + self._phase * 3.0) * math.cos(theta * 3 - self._phase * 1.7)
            r = wave_r + ripple * wave_amp
            px = cx + math.cos(theta) * r
            py = cy + math.sin(theta) * r
            if i == 0:
                wave_path.moveTo(px, py)
            else:
                wave_path.lineTo(px, py)
        painter.setPen(QPen(QColor(primary.red(), primary.green(), primary.blue(), 200), 1.8))
        painter.drawPath(wave_path)

        # 4. Geometric Ultron hexagonal core lattice
        pulse = 1.0 + 0.06 * math.sin(self._phase * 2.5)
        core_r = radius * 0.40 * pulse
        hex_path = QPainterPath()
        rot_hex = self._phase * 0.35
        for i in range(6):
            ang = rot_hex + i * (math.pi / 3.0)
            px = cx + math.cos(ang) * core_r
            py = cy + math.sin(ang) * core_r
            if i == 0:
                hex_path.moveTo(px, py)
            else:
                hex_path.lineTo(px, py)
        hex_path.closeSubpath()

        core_grad = QRadialGradient(cx, cy, core_r)
        core_grad.setColorAt(0.0, QColor(255, 190, 200, 230))
        core_grad.setColorAt(0.45, QColor(primary.red(), primary.green(), primary.blue(), 200))
        core_grad.setColorAt(1.0, QColor(90, 10, 25, 120))
        painter.setBrush(core_grad)
        painter.setPen(QPen(QColor(255, 110, 130, 220), 2.0))
        painter.drawPath(hex_path)
        painter.setBrush(Qt.NoBrush)

        # Inner Ultron eye slit / reticle
        eye_w = core_r * 0.88
        eye_h = core_r * (0.28 if self._state != "idle" else 0.22)
        painter.setPen(QPen(QColor(255, 230, 235, 220), 1.5))
        painter.drawEllipse(QPointF(cx, cy), eye_w * 0.32, eye_h)

        # Processing radar sweep line
        if self._state in {"processing", "executing"}:
            sweep_ang = self._phase * 2.4
            sx = cx + math.cos(sweep_ang) * outer_r
            sy = cy + math.sin(sweep_ang) * outer_r
            painter.setPen(QPen(QColor(255, 70, 95, 160), 1.5))
            painter.drawLine(QPointF(cx, cy), QPointF(sx, sy))

        # Horizontal animated scanline across widget
        scan_line_y = self._scan_y * h
        painter.setPen(QPen(QColor(255, 30, 66, 55), 1.2))
        painter.drawLine(QPointF(12, scan_line_y), QPointF(w - 12, scan_line_y))

        # Bottom state caption inside core chamber
        painter.setPen(QColor(241, 245, 249, 210))
        font = QFont("Cascadia Mono", 9, QFont.Bold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 2.2)
        painter.setFont(font)
        caption_rect = QRectF(0, h - 28, w, 22)
        painter.drawText(caption_rect, Qt.AlignCenter, f"[ {self._status_label} ]")

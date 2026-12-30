"""Main ULTRON desktop window, custom header, worker threading, and confirmation bridge."""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Optional

from PySide6.QtCore import QObject, QPoint, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizeGrip,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ai.ai_engine import UltronAIEngine
from ai.base_provider import ProviderStatus
from ai.executor import ExecutionResult
from ai.planner import ActionPlan, ActionStep
from interface.ai_core import AICoreWidget
from interface.status_panel import StatusPanelWidget
from interface.styles import ULTRON_STYLESHEET
from interface.system_logs import SystemLogsWidget
from interface.terminal import CommandTerminalWidget
from safety.permissions import ConfirmationRequest
from utils.languages import SUPPORTED_LANGUAGES, resolve_language, translate_text
from utils.logger import setup_logging
from utils.voice import UltronSpeechRecognizer, UltronVoiceEngine


class LogSignalBridge(QObject):
    """Thread-safe Qt bridge for streaming Python logger events to SystemLogsWidget."""

    logReceived = Signal(str, str, str)


class VoiceSignalBridge(QObject):
    """Thread-safe Qt bridge for TTS speaking-state updates."""

    speakingChanged = Signal(bool)


class VoiceListenWorker(QThread):
    """Captures one spoken phrase from the user's microphone off the UI thread."""

    transcriptReady = Signal(bool, str)

    def __init__(self, language: str = "auto", parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._recognizer = UltronSpeechRecognizer(language=language)

    def run(self) -> None:
        ok, text = self._recognizer.listen_once()
        self.transcriptReady.emit(ok, text)


class HealthCheckWorker(QThread):
    """Background probe for AI provider availability so GUI startup stays instantaneous."""

    statusReady = Signal(object)

    def __init__(self, engine: UltronAIEngine, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._engine = engine

    def run(self) -> None:
        status = self._engine.get_provider_status()
        self.statusReady.emit(status)


class CommandWorker(QThread):
    """Runs command understanding, planning, and execution off the UI thread."""

    stateChanged = Signal(str, str)  # (exec_state, core_state)
    planReady = Signal(object)
    stepStarted = Signal(int, str)
    stepDone = Signal(int, str, str, str, bool)
    stepFailed = Signal(int, str, str)
    finishedResult = Signal(object)
    confirmationNeeded = Signal(object)

    def __init__(self, engine: UltronAIEngine, command: str, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._command = command
        self._confirm_event = threading.Event()
        self._confirm_answer = False

    def ask_user_sync(self, request: ConfirmationRequest) -> bool:
        """Called from worker thread by PermissionManager; blocks until GUI responds."""
        self._confirm_event.clear()
        self._confirm_answer = False
        self.confirmationNeeded.emit(request)
        self._confirm_event.wait()
        return self._confirm_answer

    def resolve_confirmation(self, approved: bool) -> None:
        self._confirm_answer = approved
        self._confirm_event.set()

    def run(self) -> None:
        try:
            self._engine.stop_manager.reset()
            self.stateChanged.emit("PLANNING", "processing")
            plan: ActionPlan = self._engine.plan_command(self._command)
            self.planReady.emit(plan)

            self.stateChanged.emit("EXECUTING", "executing")
            result = self._engine.execute_plan(
                plan=plan,
                on_step_start=lambda s: self.stepStarted.emit(s.index, s.description),
                on_step_done=lambda s: self.stepDone.emit(s.index, s.action, s.description, s.output, s.verified),
                on_step_fail=lambda s, err: self.stepFailed.emit(s.index, s.description, err),
            )
            self.finishedResult.emit(result)
        except Exception as exc:
            self.finishedResult.emit(
                ExecutionResult(
                    success=False,
                    completed_steps=0,
                    total_steps=0,
                    stopped_by_user=self._engine.stop_manager.is_triggered(),
                    message=str(exc),
                )
            )


class UltronConfirmDialog(QDialog):
    """Styled confirmation modal for safety-sensitive actions."""

    def __init__(self, req: ConfirmationRequest, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("PROJECT ULTRON // SAFETY CONFIRMATION")
        self.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setMinimumWidth(420)
        self.setStyleSheet(
            """
            QDialog { background-color: #090A0E; border: 1px solid #E11D48; color: #F1F5F9;
                      font-family: "Cascadia Mono", "Consolas", monospace; }
            QLabel#Title { color: #FF1E42; font-size: 13px; font-weight: bold; letter-spacing: 1.5px; }
            QLabel#Body { color: #E2E8F0; font-size: 12px; }
            """
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel(f"[ ! ] {req.title.upper()} ({req.risk_level} RISK)")
        title.setObjectName("Title")
        layout.addWidget(title)

        body = QLabel(req.message)
        body.setObjectName("Body")
        body.setWordWrap(True)
        layout.addWidget(body)

        btns = QHBoxLayout()
        btns.addStretch()
        deny_btn = QPushButton("DENY")
        deny_btn.setObjectName("SecondaryBtn")
        deny_btn.clicked.connect(self.reject)
        btns.addWidget(deny_btn)

        approve_btn = QPushButton("APPROVE")
        approve_btn.setObjectName("ExecuteBtn")
        approve_btn.clicked.connect(self.accept)
        btns.addWidget(approve_btn)
        layout.addLayout(btns)


class UltronMainWindow(QMainWindow):
    """Main frameless ULTRON command console window."""

    def __init__(self, engine: Optional[UltronAIEngine] = None, enable_voice: Optional[bool] = None) -> None:
        super().__init__()
        self.engine = engine or UltronAIEngine()
        self._drag_pos: Optional[QPoint] = None
        self._active_worker: Optional[CommandWorker] = None
        self._health_worker: Optional[HealthCheckWorker] = None
        self._listen_worker: Optional[VoiceListenWorker] = None
        self._current_plan_has_speak = False

        self.setWindowTitle("PROJECT ULTRON v1.0")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.resize(1180, 760)
        self.setMinimumSize(940, 620)
        self.setStyleSheet(ULTRON_STYLESHEET)

        # Logger -> UI bridge
        self._log_bridge = LogSignalBridge(self)
        self._log_bridge.logReceived.connect(self._on_log_record)

        # Voice TTS engine + UI bridge
        voice_on = self.engine.config.voice_enabled if enable_voice is None else enable_voice
        self._voice_bridge = VoiceSignalBridge(self)
        self._voice_bridge.speakingChanged.connect(self._on_voice_speaking_changed)
        self.voice = UltronVoiceEngine(
            enabled=voice_on,
            rate=self.engine.config.voice_rate,
            volume=self.engine.config.voice_volume,
            on_speaking_changed=lambda active: self._voice_bridge.speakingChanged.emit(active),
        )

        self._build_ui()
        self._wire_logging()
        self._setup_shortcuts()
        self._probe_ai_health()

        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "SUCCESS",
            "PROJECT ULTRON v1.0 initialized. Voice I/O, safety guardrails & Emergency Stop armed.",
        )
        if voice_on:
            QTimer.singleShot(
                450,
                lambda: self.voice.speak("Project Ultron online. Ready for your command."),
            )

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("RootContainer")
        self.setCentralWidget(root)

        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # A. HEADER BAR
        self.header = QFrame()
        self.header.setObjectName("HeaderBar")
        self.header.setFixedHeight(54)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(16, 8, 12, 8)
        header_layout.setSpacing(12)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand_title = QLabel("PROJECT ULTRON")
        brand_title.setObjectName("BrandTitle")
        brand_sub = QLabel("AUTONOMOUS DESKTOP CONTROL // V1.0")
        brand_sub.setObjectName("BrandSub")
        brand_col.addWidget(brand_title)
        brand_col.addWidget(brand_sub)
        header_layout.addLayout(brand_col)

        header_layout.addStretch()

        self.sys_status_badge = QLabel("● SYSTEM: ONLINE")
        self.sys_status_badge.setObjectName("StatusBadge")
        header_layout.addWidget(self.sys_status_badge)

        self.ai_status_badge = QLabel("AI: PROBING...")
        self.ai_status_badge.setObjectName("StatusBadge")
        header_layout.addWidget(self.ai_status_badge)

        self.voice_btn = QPushButton("VOICE: ON" if self.voice.enabled else "VOICE: MUTED")
        self.voice_btn.setObjectName("SecondaryBtn")
        self.voice_btn.setToolTip("Toggle ULTRON spoken voice output")
        self.voice_btn.clicked.connect(self._toggle_voice)
        header_layout.addWidget(self.voice_btn)

        self.lang_combo = QComboBox()
        self.lang_combo.setObjectName("LangSelector")
        self.lang_combo.setToolTip("Select ULTRON speech & recognition language")
        for code, profile in SUPPORTED_LANGUAGES.items():
            self.lang_combo.addItem(profile.label, userData=code)
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)
        header_layout.addWidget(self.lang_combo)

        refresh_ai_btn = QPushButton("↻")
        refresh_ai_btn.setObjectName("WindowBtn")
        refresh_ai_btn.setToolTip("Re-check Ollama / AI connection")
        refresh_ai_btn.clicked.connect(self._probe_ai_health)
        header_layout.addWidget(refresh_ai_btn)

        min_btn = QPushButton("—")
        min_btn.setObjectName("WindowBtn")
        min_btn.clicked.connect(self.showMinimized)
        header_layout.addWidget(min_btn)

        self.max_btn = QPushButton("□")
        self.max_btn.setObjectName("WindowBtn")
        self.max_btn.clicked.connect(self._toggle_maximize)
        header_layout.addWidget(self.max_btn)

        close_btn = QPushButton("✕")
        close_btn.setObjectName("WindowCloseBtn")
        close_btn.clicked.connect(self.close)
        header_layout.addWidget(close_btn)

        main_layout.addWidget(self.header)

        # WORKSPACE BODY
        body_widget = QWidget()
        body_layout = QVBoxLayout(body_widget)
        body_layout.setContentsMargins(14, 12, 14, 8)
        body_layout.setSpacing(12)

        # Middle split: Left (Core + Emergency Stop) | Right (Status + System Logs)
        mid_splitter = QSplitter(Qt.Horizontal)
        mid_splitter.setHandleWidth(6)

        # B + F. CENTRAL AI CORE + EMERGENCY STOP PANEL
        core_panel = QFrame()
        core_panel.setObjectName("MetallicPanel")
        core_layout = QVBoxLayout(core_panel)
        core_layout.setContentsMargins(12, 10, 12, 12)
        core_layout.setSpacing(10)

        core_hdr = QLabel("NEURAL CORE // TELEMETRY MATRIX")
        core_hdr.setObjectName("PanelHeader")
        core_layout.addWidget(core_hdr)

        self.ai_core = AICoreWidget()
        core_layout.addWidget(self.ai_core, stretch=1)

        self.stop_btn = QPushButton("[ ! ] EMERGENCY STOP (ESC)")
        self.stop_btn.setObjectName("EmergencyStopBtn")
        self.stop_btn.setToolTip("Immediately halt all automated actions (Esc or Ctrl+Shift+X)")
        self.stop_btn.clicked.connect(self._trigger_emergency_stop)
        core_layout.addWidget(self.stop_btn)

        mid_splitter.addWidget(core_panel)

        # E + D. RIGHT COLUMN: STATUS PANEL + SYSTEM LOGS
        right_splitter = QSplitter(Qt.Vertical)
        right_splitter.setHandleWidth(6)

        self.status_panel = StatusPanelWidget()
        right_splitter.addWidget(self.status_panel)

        self.logs_widget = SystemLogsWidget()
        right_splitter.addWidget(self.logs_widget)
        right_splitter.setSizes([250, 260])

        mid_splitter.addWidget(right_splitter)
        mid_splitter.setSizes([430, 700])

        body_layout.addWidget(mid_splitter, stretch=1)

        # C. COMMAND TERMINAL
        self.terminal = CommandTerminalWidget()
        self.terminal.commandSubmitted.connect(self._on_command_submitted)
        self.terminal.typingChanged.connect(self._on_typing_changed)
        self.terminal.voiceListenRequested.connect(self._on_mic_requested)
        body_layout.addWidget(self.terminal)

        # Footer with subtle resize grip
        footer_row = QHBoxLayout()
        footer_hint = QLabel("SAFETY: PREDEFINED ACTIONS ONLY • NO ARBITRARY CODE EXECUTION • ESC = EMERGENCY STOP")
        footer_hint.setStyleSheet("color: #525B6C; font-size: 9px; letter-spacing: 1px;")
        footer_row.addWidget(footer_hint)
        footer_row.addStretch()
        footer_row.addWidget(QSizeGrip(self))
        body_layout.addLayout(footer_row)

        main_layout.addWidget(body_widget, stretch=1)

    def _wire_logging(self) -> None:
        setup_logging(
            log_dir=self.engine.config.log_dir,
            level=self.engine.config.log_level,
            ui_callback=lambda ts, lvl, msg: self._log_bridge.logReceived.emit(ts, lvl, msg),
        )

    def _setup_shortcuts(self) -> None:
        esc = QShortcut(QKeySequence("Escape"), self)
        esc.activated.connect(self._trigger_emergency_stop)
        kill = QShortcut(QKeySequence("Ctrl+Shift+X"), self)
        kill.activated.connect(self._trigger_emergency_stop)
        mic = QShortcut(QKeySequence("Ctrl+M"), self)
        mic.activated.connect(self._on_mic_requested)

    def _toggle_voice(self) -> None:
        new_state = not self.voice.enabled
        self.voice.set_enabled(new_state)
        self.voice_btn.setText("VOICE: ON" if new_state else "VOICE: MUTED")
        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "INFO",
            f"ULTRON voice output {'enabled' if new_state else 'muted'}.",
        )
        if new_state:
            self.voice.speak("Voice output enabled.")

    def _on_voice_speaking_changed(self, active: bool) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            return
        if active:
            self.ai_core.set_state("speaking", "VOCAL OUTPUT ACTIVE")
        elif self.ai_core.state() == "speaking":
            self.ai_core.set_state("idle", "CORE STANDBY")

    def _current_language(self) -> str:
        return str(self.lang_combo.currentData() or "auto")

    def _speak_localized(self, text: str, interrupt: bool = False, explicit_lang: Optional[str] = None) -> None:
        lang = resolve_language(explicit_lang) if explicit_lang else self._current_language()
        spoken_text = text
        if lang not in {"auto", "en"} and text.isascii():
            spoken_text = translate_text(text, lang, source_lang="en")
        self.voice.speak(spoken_text, interrupt=interrupt, lang=lang)

    def _on_language_changed(self, _index: int) -> None:
        code = self._current_language()
        self.voice.set_language(code)
        label = SUPPORTED_LANGUAGES.get(code, SUPPORTED_LANGUAGES["en"]).label
        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "INFO",
            f"Voice language set to: {label}",
        )

    def _set_language_code(self, code: str) -> None:
        resolved = resolve_language(code)
        idx = self.lang_combo.findData(resolved)
        if idx >= 0 and idx != self.lang_combo.currentIndex():
            self.lang_combo.blockSignals(True)
            self.lang_combo.setCurrentIndex(idx)
            self.lang_combo.blockSignals(False)
        self.voice.set_language(resolved)

    def _on_mic_requested(self) -> None:
        if (self._active_worker is not None and self._active_worker.isRunning()) or (
            self._listen_worker is not None and self._listen_worker.isRunning()
        ):
            return
        self.voice.stop_speaking()
        self.terminal.set_listening(True)
        self.ai_core.set_state("listening", "LISTENING TO MICROPHONE")
        self.status_panel.set_execution_state("LISTENING")
        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "INFO",
            "Listening to microphone... Speak your command now.",
        )
        self._listen_worker = VoiceListenWorker(language=self._current_language(), parent=self)
        self._listen_worker.transcriptReady.connect(self._on_voice_transcript)
        self._listen_worker.start()

    def _on_voice_transcript(self, ok: bool, text: str) -> None:
        self.terminal.set_listening(False)
        if ok and text:
            self.logs_widget.append_log(
                datetime.now().strftime("%H:%M:%S"),
                "INFO",
                f"Voice recognized: \"{text}\"",
            )
            self._on_command_submitted(text)
        else:
            self.ai_core.set_state("idle", "CORE STANDBY")
            self.status_panel.set_execution_state("IDLE")
            self.logs_widget.append_log(
                datetime.now().strftime("%H:%M:%S"),
                "WARNING",
                text or "No voice input captured.",
            )
            self.voice.speak("I did not catch that. Please try again.")

    def _probe_ai_health(self) -> None:
        if self._health_worker is not None and self._health_worker.isRunning():
            return
        self.ai_status_badge.setText("AI: PROBING...")
        self._health_worker = HealthCheckWorker(self.engine, self)
        self._health_worker.statusReady.connect(self._on_ai_health)
        self._health_worker.start()

    def _on_ai_health(self, status: ProviderStatus) -> None:
        if status.connected:
            self.ai_status_badge.setText(f"AI: {status.provider_name} [{status.active_model}]")
            self.ai_status_badge.setStyleSheet(
                "background-color:#0F1A15; border:1px solid #10B981; border-radius:4px; padding:4px 10px; color:#34D399;"
            )
            self.status_panel.set_ai_status(f"OLLAMA ({status.active_model})", True)
        else:
            self.ai_status_badge.setText("AI: LOCAL PARSER (OLLAMA OFFLINE)")
            self.ai_status_badge.setStyleSheet(
                "background-color:#1A150D; border:1px solid #F59E0B; border-radius:4px; padding:4px 10px; color:#FBBF24;"
            )
            self.status_panel.set_ai_status("LOCAL PARSER FALLBACK", False)
            self.logs_widget.append_log(
                datetime.now().strftime("%H:%M:%S"),
                "WARNING",
                f"AI provider status: {status.detail}",
            )

    def _on_typing_changed(self, is_typing: bool) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            return
        if is_typing:
            self.ai_core.set_state("listening")
            self.status_panel.set_execution_state("LISTENING")
        else:
            self.ai_core.set_state("idle")
            self.status_panel.set_execution_state("IDLE")

    def _on_command_submitted(self, command: str) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            return

        now = datetime.now().strftime("%H:%M:%S")
        self.logs_widget.append_log(now, "EXEC", f"Directive received: {command}")
        self.status_panel.set_current_task(command)
        self.status_panel.set_execution_state("UNDERSTANDING")
        self.ai_core.set_state("processing", "UNDERSTANDING DIRECTIVE")
        self.sys_status_badge.setText("● SYSTEM: ACTIVE")
        self.terminal.set_busy(True)

        worker = CommandWorker(self.engine, command, self)
        self._active_worker = worker
        self.engine.permission_manager.set_confirm_callback(worker.ask_user_sync)

        worker.stateChanged.connect(self._on_worker_state)
        worker.planReady.connect(self._on_plan_ready)
        worker.stepStarted.connect(self._on_step_started)
        worker.stepDone.connect(self._on_step_done)
        worker.stepFailed.connect(self._on_step_failed)
        worker.confirmationNeeded.connect(self._on_confirmation_needed)
        worker.finishedResult.connect(self._on_execution_finished)
        worker.start()

    def _on_worker_state(self, exec_state: str, core_state: str) -> None:
        self.status_panel.set_execution_state(exec_state)
        self.ai_core.set_state(core_state)

    def _on_plan_ready(self, plan: ActionPlan) -> None:
        self._current_plan_has_speak = any(s.action == "speak" for s in plan.steps)
        self.status_panel.load_plan(plan)
        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "PLAN",
            f"Plan ready ({plan.planner_source}): {len(plan.steps)} step(s) — {plan.summary}",
        )

    def _on_step_started(self, index: int, description: str) -> None:
        self.status_panel.update_step_status(index, "running", description)
        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "EXEC",
            f"Step {index}: {description}",
        )

    def _on_step_done(self, index: int, action: str, description: str, output: str, verified: bool) -> None:
        self.status_panel.update_step_status(index, "done", description)
        self.status_panel.increment_completed_actions(1)
        v_tag = " [VERIFIED]" if verified else ""
        if action == "set_language":
            self._set_language_code(output)
            self.logs_widget.append_log(
                datetime.now().strftime("%H:%M:%S"),
                "SUCCESS",
                f"Voice & response language switched to '{output}'.",
            )
        elif action == "speak":
            self.logs_widget.append_log(
                datetime.now().strftime("%H:%M:%S"),
                "ULTRON",
                output,
            )
            self._speak_localized(output)
        else:
            self.logs_widget.append_log(
                datetime.now().strftime("%H:%M:%S"),
                "SUCCESS",
                f"Step {index} complete{v_tag}: {output}",
            )

    def _on_step_failed(self, index: int, description: str, err: str) -> None:
        self.status_panel.update_step_status(index, "failed", description)
        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "ERROR",
            f"Step {index} failed: {err}",
        )

    def _on_confirmation_needed(self, request: ConfirmationRequest) -> None:
        dlg = UltronConfirmDialog(request, self)
        approved = dlg.exec() == QDialog.Accepted
        if self._active_worker is not None:
            self._active_worker.resolve_confirmation(approved)

    def _on_execution_finished(self, result: ExecutionResult) -> None:
        self.terminal.set_busy(False)
        self.sys_status_badge.setText("● SYSTEM: ONLINE")
        now = datetime.now().strftime("%H:%M:%S")

        if result.stopped_by_user:
            self.ai_core.set_state("halted", "EMERGENCY HALTED")
            self.status_panel.set_execution_state("STOPPED")
            self.logs_widget.append_log(now, "CRITICAL", result.message)
        elif result.denied_by_user:
            self.ai_core.set_state("idle", "ACTION DENIED")
            self.status_panel.set_execution_state("IDLE")
            self.logs_widget.append_log(now, "WARNING", result.message)
            self._speak_localized("Action cancelled.")
        elif result.success:
            self.ai_core.set_state("idle", "DIRECTIVE COMPLETE")
            self.status_panel.set_execution_state("COMPLETED")
            self.logs_widget.append_log(now, "SUCCESS", result.message)
            if not self._current_plan_has_speak:
                self._speak_localized("Directive complete.")
        else:
            self.ai_core.set_state("idle", "EXECUTION ERROR")
            self.status_panel.set_execution_state("ERROR")
            self.logs_widget.append_log(now, "ERROR", result.message)
            self._speak_localized("Execution encountered an error.")

    def _trigger_emergency_stop(self) -> None:
        self.voice.stop_speaking()
        self.engine.stop_manager.trigger("Emergency Stop button/shortcut pressed by user")
        self.ai_core.set_state("halted", "EMERGENCY STOP ACTIVE")
        self.status_panel.set_execution_state("STOPPED")
        self.sys_status_badge.setText("● SYSTEM: HALTED")
        self.logs_widget.append_log(
            datetime.now().strftime("%H:%M:%S"),
            "CRITICAL",
            "EMERGENCY STOP ACTIVATED — All pending actions halted.",
        )
        self.voice.speak("Emergency stop activated.", interrupt=True)

    def _on_log_record(self, ts: str, level: str, msg: str) -> None:
        # Avoid echoing duplicate UI-originated messages when level is standard INFO noise
        if level in {"WARNING", "ERROR", "CRITICAL"}:
            self.logs_widget.append_log(ts, level, msg)

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.max_btn.setText("□")
        else:
            self.showMaximized()
            self.max_btn.setText("❐")

    # Drag frameless window by header
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and event.position().y() <= self.header.height():
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton and not self.isMaximized():
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.position().y() <= self.header.height():
            self._toggle_maximize()

    def shutdown_workers(self) -> None:
        """Stop timers, voice engine, and wait briefly for background worker threads to exit cleanly."""
        self.ai_core._timer.stop()
        self.voice.shutdown()
        if self._active_worker is not None and self._active_worker.isRunning():
            self.engine.stop_manager.trigger("Application shutting down")
            self._active_worker.wait(1500)
        if self._listen_worker is not None and self._listen_worker.isRunning():
            self._listen_worker.wait(1500)
        if self._health_worker is not None and self._health_worker.isRunning():
            self._health_worker.wait(2000)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._active_worker is not None and self._active_worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Confirm Exit",
                "ULTRON is currently executing a task. Stop and exit?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return
        self.shutdown_workers()
        event.accept()

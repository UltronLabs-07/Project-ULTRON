"""Thread-safe multilingual Text-to-Speech & Speech Recognition for PROJECT ULTRON."""

from __future__ import annotations

import asyncio
import ctypes
import os
import queue
import tempfile
import threading
import time
import uuid
from typing import Callable, Optional

from utils.languages import get_sr_locale, get_voice_for_text, resolve_language
from utils.logger import get_logger

logger = get_logger("utils.voice")

# Windows SAPI5 Speak flags (offline fallback)
_SVS_FLAGS_ASYNC = 1
_SVS_PURGE_BEFORE_SPEAK = 2


def _mci_send(command: str) -> int:
    """Send a command string to Windows Multimedia Control Interface (winmm)."""
    winmm = ctypes.windll.winmm
    buf = ctypes.create_unicode_buffer(256)
    return int(winmm.mciSendStringW(command, buf, 255, 0))


class UltronVoiceEngine:
    """Dedicated background TTS queue supporting 100+ languages via Edge Neural TTS + offline SAPI5 fallback."""

    def __init__(
        self,
        enabled: bool = True,
        rate: int = 170,
        volume: float = 0.95,
        language: str = "auto",
        on_speaking_changed: Optional[Callable[[bool], None]] = None,
    ) -> None:
        self._enabled = enabled
        self._rate = rate
        self._volume = max(0.0, min(1.0, volume))
        self._language = resolve_language(language)
        self._on_speaking_changed = on_speaking_changed

        self._queue: queue.Queue[Optional[tuple[str, str]]] = queue.Queue()
        self._interrupt_event = threading.Event()
        self._shutdown_requested = threading.Event()
        self._engine_lock = threading.Lock()
        self._sp_voice = None
        self._active_mci_alias: Optional[str] = None

        self._worker = threading.Thread(
            target=self._run_loop,
            name="UltronVoiceWorker",
            daemon=True,
        )
        self._worker.start()

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def language(self) -> str:
        return self._language

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if not self._enabled:
            self.stop_speaking()

    def set_language(self, language: str) -> None:
        self._language = resolve_language(language)

    def set_speaking_callback(self, callback: Optional[Callable[[bool], None]]) -> None:
        self._on_speaking_changed = callback

    def speak(self, text: str, interrupt: bool = False, lang: Optional[str] = None) -> None:
        """Queue `text` to be spoken aloud in `lang` (or current configured language)."""
        clean = " ".join((text or "").split()).strip()
        if not clean or not self._enabled or self._shutdown_requested.is_set():
            return
        if interrupt:
            self.stop_speaking()
        self._interrupt_event.clear()
        target_lang = resolve_language(lang) if lang else self._language
        self._queue.put((clean, target_lang))

    def stop_speaking(self) -> None:
        """Immediately flush queued utterances and halt current speech."""
        self._interrupt_event.set()
        while True:
            try:
                item = self._queue.get_nowait()
                if item is None:
                    self._queue.put(None)
                    break
            except queue.Empty:
                break
        with self._engine_lock:
            if self._active_mci_alias:
                try:
                    _mci_send(f"stop {self._active_mci_alias}")
                    _mci_send(f"close {self._active_mci_alias}")
                except Exception:
                    pass
                self._active_mci_alias = None
            if self._sp_voice is not None:
                try:
                    self._sp_voice.Speak("", _SVS_FLAGS_ASYNC | _SVS_PURGE_BEFORE_SPEAK)
                except Exception:
                    pass
        self._notify_speaking(False)

    def shutdown(self) -> None:
        """Stop current speech and terminate the background voice thread."""
        if self._shutdown_requested.is_set():
            return
        self._shutdown_requested.set()
        self.stop_speaking()
        self._queue.put(None)
        if self._worker.is_alive():
            self._worker.join(timeout=1.5)

    def _notify_speaking(self, active: bool) -> None:
        if self._on_speaking_changed is not None:
            try:
                self._on_speaking_changed(active)
            except Exception:
                pass

    def _init_sapi_voice(self):
        import win32com.client

        sp = win32com.client.Dispatch("SAPI.SpVoice")
        sapi_rate = max(-5, min(5, round((self._rate - 170) / 15)))
        sp.Rate = sapi_rate
        sp.Volume = int(round(self._volume * 100))
        try:
            voices = sp.GetVoices()
            for i in range(voices.Count):
                v = voices.Item(i)
                if "david" in (v.GetDescription() or "").lower():
                    sp.Voice = v
                    break
        except Exception:
            pass
        return sp

    def _speak_neural_edge(self, text: str, lang: str) -> bool:
        """Synthesize with edge-tts and play via Windows MCI. Returns True on success."""
        try:
            import edge_tts
        except ImportError:
            return False

        voice_name = get_voice_for_text(text, lang)
        rate_pct = max(-35, min(50, round(((self._rate - 170) / 170) * 100)))
        rate_str = f"{rate_pct:+d}%"

        tmp_fd, tmp_path = tempfile.mkstemp(prefix="ultron_tts_", suffix=".mp3")
        os.close(tmp_fd)
        alias = f"ultron_{uuid.uuid4().hex[:8]}"

        try:
            async def _synth() -> None:
                comm = edge_tts.Communicate(text=text, voice=voice_name, rate=rate_str)
                await comm.save(tmp_path)

            asyncio.run(_synth())
            if not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
                return False

            if self._interrupt_event.is_set() or self._shutdown_requested.is_set():
                return True

            err = _mci_send(f'open "{tmp_path}" type mpegvideo alias {alias}')
            if err != 0:
                return False

            with self._engine_lock:
                self._active_mci_alias = alias

            vol_level = int(round(self._volume * 1000))
            _mci_send(f"setaudio {alias} volume to {vol_level}")
            _mci_send(f"play {alias}")

            # Wait until playback finishes or interrupted
            status_buf = ctypes.create_unicode_buffer(64)
            winmm = ctypes.windll.winmm
            while not self._shutdown_requested.is_set() and not self._interrupt_event.is_set():
                res = winmm.mciSendStringW(f"status {alias} mode", status_buf, 63, 0)
                if res != 0:
                    break
                mode = status_buf.value.strip().lower()
                if mode in ("stopped", "not ready", ""):
                    break
                time.sleep(0.08)

            return True
        except Exception as exc:
            logger.debug("Edge-TTS failed (%s); falling back to offline SAPI5.", exc)
            return False
        finally:
            with self._engine_lock:
                if self._active_mci_alias == alias:
                    self._active_mci_alias = None
            try:
                _mci_send(f"stop {alias}")
                _mci_send(f"close {alias}")
            except Exception:
                pass
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    def _run_loop(self) -> None:
        com_initialized = False
        try:
            import pythoncom

            pythoncom.CoInitialize()
            com_initialized = True
        except Exception:
            pass

        try:
            sp = self._init_sapi_voice()
            with self._engine_lock:
                self._sp_voice = sp
        except Exception as exc:
            sp = None
            logger.debug("Windows SAPI voice unavailable (%s).", exc)

        try:
            while not self._shutdown_requested.is_set():
                item = self._queue.get()
                if item is None:
                    break
                text, target_lang = item
                if not self._enabled or self._shutdown_requested.is_set():
                    continue
                self._interrupt_event.clear()
                self._notify_speaking(True)
                try:
                    spoken = self._speak_neural_edge(text, target_lang)
                    if not spoken and sp is not None and not self._interrupt_event.is_set():
                        sp.Speak(text, _SVS_FLAGS_ASYNC)
                        while not self._shutdown_requested.is_set() and not self._interrupt_event.is_set():
                            if sp.WaitUntilDone(100):
                                break
                except Exception as exc:
                    logger.debug("TTS utterance error: %s", exc)
                finally:
                    self._notify_speaking(False)
        finally:
            with self._engine_lock:
                if sp is not None:
                    try:
                        sp.Speak("", _SVS_FLAGS_ASYNC | _SVS_PURGE_BEFORE_SPEAK)
                    except Exception:
                        pass
                self._sp_voice = None
            if com_initialized:
                try:
                    import pythoncom

                    pythoncom.CoUninitialize()
                except Exception:
                    pass


class UltronSpeechRecognizer:
    """Microphone speech-to-text helper supporting multiple languages."""

    def __init__(self, timeout: float = 6.0, phrase_time_limit: float = 12.0, language: str = "auto") -> None:
        self._timeout = timeout
        self._phrase_time_limit = phrase_time_limit
        self._language = language

    def listen_once(self, language: Optional[str] = None) -> tuple[bool, str]:
        """Listen from the default microphone and return (success, transcript_or_error)."""
        try:
            import speech_recognition as sr
        except ImportError:
            return False, "SpeechRecognition is not installed."

        locale = get_sr_locale(language or self._language)
        recognizer = sr.Recognizer()
        recognizer.pause_threshold = 0.8
        recognizer.dynamic_energy_threshold = True

        try:
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.4)
                audio = recognizer.listen(
                    source,
                    timeout=self._timeout,
                    phrase_time_limit=self._phrase_time_limit,
                )
        except sr.WaitTimeoutError:
            return False, "No speech detected before timeout."
        except OSError as exc:
            return False, f"Microphone unavailable: {exc}"
        except Exception as exc:
            return False, f"Audio capture error: {exc}"

        try:
            text = recognizer.recognize_google(audio, language=locale)
            return True, text.strip()
        except sr.UnknownValueError:
            return False, "Could not understand audio clearly. Please try again."
        except sr.RequestError as exc:
            return False, f"Speech recognition service unavailable: {exc}"
        except Exception as exc:
            return False, f"Recognition failed: {exc}"

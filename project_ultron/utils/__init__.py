"""Utility package for PROJECT ULTRON."""

from utils.languages import (
    SUPPORTED_LANGUAGES,
    detect_language_from_text,
    get_sr_locale,
    get_voice_for_text,
    resolve_language,
    translate_text,
)
from utils.logger import get_logger, setup_logging
from utils.voice import UltronSpeechRecognizer, UltronVoiceEngine

__all__ = [
    "SUPPORTED_LANGUAGES",
    "UltronSpeechRecognizer",
    "UltronVoiceEngine",
    "detect_language_from_text",
    "get_logger",
    "get_sr_locale",
    "get_voice_for_text",
    "resolve_language",
    "setup_logging",
    "translate_text",
]

"""Multilingual voice, speech-recognition locale, and translation helpers for PROJECT ULTRON."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from utils.logger import get_logger

logger = get_logger("utils.languages")


@dataclass(frozen=True)
class LanguageProfile:
    """Maps a language code to its display label, neural TTS voice, and STT locale."""

    code: str
    label: str
    voice: str
    sr_locale: str
    translator_code: str


SUPPORTED_LANGUAGES: dict[str, LanguageProfile] = {
    "auto": LanguageProfile("auto", "Auto (Detect)", "en-US-ChristopherNeural", "en-US", "auto"),
    "en": LanguageProfile("en", "English", "en-US-ChristopherNeural", "en-US", "en"),
    "hi": LanguageProfile("hi", "Hindi (हिन्दी)", "hi-IN-MadhurNeural", "hi-IN", "hi"),
    "mr": LanguageProfile("mr", "Marathi (मराठी)", "mr-IN-ManoharNeural", "mr-IN", "mr"),
    "es": LanguageProfile("es", "Spanish (Español)", "es-ES-AlvaroNeural", "es-ES", "es"),
    "fr": LanguageProfile("fr", "French (Français)", "fr-FR-HenriNeural", "fr-FR", "fr"),
    "de": LanguageProfile("de", "German (Deutsch)", "de-DE-ConradNeural", "de-DE", "de"),
    "ja": LanguageProfile("ja", "Japanese (日本語)", "ja-JP-KeitaNeural", "ja-JP", "ja"),
    "ko": LanguageProfile("ko", "Korean (한국어)", "ko-KR-InJoonNeural", "ko-KR", "ko"),
    "ar": LanguageProfile("ar", "Arabic (العربية)", "ar-SA-HamedNeural", "ar-SA", "ar"),
    "zh-CN": LanguageProfile("zh-CN", "Chinese (中文)", "zh-CN-YunxiNeural", "zh-CN", "zh-CN"),
    "pt": LanguageProfile("pt", "Portuguese", "pt-BR-AntonioNeural", "pt-BR", "pt"),
    "ru": LanguageProfile("ru", "Russian (Русский)", "ru-RU-DmitryNeural", "ru-RU", "ru"),
    "it": LanguageProfile("it", "Italian (Italiano)", "it-IT-DiegoNeural", "it-IT", "it"),
    "ta": LanguageProfile("ta", "Tamil (தமிழ்)", "ta-IN-ValluvarNeural", "ta-IN", "ta"),
    "te": LanguageProfile("te", "Telugu (తెలుగు)", "te-IN-MohanNeural", "te-IN", "te"),
    "bn": LanguageProfile("bn", "Bengali (বাংলা)", "bn-IN-BashkarNeural", "bn-IN", "bn"),
}

_ALIASES: dict[str, str] = {
    "english": "en",
    "hindi": "hi",
    "marathi": "mr",
    "spanish": "es",
    "espanol": "es",
    "french": "fr",
    "francais": "fr",
    "german": "de",
    "deutsch": "de",
    "japanese": "ja",
    "korean": "ko",
    "arabic": "ar",
    "chinese": "zh-CN",
    "mandarin": "zh-CN",
    "zh": "zh-CN",
    "portuguese": "pt",
    "russian": "ru",
    "italian": "it",
    "tamil": "ta",
    "telugu": "te",
    "bengali": "bn",
    "bangla": "bn",
    "auto": "auto",
}


def resolve_language(lang_or_name: str) -> str:
    """Resolve a language name, alias, or code into a SUPPORTED_LANGUAGES key."""
    raw = (lang_or_name or "").strip()
    if not raw:
        return "auto"
    if raw in SUPPORTED_LANGUAGES:
        return raw
    lower = raw.lower()
    if lower in SUPPORTED_LANGUAGES:
        return lower
    if lower in _ALIASES:
        return _ALIASES[lower]
    short = lower.split("-")[0].split("_")[0]
    if short in SUPPORTED_LANGUAGES:
        return short
    if short in _ALIASES:
        return _ALIASES[short]
    return "en"


def detect_language_from_text(text: str) -> str:
    """Fast Unicode-script detection for choosing an appropriate neural voice."""
    for ch in text:
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F:  # Devanagari (Hindi/Marathi)
            return "hi"
        if 0x0600 <= cp <= 0x06FF:
            return "ar"
        if 0x3040 <= cp <= 0x30FF:
            return "ja"
        if 0xAC00 <= cp <= 0xD7AF:
            return "ko"
        if 0x4E00 <= cp <= 0x9FFF:
            return "zh-CN"
        if 0x0400 <= cp <= 0x04FF:
            return "ru"
        if 0x0B80 <= cp <= 0x0BFF:
            return "ta"
        if 0x0C00 <= cp <= 0x0C7F:
            return "te"
        if 0x0980 <= cp <= 0x09FF:
            return "bn"
    return "en"


def get_voice_for_text(text: str, preferred_lang: str = "auto") -> str:
    """Return the best Edge-TTS neural voice for `text` and `preferred_lang`."""
    code = resolve_language(preferred_lang)
    if code == "auto":
        code = detect_language_from_text(text)
    profile = SUPPORTED_LANGUAGES.get(code, SUPPORTED_LANGUAGES["en"])
    return profile.voice


def get_sr_locale(preferred_lang: str = "auto") -> str:
    """Return SpeechRecognition locale (defaults to en-US when 'auto')."""
    code = resolve_language(preferred_lang)
    if code == "auto":
        return "en-US"
    profile = SUPPORTED_LANGUAGES.get(code, SUPPORTED_LANGUAGES["en"])
    return profile.sr_locale


def translate_text(text: str, target_lang: str, source_lang: str = "auto") -> str:
    """Translate `text` into `target_lang` using GoogleTranslator, falling back cleanly."""
    clean = (text or "").strip()
    if not clean:
        return clean
    code = resolve_language(target_lang)
    if code == "auto":
        return clean
    if source_lang == "auto" and code == "en" and clean.isascii():
        return clean
    try:
        from deep_translator import GoogleTranslator

        target_code = SUPPORTED_LANGUAGES.get(code, LanguageProfile(code, code, "", "", code)).translator_code
        translated = GoogleTranslator(source=source_lang, target=target_code).translate(clean)
        return translated or clean
    except Exception as exc:
        logger.debug("Translation fallback (%s -> %s): %s", source_lang, target_lang, exc)
        return clean


def is_non_english_text(text: str) -> bool:
    """Return True if text contains non-ASCII characters."""
    return any(ord(c) > 127 for c in text)

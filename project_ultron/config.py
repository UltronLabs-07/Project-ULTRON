"""Configuration management for PROJECT ULTRON."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class UltronConfig:
    """Central configuration loaded from environment variables with safe defaults."""

    app_name: str = "PROJECT ULTRON"
    version: str = "1.0.0"
    base_dir: Path = BASE_DIR
    log_dir: Path = field(default_factory=lambda: BASE_DIR / "logs")

    # AI Provider settings
    ai_provider: str = field(
        default_factory=lambda: os.getenv("ULTRON_AI_PROVIDER", "ollama").strip().lower()
    )
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    )
    ollama_model: str = field(
        default_factory=lambda: os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip()
    )
    ollama_timeout: float = field(
        default_factory=lambda: float(os.getenv("OLLAMA_TIMEOUT", "60"))
    )

    # Optional future / cloud provider (not required for v1.0)
    anthropic_api_key: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", "").strip()
    )
    anthropic_model: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest").strip()
    )

    # Execution tuning
    action_delay: float = field(
        default_factory=lambda: max(0.05, float(os.getenv("ULTRON_ACTION_DELAY", "0.25")))
    )
    pyautogui_pause: float = field(
        default_factory=lambda: max(0.02, float(os.getenv("ULTRON_PYAUTOGUI_PAUSE", "0.08")))
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("ULTRON_LOG_LEVEL", "INFO").strip().upper()
    )

    # Voice output (offline Windows SAPI5 via pyttsx3)
    voice_enabled: bool = field(
        default_factory=lambda: os.getenv("ULTRON_VOICE_ENABLED", "true").strip().lower()
        in {"1", "true", "yes", "on"}
    )
    voice_rate: int = field(
        default_factory=lambda: int(os.getenv("ULTRON_VOICE_RATE", "170"))
    )
    voice_volume: float = field(
        default_factory=lambda: max(0.0, min(1.0, float(os.getenv("ULTRON_VOICE_VOLUME", "0.95"))))
    )

    # Preferred lightweight Ollama models (for auto-discovery fallback)
    preferred_ollama_models: tuple[str, ...] = (
        "qwen2.5:3b",
        "qwen2.5:1.5b",
        "llama3.2:3b",
        "llama3.2:1b",
        "phi3:mini",
        "gemma2:2b",
        "mistral:7b",
    )


def get_config() -> UltronConfig:
    """Return a fresh UltronConfig instance and ensure log directory exists."""
    cfg = UltronConfig()
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    return cfg

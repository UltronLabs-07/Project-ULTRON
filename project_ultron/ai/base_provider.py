"""Abstract AI provider interface and optional Anthropic Claude provider."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ProviderStatus:
    """Represents runtime availability of an AI backend."""

    provider_name: str
    connected: bool
    active_model: str
    detail: str


class BaseAIProvider(ABC):
    """Provider-agnostic interface so Ollama, Claude, or other models plug in cleanly."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable provider identifier."""

    @abstractmethod
    def check_health(self) -> ProviderStatus:
        """Check whether the provider is reachable and ready."""

    @abstractmethod
    def generate_plan_json(self, user_command: str, system_prompt: str) -> str:
        """Return raw JSON text describing the action plan for `user_command`."""


class AnthropicProvider(BaseAIProvider):
    """Optional Anthropic Claude API provider (inactive unless configured with an API key)."""

    API_URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-latest", timeout: float = 25.0) -> None:
        self._api_key = api_key.strip()
        self._model = model
        self._timeout = timeout

    @property
    def name(self) -> str:
        return "anthropic"

    def check_health(self) -> ProviderStatus:
        if not self._api_key:
            return ProviderStatus(
                provider_name="Anthropic Claude",
                connected=False,
                active_model=self._model,
                detail="ANTHROPIC_API_KEY not configured (optional)",
            )
        return ProviderStatus(
            provider_name="Anthropic Claude",
            connected=True,
            active_model=self._model,
            detail="API key configured",
        )

    def generate_plan_json(self, user_command: str, system_prompt: str) -> str:
        if not self._api_key:
            raise RuntimeError("Anthropic API key is not configured.")

        payload = {
            "model": self._model,
            "max_tokens": 1024,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_command}],
        }
        req = urllib.request.Request(
            self.API_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise ConnectionError(f"Anthropic request failed: {exc}") from exc

        blocks = body.get("content", [])
        text_parts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
        return "\n".join(text_parts).strip()

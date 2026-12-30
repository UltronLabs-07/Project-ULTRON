"""Local Ollama REST client for zero-cost on-device AI inference."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Optional

from ai.base_provider import BaseAIProvider, ProviderStatus
from utils.logger import get_logger

logger = get_logger("ai.ollama")


class OllamaClient(BaseAIProvider):
    """Communicates with a local Ollama server over HTTP JSON."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "qwen2.5:3b",
        timeout: float = 60.0,
        preferred_models: tuple[str, ...] = (
            "qwen2.5:3b",
            "qwen2.5:1.5b",
            "llama3.2:3b",
            "llama3.2:1b",
            "phi3:mini",
        ),
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._configured_model = model
        self._active_model = model
        self._timeout = timeout
        self._preferred_models = preferred_models
        self._model_confirmed: bool = False  # cache: skip redundant health check if already verified

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def active_model(self) -> str:
        return self._active_model

    def list_models(self) -> list[str]:
        """Return installed model names from Ollama `/api/tags`."""
        req = urllib.request.Request(f"{self._base_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [m.get("name", "") for m in data.get("models", []) if m.get("name")]

    def _select_best_model(self, available: list[str]) -> Optional[str]:
        if not available:
            return None
        if self._configured_model in available:
            return self._configured_model
        # Match by prefix (e.g. llama3.2:latest)
        cfg_base = self._configured_model.split(":")[0]
        for m in available:
            if m.split(":")[0] == cfg_base:
                return m
        for pref in self._preferred_models:
            if pref in available:
                return pref
        return available[0]

    def check_health(self) -> ProviderStatus:
        try:
            models = self.list_models()
        except Exception as exc:
            return ProviderStatus(
                provider_name="Ollama (Local)",
                connected=False,
                active_model=self._configured_model,
                detail=f"Offline ({exc.__class__.__name__}) — using Local Parser fallback",
            )

        chosen = self._select_best_model(models)
        if not chosen:
            return ProviderStatus(
                provider_name="Ollama (Local)",
                connected=False,
                active_model=self._configured_model,
                detail=f"Ollama running, but no models pulled (run: ollama pull {self._configured_model})",
            )

        self._active_model = chosen
        self._model_confirmed = True
        return ProviderStatus(
            provider_name="Ollama (Local)",
            connected=True,
            active_model=chosen,
            detail=f"Connected [{chosen}]",
        )

    def generate_plan_json(self, user_command: str, system_prompt: str) -> str:
        # Skip redundant list_models() round-trip if the model was already confirmed healthy
        if not self._model_confirmed:
            status = self.check_health()
            if not status.connected:
                raise ConnectionError(status.detail)
        else:
            logger.debug("Skipping health re-check — model already confirmed: %s", self._active_model)

        payload = {
            "model": self._active_model,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.15,
                "num_predict": 700,
            },
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_command},
            ],
        }
        req = urllib.request.Request(
            f"{self._base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise ConnectionError(f"Ollama inference failed: {exc}") from exc

        content = body.get("message", {}).get("content", "").strip()
        if not content:
            raise ValueError("Ollama returned an empty response.")
        logger.debug("Ollama raw plan JSON: %s", content)
        return content

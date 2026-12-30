"""Action validation and user-confirmation safeguards for PROJECT ULTRON."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Optional

from utils.logger import get_logger

logger = get_logger("safety.permissions")

# Strict allowlist of predefined action types — never allow arbitrary code/shell execution.
ALLOWED_ACTIONS: frozenset[str] = frozenset(
    {
        "open_app",
        "close_app",
        "switch_window",
        "minimize_window",
        "maximize_window",
        "wait",
        "wait_for_window",
        "type_text",
        "press_key",
        "hotkey",
        "copy",
        "paste",
        "select_all",
        "undo",
        "mouse_move",
        "mouse_click",
        "scroll",
        "open_url",
        "web_search",
        "confirm_action",
        "set_language",
        "speak",
        "report",
    }
)

# Forbidden executable / shell keywords that must never be launched or executed.
FORBIDDEN_APPS: frozenset[str] = frozenset(
    {
        "cmd",
        "cmd.exe",
        "powershell",
        "powershell.exe",
        "pwsh",
        "pwsh.exe",
        "bash",
        "bash.exe",
        "wsl",
        "wsl.exe",
        "wt",
        "wt.exe",
        "windows terminal",
        "terminal",
        "wscript",
        "cscript",
        "mshta",
        "regedit",
        "reg",
        "python",
        "python.exe",
    }
)

_SENSITIVE_INTENT_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "delete_files",
        "Deleting files or folders requires explicit confirmation.",
        re.compile(r"\b(delete|remove|erase|rm|unlink|wipe|trash|recycle)\b.*\b(file|folder|dir|directory|document|desktop|downloads|item)s?\b|\bdelete\s+['\"]?[\w\\/.:-]+", re.IGNORECASE),
    ),
    (
        "overwrite_files",
        "Overwriting existing files requires explicit confirmation.",
        re.compile(r"\b(overwrite|replace)\b.*\b(file|document|config|data)\b", re.IGNORECASE),
    ),
    (
        "send_message",
        "Sending messages or emails externally requires explicit confirmation.",
        re.compile(r"\b(send|post|submit|reply|forward)\b.*\b(message|email|mail|chat|dm|tweet|slack|teams|discord|whatsapp)\b", re.IGNORECASE),
    ),
    (
        "purchase",
        "Financial purchases or checkout actions require explicit confirmation.",
        re.compile(r"\b(buy|purchase|order|checkout|pay|subscribe)\b", re.IGNORECASE),
    ),
]


class SafetyValidationError(ValueError):
    """Raised when an AI-generated action violates the safety allowlist or schema."""


@dataclass(frozen=True)
class ConfirmationRequest:
    """Represents a sensitive operation requiring explicit user approval."""

    category: str
    title: str
    message: str
    risk_level: str = "HIGH"


ConfirmCallback = Callable[[ConfirmationRequest], bool]


class PermissionManager:
    """Manages user confirmations for sensitive actions."""

    def __init__(self, confirm_callback: Optional[ConfirmCallback] = None) -> None:
        self._confirm_callback = confirm_callback

    def set_confirm_callback(self, callback: ConfirmCallback) -> None:
        self._confirm_callback = callback

    def request_confirmation(self, request: ConfirmationRequest) -> bool:
        """Ask the user for confirmation. Defaults to DENY if no handler is attached."""
        logger.warning(
            "Confirmation requested [%s | %s]: %s",
            request.category,
            request.risk_level,
            request.message,
        )
        if self._confirm_callback is None:
            logger.warning("No confirmation handler attached; denying sensitive action by default.")
            return False
        approved = bool(self._confirm_callback(request))
        logger.info("Confirmation result for %s: %s", request.category, "APPROVED" if approved else "DENIED")
        return approved

    def inspect_command_risks(self, raw_command: str) -> list[ConfirmationRequest]:
        """Detect sensitive intents in raw natural-language commands."""
        requests: list[ConfirmationRequest] = []
        for category, desc, pattern in _SENSITIVE_INTENT_PATTERNS:
            if pattern.search(raw_command):
                requests.append(
                    ConfirmationRequest(
                        category=category,
                        title=f"Confirm {category.replace('_', ' ').title()}",
                        message=f"{desc}\n\nCommand: \"{raw_command}\"\n\nDo you want ULTRON to proceed?",
                        risk_level="HIGH",
                    )
                )
        return requests


class SafetyValidator:
    """Validates every structured ActionStep before execution."""

    @staticmethod
    def validate_step(action: str, params: dict[str, Any]) -> None:
        if action not in ALLOWED_ACTIONS:
            raise SafetyValidationError(
                f"Blocked disallowed action '{action}'. Only predefined safe actions are permitted."
            )
        if not isinstance(params, dict):
            raise SafetyValidationError(f"Action '{action}' parameters must be a JSON object.")

        if action == "open_app":
            app = str(params.get("app_name", "")).strip()
            if not app:
                raise SafetyValidationError("open_app requires non-empty 'app_name'.")
            if app.lower() in FORBIDDEN_APPS:
                raise SafetyValidationError(
                    f"Blocked opening restricted shell/interpreter '{app}'."
                )

        elif action == "wait":
            secs = float(params.get("seconds", 0))
            if secs < 0 or secs > 30:
                raise SafetyValidationError("wait 'seconds' must be between 0 and 30.")

        elif action == "type_text":
            if "text" not in params or not isinstance(params["text"], str):
                raise SafetyValidationError("type_text requires string 'text'.")
            if len(params["text"]) > 10000:
                raise SafetyValidationError("type_text payload exceeds 10,000 character safety limit.")

        elif action == "hotkey":
            keys = params.get("keys")
            if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys):
                raise SafetyValidationError("hotkey requires a non-empty list of key strings.")
            # Block dangerous system-level shortcut combinations like Win+R (Run dialog) or Ctrl+Alt+Del
            normalized = {k.strip().lower() for k in keys}
            if {"win", "r"}.issubset(normalized) or {"winleft", "r"}.issubset(normalized):
                raise SafetyValidationError("Blocked Win+R shortcut for terminal/run safety.")

        elif action == "open_url":
            url = str(params.get("url", "")).strip()
            if not url.lower().startswith(("http://", "https://")):
                raise SafetyValidationError("open_url only permits http:// or https:// URLs.")

        elif action == "scroll":
            direction = str(params.get("direction", "down")).lower()
            if direction not in {"up", "down"}:
                raise SafetyValidationError("scroll 'direction' must be 'up' or 'down'.")

        elif action == "speak":
            text = params.get("text")
            if not isinstance(text, str) or not text.strip():
                raise SafetyValidationError("speak requires non-empty string 'text'.")
            if len(text) > 2000:
                raise SafetyValidationError("speak 'text' exceeds 2,000 character limit.")

        elif action == "set_language":
            lang = params.get("language")
            if not isinstance(lang, str) or not lang.strip():
                raise SafetyValidationError("set_language requires non-empty string 'language'.")

    @staticmethod
    def step_confirmation_requirement(action: str, params: dict[str, Any]) -> Optional[ConfirmationRequest]:
        """Return a ConfirmationRequest if executing this step requires user approval."""
        if action == "close_app":
            target = str(params.get("target") or params.get("app_name") or "active window")
            return ConfirmationRequest(
                category="close_app",
                title="Confirm Close Application",
                message=(
                    f"ULTRON is about to close '{target}'.\n"
                    "Any unsaved work in this application could be lost.\n\n"
                    "Proceed with closing?"
                ),
                risk_level="MEDIUM",
            )
        if action == "confirm_action":
            category = str(params.get("action_type", "sensitive_action"))
            desc = str(params.get("description", "Sensitive operation requested."))
            return ConfirmationRequest(
                category=category,
                title=f"Confirm {category.replace('_', ' ').title()}",
                message=desc,
                risk_level="HIGH",
            )
        if action == "hotkey":
            keys = {str(k).strip().lower() for k in params.get("keys", [])}
            if {"alt", "f4"}.issubset(keys):
                return ConfirmationRequest(
                    category="close_app",
                    title="Confirm Close Active Window (Alt+F4)",
                    message=(
                        "ULTRON is about to send Alt+F4 to close the active window.\n"
                        "Any unsaved work could be lost. Proceed?"
                    ),
                    risk_level="MEDIUM",
                )
        return None

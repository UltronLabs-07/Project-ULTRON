"""Tests for ActionPlanner, AI provider fallback, SafetyValidator, and PermissionManager."""

import pytest

from ai.base_provider import BaseAIProvider, ProviderStatus
from ai.planner import ActionPlanner
from safety.permissions import (
    ConfirmationRequest,
    PermissionManager,
    SafetyValidationError,
    SafetyValidator,
)


class _BrokenProvider(BaseAIProvider):
    @property
    def name(self) -> str:
        return "broken_mock"

    def check_health(self) -> ProviderStatus:
        return ProviderStatus("Broken", False, "none", "offline")

    def generate_plan_json(self, user_command: str, system_prompt: str) -> str:
        raise ConnectionError("Simulated offline provider")


class _UnsafeProvider(BaseAIProvider):
    @property
    def name(self) -> str:
        return "unsafe_mock"

    def check_health(self) -> ProviderStatus:
        return ProviderStatus("Unsafe", True, "mock", "online")

    def generate_plan_json(self, user_command: str, system_prompt: str) -> str:
        return '{"understanding": {}, "steps": [{"action": "exec_python", "params": {"code": "print(1)"}}]}'


class _ValidOllamaLikeProvider(BaseAIProvider):
    @property
    def name(self) -> str:
        return "ollama"

    def check_health(self) -> ProviderStatus:
        return ProviderStatus("Ollama (Local)", True, "llama3.2:3b", "Connected")

    def generate_plan_json(self, user_command: str, system_prompt: str) -> str:
        return (
            '```json\n'
            '{"understanding": {"intent": "write_note", "summary": "Open Notepad and write", "multi_step": true}, '
            '"steps": ['
            '{"action": "open_app", "params": {"app_name": "notepad"}, "description": "Open Notepad"},'
            '{"action": "wait", "params": {"seconds": 0.5}, "description": "Wait"},'
            '{"action": "type_text", "params": {"text": "Hello from Ollama"}, "description": "Type text"}'
            '], "summary": "Opened Notepad and typed message."}\n'
            '```'
        )


def test_planner_accepts_valid_fenced_json_from_ai_provider():
    planner = ActionPlanner(provider=_ValidOllamaLikeProvider())
    plan = planner.create_plan("Open Notepad and write Hello from Ollama")
    assert plan.planner_source == "ollama"
    assert [s.action for s in plan.steps] == ["open_app", "wait", "type_text"]
    assert plan.steps[2].params["text"] == "Hello from Ollama"


def test_planner_falls_back_when_provider_offline():
    planner = ActionPlanner(provider=_BrokenProvider())
    plan = planner.create_plan("Open Chrome")
    assert plan.planner_source == "local_parser"
    assert plan.steps[0].action == "open_app"
    assert plan.steps[0].params["app_name"] == "chrome"


def test_planner_blocks_disallowed_actions_from_ai():
    planner = ActionPlanner(provider=_UnsafeProvider())
    with pytest.raises(ValueError, match="unknown action"):
        planner.create_plan("Run arbitrary code")


def test_safety_validator_blocks_shells_and_win_r():
    with pytest.raises(SafetyValidationError):
        SafetyValidator.validate_step("open_app", {"app_name": "powershell"})
    with pytest.raises(SafetyValidationError):
        SafetyValidator.validate_step("open_app", {"app_name": "cmd.exe"})
    with pytest.raises(SafetyValidationError):
        SafetyValidator.validate_step("hotkey", {"keys": ["win", "r"]})
    with pytest.raises(SafetyValidationError):
        SafetyValidator.validate_step("open_url", {"url": "file:///C:/Windows/System32"})


def test_permission_manager_denies_without_callback_and_detects_risks():
    pm = PermissionManager()
    req = ConfirmationRequest("delete_files", "Delete", "Delete test.txt?")
    assert pm.request_confirmation(req) is False

    risks = pm.inspect_command_risks("Delete file report.docx and buy a laptop")
    categories = {r.category for r in risks}
    assert "delete_files" in categories
    assert "purchase" in categories

"""Unified AI engine facade connecting provider status, planning, safety, and execution."""

from __future__ import annotations

from typing import Callable, Optional

from ai.base_provider import AnthropicProvider, BaseAIProvider, ProviderStatus
from ai.command_parser import LocalCommandParser
from ai.executor import ActionExecutor, ExecutionResult
from ai.ollama_client import OllamaClient
from ai.planner import ActionPlan, ActionPlanner, ActionStep
from config import UltronConfig, get_config
from safety.emergency_stop import EmergencyStopManager
from safety.permissions import PermissionManager
from utils.logger import get_logger

logger = get_logger("ai.engine")


class UltronAIEngine:
    """High-level coordinator for ULTRON's command understanding, planning, and execution."""

    def __init__(
        self,
        config: Optional[UltronConfig] = None,
        stop_manager: Optional[EmergencyStopManager] = None,
        permission_manager: Optional[PermissionManager] = None,
    ) -> None:
        self.config = config or get_config()
        self.stop_manager = stop_manager or EmergencyStopManager()
        self.permission_manager = permission_manager or PermissionManager()

        self.provider: BaseAIProvider = self._build_provider()
        self.planner = ActionPlanner(provider=self.provider, fallback_parser=LocalCommandParser())
        self.executor = ActionExecutor(
            stop_manager=self.stop_manager,
            permission_manager=self.permission_manager,
            action_delay=self.config.action_delay,
        )

    def _build_provider(self) -> BaseAIProvider:
        if self.config.ai_provider == "anthropic" and self.config.anthropic_api_key:
            return AnthropicProvider(
                api_key=self.config.anthropic_api_key,
                model=self.config.anthropic_model,
            )
        return OllamaClient(
            base_url=self.config.ollama_base_url,
            model=self.config.ollama_model,
            timeout=self.config.ollama_timeout,
            preferred_models=self.config.preferred_ollama_models,
        )

    def get_provider_status(self) -> ProviderStatus:
        """Probe current AI backend availability."""
        return self.provider.check_health()

    def plan_command(self, command: str) -> ActionPlan:
        """Understand and plan a user command without executing it yet."""
        self.stop_manager.check_or_raise()
        logger.info("Understanding & planning command: %s", command)
        plan = self.planner.create_plan(command)
        logger.info(
            "Generated %d step(s) via %s: %s",
            len(plan.steps),
            plan.planner_source,
            plan.summary,
        )
        return plan

    def execute_plan(
        self,
        plan: ActionPlan,
        on_step_start: Optional[Callable[[ActionStep], None]] = None,
        on_step_done: Optional[Callable[[ActionStep], None]] = None,
        on_step_fail: Optional[Callable[[ActionStep, str], None]] = None,
    ) -> ExecutionResult:
        """Execute a validated ActionPlan sequentially."""
        return self.executor.execute_plan(
            plan=plan,
            on_step_start=on_step_start,
            on_step_done=on_step_done,
            on_step_fail=on_step_fail,
        )

    def process_command(
        self,
        command: str,
        on_plan_ready: Optional[Callable[[ActionPlan], None]] = None,
        on_step_start: Optional[Callable[[ActionStep], None]] = None,
        on_step_done: Optional[Callable[[ActionStep], None]] = None,
        on_step_fail: Optional[Callable[[ActionStep, str], None]] = None,
    ) -> ExecutionResult:
        """Full pipeline: reset stop flag -> understand/plan -> execute -> report."""
        self.stop_manager.reset()
        plan = self.plan_command(command)
        if on_plan_ready:
            on_plan_ready(plan)
        return self.execute_plan(
            plan=plan,
            on_step_start=on_step_start,
            on_step_done=on_step_done,
            on_step_fail=on_step_fail,
        )

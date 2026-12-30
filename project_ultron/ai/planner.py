"""AI command understanding, structured action-plan generation, and validation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from ai.base_provider import BaseAIProvider
from ai.command_parser import LocalCommandParser
from safety.permissions import ALLOWED_ACTIONS, SafetyValidator
from utils.logger import get_logger

logger = get_logger("ai.planner")

SYSTEM_PROMPT = """You are PROJECT ULTRON, a safe Windows desktop AI assistant.
Convert the user's natural-language command into a structured JSON action plan using ONLY the allowed predefined actions.

Allowed actions and exact params:
1. open_app: {"app_name": "<app>", "wait_seconds": 6.0}
2. close_app: {"target": "<window title or app>"}
3. switch_window: {"title": "<window title substring>"}
4. minimize_window: {"title": "<optional window title>"}
5. maximize_window: {"title": "<optional window title>"}
6. wait: {"seconds": <0.1 to 15.0>}
7. wait_for_window: {"title": "<window title substring>", "timeout": 8.0}
8. type_text: {"text": "<exact text to type>", "press_enter": false}
9. press_key: {"key": "<key name>", "presses": 1}
10. hotkey: {"keys": ["ctrl", "s"]}
11. copy: {}
12. paste: {}
13. select_all: {}
14. undo: {}
15. mouse_move: {"x": 500, "y": 500}
16. mouse_click: {"button": "left", "x": null, "y": null}
17. scroll: {"direction": "down", "amount": 500}
18. open_url: {"url": "https://...", "browser": "chrome"}
19. web_search: {"query": "<search query>", "browser": "chrome", "engine": "google"}
20. confirm_action: {"action_type": "delete_files|overwrite_files|send_message|purchase", "description": "<why>"}
21. set_language: {"language": "<language name or code, e.g. en, hi, mr, es, fr, de, ja>"}
22. speak: {"text": "<spoken reply to the user in Ultron's composed persona>", "lang": "<optional BCP-47 code>"}
23. report: {"message": "<message to user>"}

Rules:
- NEVER invent actions outside the list above.
- NEVER generate Python code, PowerShell, or shell commands.
- You are multilingual: respond in the SAME language the user used (or the language they asked you to speak in) inside `speak`.
- If the user is chatting, greeting you, or asking a question, respond with a `speak` step.
- When asked to write content (e.g. a paragraph about space), generate the full text directly inside `type_text.params.text`.
- For Calculator math (e.g. 245 x 67), open_app("calculator"), wait(0.6), type_text({"text": "245*67", "press_enter": true, "method": "type"}).
- Always insert a short wait (0.5s) after opening an app before typing into it.
- Respond ONLY with valid JSON matching:
{
  "understanding": {"intent": "<short intent>", "summary": "<what user wants>", "multi_step": true},
  "steps": [{"action": "<allowed_action>", "params": {...}, "description": "<human step description>"}],
  "summary": "<short final summary>"
}
"""


@dataclass
class ActionStep:
    """Single validated step inside an ActionPlan."""

    index: int
    action: str
    params: dict[str, Any]
    description: str
    status: str = "pending"  # pending | running | done | failed | skipped
    verified: bool = False
    output: str = ""


@dataclass
class ActionPlan:
    """Complete structured plan produced from a user command."""

    raw_command: str
    understanding: dict[str, Any]
    steps: list[ActionStep] = field(default_factory=list)
    summary: str = ""
    planner_source: str = "local_parser"


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract JSON payload cleanly even if wrapped in markdown fences."""
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("AI plan must be a JSON object.")
    return data


class ActionPlanner:
    """Understands commands, builds structured action plans, and validates safety."""

    def __init__(
        self,
        provider: Optional[BaseAIProvider] = None,
        fallback_parser: Optional[LocalCommandParser] = None,
    ) -> None:
        self._provider = provider
        self._fallback = fallback_parser or LocalCommandParser()

    def set_provider(self, provider: Optional[BaseAIProvider]) -> None:
        self._provider = provider

    def create_plan(self, user_command: str) -> ActionPlan:
        """Understand the command, generate a structured plan, and validate all steps."""
        planner_source = "local_parser"
        raw_plan: Optional[dict[str, Any]] = None

        if self._provider is not None:
            try:
                raw_json = self._provider.generate_plan_json(user_command, SYSTEM_PROMPT)
                candidate = _extract_json_object(raw_json)
                if isinstance(candidate.get("steps"), list) and candidate["steps"]:
                    raw_plan = candidate
                    planner_source = self._provider.name
            except Exception as exc:
                logger.info("AI provider '%s' unavailable/unusable (%s); falling back to Local Parser.", self._provider.name, exc)

        if raw_plan is None:
            raw_plan = self._fallback.parse(user_command)
            planner_source = "local_parser"

        steps: list[ActionStep] = []
        for idx, raw_step in enumerate(raw_plan.get("steps", []), start=1):
            action = str(raw_step.get("action", "")).strip()
            params = raw_step.get("params") if isinstance(raw_step.get("params"), dict) else {}
            desc = str(raw_step.get("description") or f"Execute {action}")

            # Strict allowlist validation — blocks any hallucinated/unsafe action
            if action not in ALLOWED_ACTIONS:
                raise ValueError(f"Planner blocked unknown action '{action}'.")
            SafetyValidator.validate_step(action, params)

            steps.append(
                ActionStep(
                    index=idx,
                    action=action,
                    params=params,
                    description=desc,
                )
            )

        understanding = raw_plan.get("understanding")
        if not isinstance(understanding, dict):
            understanding = {"intent": "desktop_task", "summary": user_command, "multi_step": len(steps) > 1}

        return ActionPlan(
            raw_command=user_command,
            understanding=understanding,
            steps=steps,
            summary=str(raw_plan.get("summary") or f"Plan with {len(steps)} step(s)"),
            planner_source=planner_source,
        )

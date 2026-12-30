"""Sequential, verified action executor with emergency stop and safety gates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from ai.planner import ActionPlan, ActionStep
from computer import applications, browser, keyboard, mouse, windows
from safety.emergency_stop import EmergencyStopException, EmergencyStopManager
from safety.permissions import PermissionManager, SafetyValidator
from utils.logger import get_logger

logger = get_logger("ai.executor")


@dataclass
class ExecutionResult:
    """Final outcome of running an ActionPlan."""

    success: bool
    completed_steps: int
    total_steps: int
    stopped_by_user: bool = False
    denied_by_user: bool = False
    message: str = ""


class ActionExecutor:
    """Executes validated ActionPlan steps one by one with verification and safety checks."""

    def __init__(
        self,
        stop_manager: EmergencyStopManager,
        permission_manager: PermissionManager,
        action_delay: float = 0.2,
    ) -> None:
        self._stop = stop_manager
        self._permissions = permission_manager
        self._action_delay = action_delay

    def execute_plan(
        self,
        plan: ActionPlan,
        on_step_start: Optional[Callable[[ActionStep], None]] = None,
        on_step_done: Optional[Callable[[ActionStep], None]] = None,
        on_step_fail: Optional[Callable[[ActionStep, str], None]] = None,
    ) -> ExecutionResult:
        """Execute every step in `plan` sequentially, checking safety & stop at each step."""
        completed = 0
        total = len(plan.steps)

        # Command-level sensitive intent inspection (delete/overwrite/send/purchase)
        risks = self._permissions.inspect_command_risks(plan.raw_command)
        for req in risks:
            self._stop.check_or_raise()
            if not self._permissions.request_confirmation(req):
                return ExecutionResult(
                    success=False,
                    completed_steps=0,
                    total_steps=total,
                    denied_by_user=True,
                    message=f"Action cancelled: user denied confirmation for {req.category}.",
                )

        for step in plan.steps:
            try:
                self._stop.check_or_raise()
                SafetyValidator.validate_step(step.action, step.params)

                # Step-level confirmation check (e.g. closing an app, Alt+F4, confirm_action)
                confirm_req = SafetyValidator.step_confirmation_requirement(step.action, step.params)
                if confirm_req is not None:
                    # Skip duplicate confirmation if command-level already approved same category
                    already_approved = any(r.category == confirm_req.category for r in risks)
                    if not already_approved and not self._permissions.request_confirmation(confirm_req):
                        step.status = "skipped"
                        step.output = "Denied by user"
                        return ExecutionResult(
                            success=False,
                            completed_steps=completed,
                            total_steps=total,
                            denied_by_user=True,
                            message=f"Cancelled at step {step.index}: {confirm_req.title} denied.",
                        )

                step.status = "running"
                if on_step_start:
                    on_step_start(step)

                output, verified = self._dispatch_and_verify(step)
                step.status = "done"
                step.output = output
                step.verified = verified
                completed += 1

                if on_step_done:
                    on_step_done(step)

                if step.index < total and step.action != "wait":
                    self._stop.interruptible_sleep(self._action_delay)

            except EmergencyStopException as exc:
                step.status = "failed"
                step.output = str(exc)
                if on_step_fail:
                    on_step_fail(step, str(exc))
                return ExecutionResult(
                    success=False,
                    completed_steps=completed,
                    total_steps=total,
                    stopped_by_user=True,
                    message=f"EMERGENCY STOP: halted during step {step.index}/{total} ({step.description}).",
                )
            except Exception as exc:
                step.status = "failed"
                step.output = str(exc)
                logger.error("Step %d (%s) failed: %s", step.index, step.action, exc)
                if on_step_fail:
                    on_step_fail(step, str(exc))
                return ExecutionResult(
                    success=False,
                    completed_steps=completed,
                    total_steps=total,
                    message=f"Step {step.index} failed: {exc}",
                )

        return ExecutionResult(
            success=True,
            completed_steps=completed,
            total_steps=total,
            message=f"Completed {completed}/{total} action(s) successfully.",
        )

    def _dispatch_and_verify(self, step: ActionStep) -> tuple[str, bool]:
        """Dispatch a single validated step to the computer-control engine and verify."""
        a = step.action
        p = step.params

        if a == "open_app":
            res = applications.open_application(
                app_name=str(p["app_name"]),
                wait_seconds=float(p.get("wait_seconds", 6.0)),
                stop_manager=self._stop,
            )
            verified = bool(res.get("verified"))
            title = res.get("window_title") or res.get("app")
            return f"Opened {res['app']} (window: '{title}', verified={verified})", verified

        if a == "close_app":
            target = str(p.get("target") or p.get("app_name") or "")
            closed_title = applications.close_application(target) if target else windows.close_window(None)
            return f"Closed window '{closed_title}'", True

        if a == "switch_window":
            info = windows.switch_to_window(str(p["title"]))
            active = windows.get_active_window_title()
            verified = str(p["title"]).lower() in active.lower()
            return f"Switched to '{info['title']}' (active='{active}')", verified

        if a == "minimize_window":
            title = windows.minimize_window(p.get("title") or None)
            return f"Minimized '{title}'", True

        if a == "maximize_window":
            title = windows.maximize_window(p.get("title") or None)
            return f"Maximized '{title}'", True

        if a == "wait":
            secs = float(p.get("seconds", 0.5))
            self._stop.interruptible_sleep(secs)
            return f"Waited {secs:.2f}s", True

        if a == "wait_for_window":
            title = windows.wait_for_window(
                str(p["title"]),
                timeout=float(p.get("timeout", 8.0)),
                stop_manager=self._stop,
            )
            if not title:
                raise TimeoutError(f"Window matching '{p['title']}' did not appear in time.")
            return f"Verified window '{title}'", True

        if a == "type_text":
            keyboard.type_text(
                text=str(p["text"]),
                interval=float(p.get("interval", 0.02)),
                press_enter=bool(p.get("press_enter", False)),
                method=str(p.get("method", "auto")),
            )
            return f"Typed {len(str(p['text']))} character(s)", True

        if a == "press_key":
            keyboard.press_key(str(p["key"]), presses=int(p.get("presses", 1)))
            return f"Pressed '{p['key']}'", True

        if a == "hotkey":
            keys = [str(k) for k in p["keys"]]
            keyboard.hotkey(keys)
            return f"Executed hotkey {'+'.join(keys)}", True

        if a == "copy":
            keyboard.copy()
            return "Copied selection (Ctrl+C)", True

        if a == "paste":
            keyboard.paste()
            return "Pasted clipboard (Ctrl+V)", True

        if a == "select_all":
            keyboard.select_all()
            return "Selected all (Ctrl+A)", True

        if a == "undo":
            keyboard.undo()
            return "Undid last action (Ctrl+Z)", True

        if a == "mouse_move":
            tx, ty = mouse.move_cursor(int(p["x"]), int(p["y"]))
            cx, cy = mouse.get_position()
            verified = abs(cx - tx) <= 5 and abs(cy - ty) <= 5
            return f"Cursor at ({cx}, {cy})", verified

        if a == "mouse_click":
            btn = str(p.get("button", "left")).lower()
            x = p.get("x")
            y = p.get("y")
            if btn == "double":
                pos = mouse.double_click(x, y)
            elif btn == "right":
                pos = mouse.right_click(x, y)
            else:
                pos = mouse.left_click(x, y)
            return f"{btn.capitalize()} click at {pos}", True

        if a == "scroll":
            signed = mouse.scroll(
                amount=int(p.get("amount", 500)),
                direction=str(p.get("direction", "down")),
            )
            return f"Scrolled ({signed})", True

        if a == "open_url":
            res = browser.open_url(
                url=str(p["url"]),
                browser=str(p.get("browser", "chrome")),
                stop_manager=self._stop,
            )
            return f"Navigated '{res['browser_window']}' to {res['url']}", True

        if a == "web_search":
            res = browser.search_web(
                query=str(p["query"]),
                browser=str(p.get("browser", "chrome")),
                engine=str(p.get("engine", "google")),
                stop_manager=self._stop,
            )
            return f"Searched {res['engine']} for '{res['query']}' in '{res['browser_window']}'", True

        if a == "confirm_action":
            return f"Confirmed {p.get('action_type', 'action')}", True

        if a == "set_language":
            return str(p.get("language", "auto")).strip(), True

        if a == "speak":
            text = str(p.get("text", "")).strip()
            return text, True

        if a == "report":
            return str(p.get("message", "Done.")), True

        raise ValueError(f"Unhandled action '{a}'")

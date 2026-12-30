"""Tests for ActionExecutor, EmergencyStopManager, and confirmation gates."""

from ai.executor import ActionExecutor
from ai.planner import ActionPlan, ActionStep
from safety.emergency_stop import EmergencyStopManager
from safety.permissions import PermissionManager


def test_executor_halts_immediately_on_emergency_stop():
    stop_mgr = EmergencyStopManager()
    perm_mgr = PermissionManager(lambda _req: True)
    executor = ActionExecutor(stop_manager=stop_mgr, permission_manager=perm_mgr, action_delay=0.01)

    plan = ActionPlan(
        raw_command="wait twice",
        understanding={},
        steps=[
            ActionStep(1, "wait", {"seconds": 0.1}, "First wait"),
            ActionStep(2, "wait", {"seconds": 5.0}, "Long wait"),
        ],
    )

    def on_start(step: ActionStep) -> None:
        if step.index == 2:
            stop_mgr.trigger("Test emergency stop")

    result = executor.execute_plan(plan, on_step_start=on_start)
    assert result.success is False
    assert result.stopped_by_user is True
    assert result.completed_steps == 1


def test_executor_blocks_close_app_when_user_denies():
    stop_mgr = EmergencyStopManager()
    perm_mgr = PermissionManager(lambda _req: False)
    executor = ActionExecutor(stop_manager=stop_mgr, permission_manager=perm_mgr, action_delay=0.01)

    plan = ActionPlan(
        raw_command="Close Notepad",
        understanding={},
        steps=[ActionStep(1, "close_app", {"target": "Notepad"}, "Close Notepad")],
    )
    result = executor.execute_plan(plan)
    assert result.success is False
    assert result.denied_by_user is True
    assert result.completed_steps == 0


def test_executor_runs_report_step_cleanly():
    stop_mgr = EmergencyStopManager()
    perm_mgr = PermissionManager(lambda _req: True)
    executor = ActionExecutor(stop_manager=stop_mgr, permission_manager=perm_mgr, action_delay=0.01)

    plan = ActionPlan(
        raw_command="status",
        understanding={},
        steps=[ActionStep(1, "report", {"message": "ULTRON ready."}, "Report status")],
    )
    result = executor.execute_plan(plan)
    assert result.success is True
    assert result.completed_steps == 1
    assert plan.steps[0].verified is True

"""Tests for computer-control modules (application resolution, windows listing, mouse bounds)."""

import pytest

from computer import applications, mouse, windows
from safety.permissions import SafetyValidationError


def test_resolve_builtin_windows_apps():
    notepad = applications.resolve_application("notepad")
    assert notepad.canonical_name == "notepad"
    assert "notepad" in notepad.executable.lower()

    calc = applications.resolve_application("Calculator")
    assert calc.canonical_name == "calculator"
    assert "calc" in calc.executable.lower()


def test_resolve_blocks_shells():
    with pytest.raises(SafetyValidationError):
        applications.resolve_application("powershell")
    with pytest.raises(SafetyValidationError):
        applications.resolve_application("cmd")


def test_mouse_coordinate_clamping_and_position():
    x, y = mouse.get_position()
    assert isinstance(x, int) and isinstance(y, int)
    cx, cy = mouse._validate_coordinates(-50, 999999)
    assert cx == 0
    assert cy > 0


def test_list_windows_returns_list():
    wins = windows.list_windows()
    assert isinstance(wins, list)
    for w in wins[:5]:
        assert "title" in w and "hwnd" in w

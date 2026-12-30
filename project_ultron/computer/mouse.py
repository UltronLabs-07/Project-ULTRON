"""Mouse control primitives using PyAutoGUI with screen-bounds validation."""

from __future__ import annotations

from typing import Optional

import pyautogui

from utils.logger import get_logger

logger = get_logger("computer.mouse")

pyautogui.FAILSAFE = True


def _validate_coordinates(x: int, y: int) -> tuple[int, int]:
    width, height = pyautogui.size()
    clamped_x = max(0, min(int(x), width - 1))
    clamped_y = max(0, min(int(y), height - 1))
    return clamped_x, clamped_y


def get_position() -> tuple[int, int]:
    """Return current cursor coordinates (x, y)."""
    pos = pyautogui.position()
    return int(pos.x), int(pos.y)


def move_cursor(x: int, y: int, duration: float = 0.25) -> tuple[int, int]:
    """Move cursor smoothly to (x, y) within screen bounds."""
    tx, ty = _validate_coordinates(x, y)
    pyautogui.moveTo(tx, ty, duration=max(0.0, float(duration)))
    logger.info("Moved cursor to (%d, %d)", tx, ty)
    return tx, ty


def left_click(x: Optional[int] = None, y: Optional[int] = None) -> tuple[int, int]:
    """Perform a left mouse click at (x, y) or current cursor position."""
    if x is not None and y is not None:
        tx, ty = _validate_coordinates(x, y)
        pyautogui.click(tx, ty, button="left")
    else:
        pyautogui.click(button="left")
        tx, ty = get_position()
    logger.info("Left-clicked at (%d, %d)", tx, ty)
    return tx, ty


def double_click(x: Optional[int] = None, y: Optional[int] = None) -> tuple[int, int]:
    """Perform a double left click at (x, y) or current cursor position."""
    if x is not None and y is not None:
        tx, ty = _validate_coordinates(x, y)
        pyautogui.doubleClick(tx, ty)
    else:
        pyautogui.doubleClick()
        tx, ty = get_position()
    logger.info("Double-clicked at (%d, %d)", tx, ty)
    return tx, ty


def right_click(x: Optional[int] = None, y: Optional[int] = None) -> tuple[int, int]:
    """Perform a right mouse click at (x, y) or current cursor position."""
    if x is not None and y is not None:
        tx, ty = _validate_coordinates(x, y)
        pyautogui.rightClick(tx, ty)
    else:
        pyautogui.rightClick()
        tx, ty = get_position()
    logger.info("Right-clicked at (%d, %d)", tx, ty)
    return tx, ty


def scroll(amount: int = 500, direction: str = "down") -> int:
    """Scroll vertically. Positive amount with 'up' scrolls up; 'down' scrolls down."""
    clicks = abs(int(amount))
    # PyAutoGUI on Windows uses ~120 units per wheel notch; accept either notches or pixels cleanly.
    if clicks < 25:
        clicks *= 120
    signed = clicks if direction.lower() == "up" else -clicks
    pyautogui.scroll(signed)
    logger.info("Scrolled %s (%d)", direction.lower(), signed)
    return signed

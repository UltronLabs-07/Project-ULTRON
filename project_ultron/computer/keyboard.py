"""Keyboard control primitives using PyAutoGUI and Pyperclip."""

from __future__ import annotations

import time
from typing import Iterable

import pyautogui
import pyperclip

from utils.logger import get_logger

logger = get_logger("computer.keyboard")

pyautogui.FAILSAFE = True

KEY_ALIASES: dict[str, str] = {
    "control": "ctrl",
    "return": "enter",
    "escape": "esc",
    "del": "delete",
    "windows": "win",
    "super": "win",
    "spacebar": "space",
    "pgup": "pageup",
    "pgdn": "pagedown",
}


def normalize_key(key: str) -> str:
    k = key.strip().lower()
    return KEY_ALIASES.get(k, k)


def type_text(
    text: str,
    interval: float = 0.02,
    press_enter: bool = False,
    method: str = "auto",
) -> None:
    """Type text into the focused window.

    Uses clipboard paste for multiline, unicode, or long text when method='auto'
    for speed and reliability on Windows, and direct keystroke typing for short ASCII.
    """
    if not text:
        if press_enter:
            press_key("enter")
        return

    use_paste = False
    if method == "paste":
        use_paste = True
    elif method == "auto":
        is_ascii = text.isascii()
        has_newlines = "\n" in text or "\r" in text
        if (not is_ascii) or has_newlines or len(text) > 60:
            use_paste = True

    if use_paste:
        try:
            previous_clipboard = pyperclip.paste()
        except Exception:
            previous_clipboard = None

        pyperclip.copy(text)
        time.sleep(0.05)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.08)

        if previous_clipboard is not None:
            try:
                pyperclip.copy(previous_clipboard)
            except Exception:
                pass
        logger.info("Pasted %d characters via clipboard", len(text))
    else:
        pyautogui.write(text, interval=max(0.0, float(interval)))
        logger.info("Typed %d characters via keyboard", len(text))

    if press_enter:
        time.sleep(0.05)
        pyautogui.press("enter")


def press_key(key: str, presses: int = 1) -> None:
    """Press an individual key N times."""
    normalized = normalize_key(key)
    count = max(1, min(int(presses), 50))
    if normalized not in pyautogui.KEYBOARD_KEYS:
        raise ValueError(f"Unsupported key name: '{key}'")
    pyautogui.press(normalized, presses=count)
    logger.info("Pressed key '%s' x%d", normalized, count)


def hotkey(keys: Iterable[str]) -> None:
    """Press a keyboard shortcut combination, e.g. ['ctrl', 's']."""
    normalized = [normalize_key(k) for k in keys if str(k).strip()]
    if not normalized:
        raise ValueError("hotkey requires at least one key")
    for k in normalized:
        if k not in pyautogui.KEYBOARD_KEYS:
            raise ValueError(f"Unsupported key in hotkey: '{k}'")
    pyautogui.hotkey(*normalized)
    logger.info("Executed hotkey: %s", "+".join(normalized))


def copy() -> None:
    hotkey(["ctrl", "c"])


def paste() -> None:
    hotkey(["ctrl", "v"])


def select_all() -> None:
    hotkey(["ctrl", "a"])


def undo() -> None:
    hotkey(["ctrl", "z"])

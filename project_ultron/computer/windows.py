"""Windows management using PyGetWindow and Win32 user32 helpers."""

from __future__ import annotations

import ctypes
import time
from typing import Any, Optional

import pygetwindow as gw

from safety.emergency_stop import EmergencyStopManager
from utils.logger import get_logger

logger = get_logger("computer.windows")

SW_RESTORE = 9
SW_MINIMIZE = 6
SW_MAXIMIZE = 3


def _force_activate_hwnd(hwnd: int) -> None:
    """Bring a window to foreground reliably on Windows despite focus-stealing restrictions."""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)

    fg_hwnd = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
    cur_thread = kernel32.GetCurrentThreadId()

    attached = False
    if fg_thread and fg_thread != cur_thread:
        attached = bool(user32.AttachThreadInput(cur_thread, fg_thread, True))
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(cur_thread, fg_thread, False)


def list_windows(include_empty: bool = False) -> list[dict[str, Any]]:
    """Return metadata for visible desktop windows."""
    active = gw.getActiveWindow()
    active_hwnd = getattr(active, "_hWnd", None)
    results: list[dict[str, Any]] = []
    for win in gw.getAllWindows():
        title = (win.title or "").strip()
        if not include_empty and not title:
            continue
        results.append(
            {
                "title": title,
                "hwnd": getattr(win, "_hWnd", 0),
                "is_active": getattr(win, "_hWnd", None) == active_hwnd,
                "is_minimized": bool(win.isMinimized),
                "is_maximized": bool(win.isMaximized),
                "box": (win.left, win.top, win.width, win.height),
            }
        )
    return results


def get_active_window_title() -> str:
    """Return the title of the currently active foreground window."""
    try:
        win = gw.getActiveWindow()
        return (win.title or "").strip() if win else ""
    except Exception:
        return ""


def find_windows(title_query: str) -> list[Any]:
    """Find open windows matching `title_query` (case-insensitive substring)."""
    query = title_query.strip().lower()
    if not query:
        return []
    matches = []
    for win in gw.getAllWindows():
        title = (win.title or "").strip()
        if not title:
            continue
        if query in title.lower():
            matches.append(win)
    return matches


def _pick_target_window(title_query: Optional[str]) -> Any:
    if title_query and title_query.strip():
        matches = find_windows(title_query)
        if not matches:
            raise LookupError(f"No open window matching '{title_query}'.")
        # Prefer non-ULTRON windows if searching generically, or first match
        return matches[0]
    win = gw.getActiveWindow()
    if win is None:
        raise LookupError("No active window found.")
    return win


def switch_to_window(title_query: str) -> dict[str, Any]:
    """Focus and restore a window matching `title_query`."""
    win = _pick_target_window(title_query)
    hwnd = getattr(win, "_hWnd", 0)
    try:
        if win.isMinimized:
            win.restore()
        win.activate()
    except Exception:
        if hwnd:
            _force_activate_hwnd(hwnd)
        else:
            raise
    if hwnd:
        _force_activate_hwnd(hwnd)
    time.sleep(0.15)
    logger.info("Switched focus to window: %s", win.title)
    return {"title": win.title, "hwnd": hwnd}


def minimize_window(title_query: Optional[str] = None) -> str:
    """Minimize the specified window or active window."""
    win = _pick_target_window(title_query)
    win.minimize()
    logger.info("Minimized window: %s", win.title)
    return win.title


def maximize_window(title_query: Optional[str] = None) -> str:
    """Maximize the specified window or active window."""
    win = _pick_target_window(title_query)
    if win.isMinimized:
        win.restore()
    win.maximize()
    logger.info("Maximized window: %s", win.title)
    return win.title


def close_window(title_query: Optional[str] = None) -> str:
    """Close the specified window or active window. Caller must enforce confirmation."""
    win = _pick_target_window(title_query)
    title = win.title
    win.close()
    logger.info("Closed window: %s", title)
    return title


def wait_for_window(
    title_query: str,
    timeout: float = 10.0,
    stop_manager: Optional[EmergencyStopManager] = None,
) -> Optional[str]:
    """Poll until a window matching `title_query` appears or timeout expires."""
    deadline = time.monotonic() + max(0.5, float(timeout))
    while time.monotonic() < deadline:
        if stop_manager is not None:
            stop_manager.check_or_raise()
        matches = find_windows(title_query)
        if matches:
            win = matches[0]
            hwnd = getattr(win, "_hWnd", 0)
            if hwnd:
                try:
                    _force_activate_hwnd(hwnd)
                except Exception:
                    pass
            logger.info("Detected window '%s' matching '%s'", win.title, title_query)
            return win.title
        time.sleep(0.25)
    return None

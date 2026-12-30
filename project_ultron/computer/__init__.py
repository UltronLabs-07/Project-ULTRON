"""Windows desktop computer-control engine for PROJECT ULTRON."""

from computer.applications import close_application, open_application, resolve_application
from computer.browser import open_url, search_web
from computer.keyboard import copy, hotkey, paste, press_key, select_all, type_text, undo
from computer.mouse import double_click, get_position, left_click, move_cursor, right_click, scroll
from computer.windows import (
    find_windows,
    get_active_window_title,
    list_windows,
    maximize_window,
    minimize_window,
    switch_to_window,
    wait_for_window,
)

__all__ = [
    "close_application",
    "copy",
    "double_click",
    "find_windows",
    "get_active_window_title",
    "get_position",
    "hotkey",
    "left_click",
    "list_windows",
    "maximize_window",
    "minimize_window",
    "move_cursor",
    "open_application",
    "open_url",
    "paste",
    "press_key",
    "resolve_application",
    "right_click",
    "scroll",
    "search_web",
    "select_all",
    "switch_to_window",
    "type_text",
    "undo",
    "wait_for_window",
]

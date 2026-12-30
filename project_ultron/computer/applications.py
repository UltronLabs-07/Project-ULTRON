"""Safe application resolution and launching on Windows."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from computer.windows import close_window, wait_for_window
from safety.emergency_stop import EmergencyStopManager
from safety.permissions import FORBIDDEN_APPS, SafetyValidationError
from utils.logger import get_logger

logger = get_logger("computer.applications")


@dataclass(frozen=True)
class AppTarget:
    """Resolved launch target for a Windows application."""

    canonical_name: str
    executable: str
    window_hints: tuple[str, ...]
    is_uri: bool = False


# Curated Windows application registry with common paths and expected window titles.
APP_REGISTRY: dict[str, dict] = {
    "notepad": {
        "aliases": ("notepad", "note pad", "text editor"),
        "commands": ("notepad.exe",),
        "paths": (r"C:\Windows\System32\notepad.exe",),
        "window_hints": ("Notepad",),
    },
    "calculator": {
        "aliases": ("calculator", "calc"),
        "commands": ("calc.exe",),
        "paths": (r"C:\Windows\System32\calc.exe",),
        "window_hints": ("Calculator",),
    },
    "chrome": {
        "aliases": ("chrome", "google chrome", "browser"),
        "commands": ("chrome.exe",),
        "paths": (
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
        ),
        "window_hints": ("Google Chrome", "Chrome", "New Tab"),
    },
    "edge": {
        "aliases": ("edge", "microsoft edge", "msedge"),
        "commands": ("msedge.exe",),
        "paths": (
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ),
        "window_hints": ("Edge", "Microsoft Edge"),
    },
    "paint": {
        "aliases": ("paint", "mspaint", "ms paint"),
        "commands": ("mspaint.exe",),
        "paths": (r"C:\Windows\System32\mspaint.exe",),
        "window_hints": ("Paint",),
    },
    "explorer": {
        "aliases": ("explorer", "file explorer", "files", "my computer"),
        "commands": ("explorer.exe",),
        "paths": (r"C:\Windows\explorer.exe",),
        "window_hints": ("File Explorer", "Home"),
    },
    "vscode": {
        "aliases": ("vscode", "vs code", "visual studio code", "code"),
        "commands": ("Code.exe",),
        "paths": (
            r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
            r"C:\Program Files\Microsoft VS Code\Code.exe",
        ),
        "window_hints": ("Visual Studio Code",),
    },
    "task_manager": {
        "aliases": ("task manager", "taskmgr"),
        "commands": ("taskmgr.exe",),
        "paths": (r"C:\Windows\System32\Taskmgr.exe",),
        "window_hints": ("Task Manager",),
    },
    "settings": {
        "aliases": ("settings", "windows settings"),
        "uri": "ms-settings:",
        "window_hints": ("Settings",),
    },
    "clock": {
        "aliases": ("clock", "alarms"),
        "uri": "ms-clock:",
        "window_hints": ("Clock",),
    },
}


def _find_start_menu_shortcut(query: str) -> Optional[Path]:
    """Search Windows Start Menu .lnk shortcuts safely for installed user apps."""
    roots = [
        Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs")),
        Path(os.path.expandvars(r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs")),
    ]
    q = query.strip().lower()
    for root in roots:
        if not root.exists():
            continue
        for lnk in root.rglob("*.lnk"):
            stem = lnk.stem.lower()
            if q == stem or q in stem:
                if any(bad in stem for bad in ("command prompt", "powershell", "terminal", "uninstall")):
                    continue
                return lnk
    return None


def resolve_application(app_name: str) -> AppTarget:
    """Resolve a human-friendly application name into a safe launchable target."""
    raw = app_name.strip()
    lowered = raw.lower()
    if not lowered:
        raise ValueError("Application name cannot be empty.")
    if lowered in FORBIDDEN_APPS:
        raise SafetyValidationError(f"Blocked launching restricted shell/interpreter '{app_name}'.")

    for canonical, entry in APP_REGISTRY.items():
        if lowered == canonical or lowered in entry["aliases"]:
            if "uri" in entry:
                return AppTarget(
                    canonical_name=canonical,
                    executable=entry["uri"],
                    window_hints=tuple(entry["window_hints"]),
                    is_uri=True,
                )
            for path_tmpl in entry.get("paths", ()):
                expanded = Path(os.path.expandvars(path_tmpl))
                if expanded.exists():
                    return AppTarget(
                        canonical_name=canonical,
                        executable=str(expanded),
                        window_hints=tuple(entry["window_hints"]),
                    )
            for cmd in entry.get("commands", ()):
                found = shutil.which(cmd)
                if found:
                    return AppTarget(
                        canonical_name=canonical,
                        executable=found,
                        window_hints=tuple(entry["window_hints"]),
                    )

    # Fallback: check Start Menu shortcuts for installed desktop apps (e.g. Spotify, Firefox, Discord)
    shortcut = _find_start_menu_shortcut(lowered)
    if shortcut is not None:
        return AppTarget(
            canonical_name=shortcut.stem,
            executable=str(shortcut),
            window_hints=(shortcut.stem, raw),
            is_uri=True,  # os.startfile launches .lnk safely without shell=True
        )

    raise FileNotFoundError(
        f"Could not find safe installed application matching '{app_name}'."
    )


def open_application(
    app_name: str,
    args: Optional[list[str]] = None,
    wait_seconds: float = 6.0,
    stop_manager: Optional[EmergencyStopManager] = None,
) -> dict[str, object]:
    """Launch a validated Windows application without shell execution."""
    target = resolve_application(app_name)
    logger.info("Launching application '%s' -> %s", target.canonical_name, target.executable)

    if target.is_uri:
        os.startfile(target.executable)  # noqa: S606 - validated URI or .lnk shortcut
    else:
        cmd = [target.executable] + (args or [])
        subprocess.Popen(
            cmd,
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    detected_title: Optional[str] = None
    if wait_seconds > 0:
        for hint in target.window_hints:
            detected_title = wait_for_window(
                hint, timeout=wait_seconds, stop_manager=stop_manager
            )
            if detected_title:
                break

    return {
        "app": target.canonical_name,
        "executable": target.executable,
        "window_title": detected_title or "",
        "verified": bool(detected_title),
    }


def close_application(target_name: str) -> str:
    """Close an open application window by title or canonical name."""
    # Try window hints from registry first
    lowered = target_name.strip().lower()
    hints: list[str] = [target_name]
    for canonical, entry in APP_REGISTRY.items():
        if lowered == canonical or lowered in entry["aliases"]:
            hints = list(entry["window_hints"]) + [target_name]
            break

    last_error: Optional[Exception] = None
    for hint in hints:
        try:
            return close_window(hint)
        except Exception as exc:
            last_error = exc
    raise LookupError(f"Could not close '{target_name}': {last_error}")

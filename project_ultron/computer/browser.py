"""Browser automation and web search helpers for PROJECT ULTRON."""

from __future__ import annotations

import time
import urllib.parse
from typing import Optional

from computer.applications import open_application
from computer.keyboard import hotkey, type_text
from computer.windows import find_windows, switch_to_window
from safety.emergency_stop import EmergencyStopManager
from utils.logger import get_logger

logger = get_logger("computer.browser")

SEARCH_ENGINES = {
    "google": "https://www.google.com/search?q={query}",
    "bing": "https://www.bing.com/search?q={query}",
    "duckduckgo": "https://duckduckgo.com/?q={query}",
}


def _ensure_browser_focused(
    browser: str = "chrome",
    stop_manager: Optional[EmergencyStopManager] = None,
) -> str:
    """Ensure the requested browser is open and focused on the desktop."""
    hint = "Chrome" if "chrome" in browser.lower() else "Edge"
    existing = find_windows(hint)
    if existing:
        info = switch_to_window(hint)
        return str(info["title"])

    res = open_application(browser, wait_seconds=8.0, stop_manager=stop_manager)
    if stop_manager:
        stop_manager.interruptible_sleep(0.6)
    else:
        time.sleep(0.6)
    return str(res.get("window_title") or hint)


def open_url(
    url: str,
    browser: str = "chrome",
    stop_manager: Optional[EmergencyStopManager] = None,
) -> dict[str, str]:
    """Open an http/https URL in the desktop browser via Ctrl+L address bar navigation."""
    clean_url = url.strip()
    if not clean_url.lower().startswith(("http://", "https://")):
        raise ValueError("Only http:// and https:// URLs are permitted.")

    try:
        win_title = _ensure_browser_focused(browser=browser, stop_manager=stop_manager)
    except FileNotFoundError:
        # Fallback to Edge if Chrome isn't installed
        win_title = _ensure_browser_focused(browser="edge", stop_manager=stop_manager)

    if stop_manager:
        stop_manager.check_or_raise()

    hotkey(["ctrl", "l"])
    time.sleep(0.12)
    type_text(clean_url, press_enter=True, method="paste")
    logger.info("Navigated browser (%s) to %s", win_title, clean_url)
    return {"browser_window": win_title, "url": clean_url}


def search_web(
    query: str,
    browser: str = "chrome",
    engine: str = "google",
    stop_manager: Optional[EmergencyStopManager] = None,
) -> dict[str, str]:
    """Open browser and execute a web search for `query`."""
    template = SEARCH_ENGINES.get(engine.lower(), SEARCH_ENGINES["google"])
    url = template.format(query=urllib.parse.quote_plus(query.strip()))
    res = open_url(url, browser=browser, stop_manager=stop_manager)
    res["query"] = query
    res["engine"] = engine
    return res


def playwright_fetch_summary(url: str, timeout_ms: int = 12000) -> Optional[dict[str, str]]:
    """Optional Playwright headless page title/text extractor when Playwright browsers exist."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, timeout=timeout_ms, wait_until="domcontentloaded")
            title = page.title()
            text = page.inner_text("body")[:1500]
            browser.close()
            return {"title": title, "excerpt": text}
    except Exception as exc:
        logger.debug("Playwright fetch unavailable or failed: %s", exc)
        return None

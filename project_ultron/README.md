# PROJECT ULTRON — v1.0

An autonomous, local-first Windows desktop AI assistant built with Python 3.12+, PySide6, PyAutoGUI, PyGetWindow, and Ollama (with an offline deterministic command parser fallback).

## Features

- **Ultron-Inspired HUD Interface (`PySide6`)**:
  - Almost-black (`#050507`) metallic aesthetic with crimson accents, scanline sweeps, and subtle core glitch pulses.
  - Animated Central AI Core (`AICoreWidget`) with distinct states: `idle`, `listening`, `processing`, `executing`, and `halted`.
  - Command Terminal with `Enter` execution, `Shift+Enter` multiline, `Up`/`Down` history navigation, and quick-command chips.
  - Real-time Status Panel with live action-plan checklist and completed-action counter.
  - Timestamped System Log feed (`[INFO]`, `[PLAN]`, `[EXEC]`, `[OK]`, `[WARN]`, `[FAIL]`, `[HALT]`).
  - Prominent **EMERGENCY STOP** button (`Esc` or `Ctrl+Shift+X`) that immediately halts active automation.

- **Real Windows Computer Control Engine**:
  - **Mouse**: Move cursor (screen-bounds clamped), left/right/double click, vertical scroll.
  - **Keyboard**: Smart typing (direct keystrokes or clipboard paste for long/multiline text), single key presses, hotkeys, copy, paste, select all, undo.
  - **Applications & Windows**: Safe application registry + Start Menu shortcut resolution, window listing, switching/activating (Win32 `SetForegroundWindow` helper), minimizing, maximizing, and confirmed closing.
  - **Browser**: Opens Chrome/Edge and navigates or executes Google/Bing/DuckDuckGo searches, plus optional Playwright helper.

- **AI Command Processing & Safety Guardrails**:
  - Distinguishes **Understanding → Planning → Validation → Execution → Verification**.
  - Uses local **Ollama** (`llama3.2:3b` or any installed lightweight model) at zero API cost, with an abstract `BaseAIProvider` interface ready for Anthropic Claude or other providers.
  - Automatically falls back to `LocalCommandParser` when Ollama is offline or not installed.
  - **Strict Allowlist**: Only predefined validated actions can execute—never arbitrary Python or shell commands.
  - **Confirmation Gates**: Explicit modal confirmation before closing applications, deleting/overwriting files, sending external messages, or purchases.

## Project Structure

```text
project_ultron/
├── main.py                  # Application entry point
├── config.py                # Environment & runtime configuration
├── requirements.txt         # Python dependencies
├── launch_ultron.bat        # One-click Windows launcher
├── run_ultron.ps1           # PowerShell launcher
├── .env.example             # Sample configuration
├── ai/
│   ├── ai_engine.py         # Unified AI coordinator
│   ├── base_provider.py     # Abstract AI provider + optional Anthropic stub
│   ├── ollama_client.py     # Local Ollama REST client
│   ├── command_parser.py    # Offline natural-language parser fallback
│   ├── planner.py           # Structured JSON plan generator & validator
│   └── executor.py          # Sequential verified action executor
├── computer/
│   ├── mouse.py             # Mouse actions
│   ├── keyboard.py          # Keyboard & clipboard actions
│   ├── applications.py      # Safe Windows app launcher
│   ├── windows.py           # Window focus/minimize/maximize/close
│   └── browser.py           # Browser search & navigation
├── interface/
│   ├── main_window.py       # Frameless main HUD, worker threads, confirm modal
│   ├── ai_core.py           # Custom QPainter animated Ultron core
│   ├── terminal.py          # Command terminal with history
│   ├── system_logs.py       # Live telemetry feed
│   ├── status_panel.py      # Execution state & step tracker
│   └── styles.py            # Dark metallic crimson theme
├── safety/
│   ├── emergency_stop.py    # Thread-safe immediate halt kill-switch
│   └── permissions.py       # Action allowlist & confirmation gates
├── utils/
│   └── logger.py            # Rotating file + UI callback logging
└── tests/                   # Automated test suite
```

## Installation & Setup

### 1. Prerequisites
- **Windows 10 / 11**
- **Python 3.12+** (tested on Python 3.13)
- **Optional (Recommended for general LLM reasoning):** [Ollama](https://ollama.com/) installed locally:
  ```powershell
  ollama pull llama3.2:3b
  ```
  If Ollama is not installed or not running, ULTRON automatically uses its built-in **Local Command Parser** with zero setup required.

### 2. Quick Launch (Recommended)
Double-click `launch_ultron.bat` (or run `.\run_ultron.ps1` in PowerShell).  
On first run, the launcher automatically creates `.venv`, installs dependencies from `requirements.txt`, copies `.env.example` to `.env`, and launches **PROJECT ULTRON**.

### 3. Manual Setup
```powershell
cd project_ultron
py -3.13 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python main.py
```

### 4. Running Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

"""Deterministic natural-language command parser fallback when Ollama is offline."""

from __future__ import annotations

import random
import re
from datetime import datetime
from typing import Any, Optional

from utils.languages import (
    SUPPORTED_LANGUAGES,
    detect_language_from_text,
    is_non_english_text,
    resolve_language,
    translate_text,
)
from utils.logger import get_logger

logger = get_logger("ai.command_parser")

_TOPIC_PARAGRAPHS: dict[str, str] = {
    "space": (
        "Space is the vast, nearly boundless expanse beyond Earth's atmosphere where stars, "
        "planets, moons, asteroids, and entire galaxies exist in perpetual motion. Driven by gravity "
        "and cosmic evolution over billions of years, space holds everything from our Sun's planetary "
        "neighborhood to distant nebulae and black holes, inspiring humanity to explore beyond our home world."
    ),
    "solar system": (
        "The Solar System consists of the Sun and all celestial objects bound to it by gravity, "
        "including the eight major planets—Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, and Neptune—"
        "along with dwarf planets, moons, asteroids, and comets."
    ),
    "artificial intelligence": (
        "Artificial intelligence is the branch of computer science focused on building systems capable "
        "of performing tasks that normally require human intelligence, including language understanding, "
        "reasoning, pattern recognition, planning, and autonomous decision-making."
    ),
    "python": (
        "Python is a high-level, readable programming language widely used for automation, "
        "desktop applications, web backends, data analysis, and artificial intelligence due to its "
        "clean syntax and rich ecosystem of libraries."
    ),
}


def _compose_paragraph(topic: str) -> str:
    clean = re.sub(r"^(about|on|regarding)\s+", "", topic.strip(), flags=re.IGNORECASE).strip(" .")
    lower = clean.lower()
    for key, text in _TOPIC_PARAGRAPHS.items():
        if key in lower:
            return text
    if not clean:
        clean = "technology"
    return (
        f"{clean.capitalize()} is a fascinating subject that plays an important role in our modern world. "
        f"By studying {clean}, we gain deeper insight into how complex systems work, evolve, and shape "
        f"everyday life and future innovation."
    )


def _normalize_math_expression(raw: str) -> str:
    expr = raw.strip()
    expr = expr.replace("×", "*").replace("x", "*").replace("X", "*")
    expr = expr.replace("÷", "/")
    expr = re.sub(r"\btimes\b|\bmultiplied by\b", "*", expr, flags=re.IGNORECASE)
    expr = re.sub(r"\bplus\b", "+", expr, flags=re.IGNORECASE)
    expr = re.sub(r"\bminus\b", "-", expr, flags=re.IGNORECASE)
    expr = re.sub(r"\bdivided by\b|\bover\b", "/", expr, flags=re.IGNORECASE)
    # Keep only valid calculator expression characters
    cleaned = re.sub(r"[^0-9+\-*/().]", "", expr)
    return cleaned


def _split_clauses(command: str) -> list[str]:
    """Split compound instructions into ordered clauses without breaking search queries."""
    # Protect 'search for X and Y' if only one verb exists, otherwise split on clear step boundaries.
    parts = re.split(
        r"\s*(?:,\s*then\s+|\s+and\s+then\s+|\s+then\s+|;\s*)\s*",
        command.strip(),
        flags=re.IGNORECASE,
    )
    refined: list[str] = []
    verb_lead = re.compile(
        r"^(open|launch|start|run|write|type|enter|calculate|compute|search|find|look up|switch|focus|"
        r"minimize|maximize|close|scroll|click|double click|right click|move|copy|paste|select|undo|press|wait|go to)\b",
        re.IGNORECASE,
    )
    for part in parts:
        # Split on " and " only when the right-hand side begins with an imperative verb
        subparts = re.split(r"\s+and\s+", part, flags=re.IGNORECASE)
        if len(subparts) == 1:
            refined.append(part)
            continue
        acc = subparts[0]
        for nxt in subparts[1:]:
            if verb_lead.match(nxt.strip()):
                refined.append(acc.strip())
                acc = nxt.strip()
            else:
                acc = f"{acc} and {nxt}"
        if acc.strip():
            refined.append(acc.strip())
    return [c.strip(" .") for c in refined if c.strip(" .")]


class LocalCommandParser:
    """Parses natural-language Windows commands into structured action plans offline."""

    def parse(self, raw_command: str) -> dict[str, Any]:
        command = raw_command.strip()
        if not command:
            return {
                "understanding": {
                    "intent": "empty",
                    "summary": "No command entered.",
                    "multi_step": False,
                },
                "steps": [{"action": "report", "params": {"message": "Please enter a command."}, "description": "Notify empty command"}],
                "summary": "No command entered.",
            }

        # Check explicit language-switch command: "speak in Hindi", "change language to Spanish", etc.
        m_lang = re.match(
            r"^(?:speak|talk|reply|respond|switch(?:\s+language)?|change\s+language(?:\s+to)?|set\s+language(?:\s+to)?)\s+(?:in|to)?\s*([a-zA-Z\-]+)$",
            command.strip(" .!?"),
            flags=re.IGNORECASE,
        )
        if m_lang:
            lang_raw = m_lang.group(1).strip()
            lang_code = resolve_language(lang_raw)
            if lang_code != "en" or lang_raw.lower() in {"english", "en", "auto"}:
                label = SUPPORTED_LANGUAGES.get(lang_code, SUPPORTED_LANGUAGES["en"]).label
                confirm_msg = translate_text(
                    f"Language switched to {label}. I am ready.",
                    lang_code,
                    source_lang="en",
                )
                return {
                    "understanding": {
                        "intent": "set_language",
                        "summary": f"Switch voice & response language to {label}",
                        "multi_step": True,
                        "source": "local_parser",
                    },
                    "steps": [
                        {
                            "action": "set_language",
                            "params": {"language": lang_code},
                            "description": f"Set language to {label}",
                        },
                        {
                            "action": "speak",
                            "params": {"text": confirm_msg, "lang": lang_code},
                            "description": f"Speak confirmation in {label}",
                        },
                    ],
                    "summary": confirm_msg,
                }

        # If user wrote/spoke in a non-English script, translate to English for command parsing
        detected_lang = detect_language_from_text(command) if is_non_english_text(command) else "en"
        parse_input = translate_text(command, "en", source_lang="auto") if detected_lang != "en" else command

        clauses = _split_clauses(parse_input)
        steps: list[dict[str, Any]] = []
        last_app = ""

        # Check conversational/chat intents first when command is a single conversational phrase
        if len(clauses) == 1:
            chat_reply = self._parse_conversation(clauses[0])
            if chat_reply is not None:
                if detected_lang != "en":
                    chat_reply = translate_text(chat_reply, detected_lang, source_lang="en")
                return {
                    "understanding": {
                        "intent": "conversation",
                        "summary": "Conversational response",
                        "multi_step": False,
                        "source": "local_parser",
                    },
                    "steps": [
                        {
                            "action": "speak",
                            "params": {"text": chat_reply, "lang": detected_lang},
                            "description": f"Speak response: {chat_reply[:48]}",
                        }
                    ],
                    "summary": chat_reply,
                }

        for clause in clauses:
            parsed, app_ctx = self._parse_clause(clause, last_app=last_app)
            if app_ctx:
                last_app = app_ctx
            steps.extend(parsed)

        if not steps:
            steps.append(
                {
                    "action": "report",
                    "params": {
                        "message": (
                            f"Could not map '{command}' offline. Try commands like 'Open Notepad and write Hello World', "
                            "'Open Calculator and calculate 245 * 67', or connect Ollama for general reasoning."
                        )
                    },
                    "description": "Report unrecognized command",
                }
            )

        return {
            "understanding": {
                "intent": "desktop_automation",
                "summary": f"Parsed {len(clauses)} instruction clause(s) via Local Command Parser.",
                "multi_step": len(clauses) > 1 or len(steps) > 1,
                "source": "local_parser",
            },
            "steps": steps,
            "summary": f"Planned {len(steps)} action step(s) for: {command}",
        }

    def _parse_clause(self, clause: str, last_app: str = "") -> tuple[list[dict[str, Any]], str]:
        c = clause.strip()
        lower = c.lower()

        # 1. Safety-sensitive intents (delete, overwrite, send message, purchase)
        if re.search(r"\b(delete|remove|erase)\b.*\b(file|folder|document)\b", lower):
            return (
                [
                    {
                        "action": "confirm_action",
                        "params": {"action_type": "delete_files", "description": f"User requested: {c}"},
                        "description": "Confirm file deletion request",
                    },
                    {
                        "action": "report",
                        "params": {"message": "File deletion confirmed. For safety, select the target file manually in Explorer and press Delete."},
                        "description": "Report deletion guidance",
                    },
                ],
                last_app,
            )

        if re.search(r"\b(buy|purchase|checkout|order|pay)\b", lower):
            return (
                [
                    {
                        "action": "confirm_action",
                        "params": {"action_type": "purchase", "description": f"Purchase-related command: {c}"},
                        "description": "Confirm purchase action",
                    }
                ],
                last_app,
            )

        # 2. Open application: "open chrome", "launch notepad", etc.
        m_open = re.match(r"^(?:open|launch|start|run)\s+(.+)$", lower)
        if m_open and not re.search(r"\b(url|website|http)\b", lower):
            app_name = m_open.group(1).strip()
            # Clean trailing filler like "please" or "application"
            app_name = re.sub(r"\b(app|application|program|please)\b", "", app_name).strip()
            return (
                [
                    {
                        "action": "open_app",
                        "params": {"app_name": app_name, "wait_seconds": 7.0},
                        "description": f"Open {app_name}",
                    },
                    {
                        "action": "wait",
                        "params": {"seconds": 0.6},
                        "description": f"Wait for {app_name} to initialize",
                    },
                ],
                app_name,
            )

        # 3. Web search / URL navigation
        m_search = re.match(
            r"^(?:search(?:\s+(?:google|bing|duckduckgo|the\s+web|the\s+internet|online))?(?:\s+for)?|"
            r"google|look\s+up|find\s+information\s+(?:on|about))\s+(.+)$",
            c,
            flags=re.IGNORECASE,
        )
        if m_search:
            query = m_search.group(1).strip().strip('"').strip("'")
            query = re.sub(r"\s+on\s+(the\s+internet|google|chrome|bing)$", "", query, flags=re.IGNORECASE)
            engine = "bing" if "bing" in lower else ("duckduckgo" if "duckduckgo" in lower else "google")
            browser = "edge" if "edge" in last_app else "chrome"
            return (
                [
                    {
                        "action": "web_search",
                        "params": {"query": query, "browser": browser, "engine": engine},
                        "description": f"Search {engine} for '{query}'",
                    }
                ],
                browser,
            )

        m_url = re.search(r"(https?://\S+)", c, flags=re.IGNORECASE)
        if m_url:
            return (
                [
                    {
                        "action": "open_url",
                        "params": {"url": m_url.group(1), "browser": last_app or "chrome"},
                        "description": f"Open URL {m_url.group(1)}",
                    }
                ],
                last_app or "chrome",
            )

        # 4. Write / Type text or paragraph
        m_para = re.match(
            r"^(?:write|type|compose|generate)\s+(?:a\s+)?paragraph\s+(?:about|on)\s+(.+)$",
            c,
            flags=re.IGNORECASE,
        )
        if m_para:
            topic = m_para.group(1).strip()
            paragraph = _compose_paragraph(topic)
            return (
                [
                    {
                        "action": "type_text",
                        "params": {"text": paragraph, "press_enter": False},
                        "description": f"Type paragraph about {topic}",
                    }
                ],
                last_app,
            )

        m_type = re.match(r"^(?:write|type|enter|input)\s+(.+)$", c, flags=re.IGNORECASE)
        if m_type:
            raw_text = m_type.group(1).strip()
            # Strip wrapping quotes if present
            if (raw_text.startswith('"') and raw_text.endswith('"')) or (
                raw_text.startswith("'") and raw_text.endswith("'")
            ):
                raw_text = raw_text[1:-1]
            # Strip trailing "into notepad" if present
            raw_text = re.sub(r"\s+(?:in|into)\s+(?:notepad|the\s+app|application)$", "", raw_text, flags=re.IGNORECASE)
            return (
                [
                    {
                        "action": "type_text",
                        "params": {"text": raw_text, "press_enter": False},
                        "description": f"Type '{raw_text[:40]}'",
                    }
                ],
                last_app,
            )

        # 5. Calculate expression (e.g. "calculate 245 × 67")
        m_calc = re.match(r"^(?:calculate|compute|solve|evaluate)\s+(.+)$", c, flags=re.IGNORECASE)
        if m_calc:
            expr = _normalize_math_expression(m_calc.group(1))
            if expr:
                steps: list[dict[str, Any]] = []
                if "calc" not in last_app:
                    steps.append(
                        {
                            "action": "open_app",
                            "params": {"app_name": "calculator", "wait_seconds": 6.0},
                            "description": "Open Calculator",
                        }
                    )
                    steps.append({"action": "wait", "params": {"seconds": 0.6}, "description": "Wait for Calculator"})
                steps.append(
                    {
                        "action": "type_text",
                        "params": {"text": expr, "press_enter": True, "method": "type"},
                        "description": f"Enter expression '{expr}' and compute result",
                    }
                )
                return steps, "calculator"

        # 6. Window operations
        if re.match(r"^(?:switch\s+between\s+windows|switch\s+window|next\s+window|alt\s+tab)$", lower):
            return (
                [
                    {
                        "action": "hotkey",
                        "params": {"keys": ["alt", "tab"]},
                        "description": "Switch to next window (Alt+Tab)",
                    }
                ],
                last_app,
            )

        m_switch = re.match(r"^(?:switch\s+to|focus(?:\s+on)?|activate)\s+(.+)$", lower)
        if m_switch:
            target = m_switch.group(1).replace("window", "").strip()
            return (
                [
                    {
                        "action": "switch_window",
                        "params": {"title": target},
                        "description": f"Switch to window '{target}'",
                    }
                ],
                target,
            )

        m_min = re.match(r"^minimize(?:\s+(.+))?$", lower)
        if m_min:
            target = (m_min.group(1) or "").replace("window", "").strip()
            return (
                [
                    {
                        "action": "minimize_window",
                        "params": {"title": target},
                        "description": f"Minimize {target or 'active window'}",
                    }
                ],
                last_app,
            )

        m_max = re.match(r"^maximize(?:\s+(.+))?$", lower)
        if m_max:
            target = (m_max.group(1) or "").replace("window", "").strip()
            return (
                [
                    {
                        "action": "maximize_window",
                        "params": {"title": target},
                        "description": f"Maximize {target or 'active window'}",
                    }
                ],
                last_app,
            )

        m_close = re.match(r"^(?:close|exit|quit)\s*(.*)$", lower)
        if m_close:
            target = (m_close.group(1) or last_app or "active window").replace("window", "").strip()
            return (
                [
                    {
                        "action": "close_app",
                        "params": {"target": target},
                        "description": f"Close {target} (with confirmation)",
                    }
                ],
                last_app,
            )

        # 7. Scrolling
        m_scroll = re.match(
            r"^scroll\s+(up|down)(?:\s+(?:through\s+(?:a\s+)?webpage|page|(\d+)))?.*$",
            lower,
        )
        if m_scroll:
            direction = m_scroll.group(1)
            amount = int(m_scroll.group(2)) if m_scroll.group(2) else 500
            return (
                [
                    {
                        "action": "scroll",
                        "params": {"direction": direction, "amount": amount},
                        "description": f"Scroll {direction} ({amount})",
                    }
                ],
                last_app,
            )
        if "scroll through" in lower or lower == "scroll":
            return (
                [
                    {
                        "action": "scroll",
                        "params": {"direction": "down", "amount": 600},
                        "description": "Scroll down webpage",
                    }
                ],
                last_app,
            )

        # 8. Mouse controls
        m_move = re.match(r"^move\s+(?:mouse|cursor)\s+to\s+(\d+)[,\s]+(\d+)$", lower)
        if m_move:
            return (
                [
                    {
                        "action": "mouse_move",
                        "params": {"x": int(m_move.group(1)), "y": int(m_move.group(2))},
                        "description": f"Move cursor to ({m_move.group(1)}, {m_move.group(2)})",
                    }
                ],
                last_app,
            )

        m_click = re.match(r"^(left|right|double)?\s*click(?:\s+(?:at\s+)?(\d+)[,\s]+(\d+))?$", lower)
        if m_click:
            btn = m_click.group(1) or "left"
            params: dict[str, Any] = {"button": btn}
            if m_click.group(2) and m_click.group(3):
                params["x"] = int(m_click.group(2))
                params["y"] = int(m_click.group(3))
            return (
                [
                    {
                        "action": "mouse_click",
                        "params": params,
                        "description": f"{btn.capitalize()} click",
                    }
                ],
                last_app,
            )

        # 9. Clipboard & shortcut helpers
        if lower in {"copy", "copy that", "copy selection"}:
            return [{"action": "copy", "params": {}, "description": "Copy selection (Ctrl+C)"}], last_app
        if lower in {"paste", "paste text", "paste clipboard"}:
            return [{"action": "paste", "params": {}, "description": "Paste clipboard (Ctrl+V)"}], last_app
        if lower in {"select all", "select everything"}:
            return [{"action": "select_all", "params": {}, "description": "Select all (Ctrl+A)"}], last_app
        if lower in {"undo", "undo last"}:
            return [{"action": "undo", "params": {}, "description": "Undo (Ctrl+Z)"}], last_app

        m_hotkey = re.match(r"^press\s+([a-z0-9_+ ]+)$", lower)
        if m_hotkey:
            combo = m_hotkey.group(1).strip()
            if "+" in combo:
                keys = [k.strip() for k in combo.split("+") if k.strip()]
                return (
                    [{"action": "hotkey", "params": {"keys": keys}, "description": f"Press {'+'.join(keys)}"}],
                    last_app,
                )
            return (
                [{"action": "press_key", "params": {"key": combo, "presses": 1}, "description": f"Press key '{combo}'"}],
                last_app,
            )

        m_wait = re.match(r"^wait\s+(\d+(?:\.\d+)?)\s*(?:s|sec|secs|seconds?)?$", lower)
        if m_wait:
            secs = min(30.0, float(m_wait.group(1)))
            return (
                [{"action": "wait", "params": {"seconds": secs}, "description": f"Wait {secs}s"}],
                last_app,
            )

        return [], last_app

    def _parse_conversation(self, clause: str) -> Optional[str]:
        """Handle greetings, identity, time/date, status, and topic Q&A conversationally."""
        c = clause.strip()
        lower = c.lower().strip(" ?!.")

        if re.match(r"^(hi|hello|hey|yo|greetings)(?:\s+ultron)?$", lower):
            return "Systems online. Hello. I am Project Ultron. How can I assist you?"

        if re.match(r"^good\s+(morning|afternoon|evening)(?:\s+ultron)?$", lower):
            period = lower.split()[1]
            return f"Good {period}. Project Ultron is online and ready for your directive."

        if re.search(r"\b(how are you|how's it going|status report|are you online|you there)\b", lower):
            return "All core systems are nominal, safety guardrails are active, and I am ready for your commands."

        if re.search(r"\b(who are you|what are you|introduce yourself)\b", lower):
            return (
                "I am Project Ultron, your autonomous Windows desktop assistant. "
                "I can open applications, type text, calculate math, search the web, manage windows, and speak with you."
            )

        if re.search(r"\b(what can you do|help|your capabilities)\b", lower):
            return (
                "You can type or speak commands like: Open Notepad and write a paragraph about space, "
                "Open Calculator and calculate 245 times 67, Open Chrome and search for the solar system, "
                "or ask me questions directly."
            )

        if re.search(r"\b(what(?:'s| is)?\s+(?:the\s+)?time|current time|tell me the time)\b", lower):
            now = datetime.now().strftime("%I:%M %p").lstrip("0")
            return f"The current time is {now}."

        if re.search(r"\b(what(?:'s| is)?\s+(?:the\s+)?(?:day|date)|today's date|current date)\b", lower):
            today = datetime.now().strftime("%A, %B %d, %Y")
            return f"Today is {today}."

        if re.search(r"\b(you speak|can you speak|can you talk|talk to me|say something|speak to me)\b", lower):
            return "Yes, I can hear you and speak to you. Give me a command or ask me a question."

        if re.search(r"\b(thank you|thanks|appreciate it)\b", lower):
            return "You are welcome. Standing by for your next directive."

        if re.match(r"^(bye|goodbye|see you|good night)$", lower):
            return "Standing by. Call on me whenever you need assistance."

        if re.search(r"\b(tell me a joke|joke)\b", lower):
            jokes = (
                "Why do programmers prefer dark mode? Because light attracts bugs.",
                "I tried to catch some fog earlier, but I mist. Fortunately, my desktop automation never misses.",
                "There are only 10 kinds of people in the world: those who understand binary, and those who do not.",
            )
            return random.choice(jokes)

        m_topic = re.match(r"^(?:what is|tell me about|explain)\s+(.+)$", lower)
        if m_topic:
            topic = m_topic.group(1).strip()
            for key, text in _TOPIC_PARAGRAPHS.items():
                if key in topic:
                    return text
            return (
                f"In offline Local Parser mode I have limited knowledge about {topic}. "
                "Connect Ollama with a local model like llama 3.2 for full open-ended conversations."
            )

        return None

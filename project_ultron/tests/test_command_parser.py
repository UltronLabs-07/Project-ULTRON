"""Tests for LocalCommandParser natural-language parsing and multi-step planning."""

from ai.command_parser import LocalCommandParser


def test_parse_open_notepad_and_write_hello_world():
    parser = LocalCommandParser()
    plan = parser.parse("Open Notepad and write Hello World.")
    actions = [s["action"] for s in plan["steps"]]
    assert actions == ["open_app", "wait", "type_text"]
    assert plan["steps"][0]["params"]["app_name"] == "notepad"
    assert plan["steps"][2]["params"]["text"] == "Hello World"


def test_parse_open_notepad_and_paragraph_about_space():
    parser = LocalCommandParser()
    plan = parser.parse("Open Notepad and write a paragraph about space.")
    actions = [s["action"] for s in plan["steps"]]
    assert actions == ["open_app", "wait", "type_text"]
    assert "space" in plan["steps"][2]["params"]["text"].lower()
    assert len(plan["steps"][2]["params"]["text"]) > 80


def test_parse_calculator_multiplication():
    parser = LocalCommandParser()
    plan = parser.parse("Open Calculator and calculate 245 × 67.")
    actions = [s["action"] for s in plan["steps"]]
    assert "open_app" in actions
    assert "type_text" in actions
    type_step = [s for s in plan["steps"] if s["action"] == "type_text"][0]
    assert type_step["params"]["text"] == "245*67"
    assert type_step["params"]["press_enter"] is True


def test_parse_chrome_and_search_solar_system():
    parser = LocalCommandParser()
    plan = parser.parse("Open Chrome and search for the solar system.")
    actions = [s["action"] for s in plan["steps"]]
    assert "open_app" in actions
    assert "web_search" in actions
    search_step = [s for s in plan["steps"] if s["action"] == "web_search"][0]
    assert search_step["params"]["query"].lower() == "the solar system"


def test_parse_window_and_scroll_commands():
    parser = LocalCommandParser()
    switch_plan = parser.parse("Switch between windows")
    assert switch_plan["steps"][0]["action"] == "hotkey"
    assert switch_plan["steps"][0]["params"]["keys"] == ["alt", "tab"]

    scroll_plan = parser.parse("Scroll down 400")
    assert scroll_plan["steps"][0]["action"] == "scroll"
    assert scroll_plan["steps"][0]["params"]["direction"] == "down"
    assert scroll_plan["steps"][0]["params"]["amount"] == 400


def test_parse_conversational_greetings_and_questions():
    parser = LocalCommandParser()
    hello_plan = parser.parse("Hello Ultron")
    assert hello_plan["steps"][0]["action"] == "speak"
    assert "ultron" in hello_plan["steps"][0]["params"]["text"].lower()

    time_plan = parser.parse("What time is it?")
    assert time_plan["steps"][0]["action"] == "speak"
    assert "current time" in time_plan["steps"][0]["params"]["text"].lower()


def test_parse_language_switch_and_multilingual_detection():
    from utils.languages import detect_language_from_text, get_voice_for_text, resolve_language

    assert resolve_language("Hindi") == "hi"
    assert resolve_language("Spanish") == "es"
    assert detect_language_from_text("नमस्ते उल्ट्रॉन") == "hi"
    assert get_voice_for_text("Hola amigo", "es") == "es-ES-AlvaroNeural"

    parser = LocalCommandParser()
    lang_plan = parser.parse("speak in Spanish")
    assert lang_plan["steps"][0]["action"] == "set_language"
    assert lang_plan["steps"][0]["params"]["language"] == "es"
    assert lang_plan["steps"][1]["action"] == "speak"

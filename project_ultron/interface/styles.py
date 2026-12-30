"""Ultron-inspired futuristic dark metallic & crimson stylesheet definitions."""

ULTRON_COLORS = {
    "bg_void": "#050507",
    "bg_panel": "#0C0E13",
    "bg_panel_alt": "#12151D",
    "bg_input": "#08090D",
    "border_subtle": "#241318",
    "border_crimson": "#7F1D2C",
    "crimson": "#E11D48",
    "crimson_bright": "#FF1E42",
    "crimson_dark": "#6B0F1E",
    "text_primary": "#F1F5F9",
    "text_muted": "#8B95A7",
    "text_dim": "#525B6C",
    "success": "#10B981",
    "warning": "#F59E0B",
    "error": "#EF4444",
}

ULTRON_STYLESHEET = """
QMainWindow, QWidget#RootContainer {
    background-color: #050507;
    color: #F1F5F9;
    font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
    font-size: 12px;
}

QFrame#HeaderBar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #0A0B0F, stop:0.5 #131017, stop:1 #0A0B0F);
    border-bottom: 1px solid #581521;
}

QFrame#MetallicPanel {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #11141C, stop:1 #0A0C10);
    border: 1px solid #2A161C;
    border-radius: 6px;
}

QLabel#BrandTitle {
    color: #FF1E42;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 4px;
}

QLabel#BrandSub {
    color: #8B95A7;
    font-size: 10px;
    letter-spacing: 2px;
}

QLabel#PanelHeader {
    color: #FF2E4D;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
    padding-bottom: 4px;
    border-bottom: 1px solid #2C151B;
}

QLabel#StatusBadge {
    background-color: #12151D;
    border: 1px solid #3A1821;
    border-radius: 4px;
    padding: 4px 10px;
    color: #E2E8F0;
    font-size: 11px;
}

QComboBox#LangSelector {
    background-color: #13161F;
    color: #E2E8F0;
    border: 1px solid #2F1A20;
    border-radius: 5px;
    padding: 5px 10px;
    min-width: 125px;
    font-size: 11px;
}
QComboBox#LangSelector:hover {
    border-color: #E11D48;
}
QComboBox#LangSelector QAbstractItemView {
    background-color: #0E1016;
    color: #F1F5F9;
    border: 1px solid #7F1D2C;
    selection-background-color: #9F1239;
}

QPushButton#WindowBtn {
    background-color: #11131A;
    color: #CBD5E1;
    border: 1px solid #28171C;
    border-radius: 4px;
    min-width: 30px;
    max-width: 30px;
    min-height: 26px;
    max-height: 26px;
    font-weight: bold;
}
QPushButton#WindowBtn:hover {
    background-color: #251319;
    border-color: #E11D48;
    color: #FFFFFF;
}
QPushButton#WindowCloseBtn {
    background-color: #161014;
    color: #F87171;
    border: 1px solid #4A1823;
    border-radius: 4px;
    min-width: 30px;
    max-width: 30px;
    min-height: 26px;
    max-height: 26px;
    font-weight: bold;
}
QPushButton#WindowCloseBtn:hover {
    background-color: #E11D48;
    color: #FFFFFF;
}

QPlainTextEdit#TerminalInput {
    background-color: #07080C;
    color: #F8FAFC;
    border: 1px solid #3B1821;
    border-radius: 5px;
    padding: 8px 10px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 13px;
    selection-background-color: #9F1239;
}
QPlainTextEdit#TerminalInput:focus {
    border: 1px solid #FF1E42;
}

QTextEdit#SystemLogFeed {
    background-color: #06070A;
    color: #CBD5E1;
    border: 1px solid #26141A;
    border-radius: 4px;
    padding: 6px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 11px;
}

QListWidget#PlanStepList {
    background-color: #07090D;
    color: #E2E8F0;
    border: 1px solid #26141A;
    border-radius: 4px;
    padding: 4px;
    font-size: 11px;
}
QListWidget#PlanStepList::item {
    padding: 4px 6px;
    border-bottom: 1px solid #151821;
}

QPushButton#ExecuteBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #E11D48, stop:1 #881337);
    color: #FFFFFF;
    border: 1px solid #FF4D6A;
    border-radius: 5px;
    padding: 8px 20px;
    font-weight: 700;
    letter-spacing: 2px;
}
QPushButton#ExecuteBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #FF1E42, stop:1 #9F1239);
}
QPushButton#ExecuteBtn:disabled {
    background: #1F171B;
    color: #64748B;
    border-color: #331B22;
}

QPushButton#SecondaryBtn {
    background-color: #13161F;
    color: #CBD5E1;
    border: 1px solid #2F1A20;
    border-radius: 5px;
    padding: 7px 14px;
    letter-spacing: 1px;
}
QPushButton#SecondaryBtn:hover {
    border-color: #E11D48;
    color: #FFFFFF;
    background-color: #1C141A;
}

QPushButton#ChipBtn {
    background-color: #0F1219;
    color: #94A3B8;
    border: 1px solid #2B171D;
    border-radius: 3px;
    padding: 3px 8px;
    font-size: 10px;
}
QPushButton#ChipBtn:hover {
    color: #FFFFFF;
    border-color: #E11D48;
    background-color: #1D1217;
}

QPushButton#EmergencyStopBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #DC2626, stop:0.5 #991B1B, stop:1 #7F1D1D);
    color: #FFFFFF;
    border: 2px solid #FF3B5C;
    border-radius: 6px;
    padding: 12px 24px;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 3px;
}
QPushButton#EmergencyStopBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #EF4444, stop:1 #B91C1C);
    border-color: #FF8095;
}
QPushButton#EmergencyStopBtn:pressed {
    background-color: #FF1E42;
}

QScrollBar:vertical {
    background: #08090D;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #4C1723;
    border-radius: 4px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #E11D48;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""

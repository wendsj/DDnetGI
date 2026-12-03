# theme.py
"""界面主题：多套配色预设 + 全局 QSS 生成"""

from PyQt5.QtGui import QColor, QFont, QPalette

DEFAULT_THEME = "dark"


def _theme(**kw):
    c = {"radius": 8, "accent_text": "#ffffff"}
    c.update(kw)
    return c


THEMES = {
    # ---------------- 深色系 ----------------
    "dark": _theme(
        bg="#16181d",
        panel="#1d2027",
        panel2="#252932",
        input_bg="#12141a",
        border="#333945",
        text="#e6e9ef",
        subtext="#8b93a3",
        accent="#3d8bfd",
        accent2="#6bb0ff",
        accent_text="#ffffff",
        hover="#2c313c",
        sel_bg="#23364f",
        sel_text="#eaf2ff",
        header_bg="#21252e",
        header_text="#c7cedb",
        tree_alt="#1a1d24",
        scroll="#3a4150",
        danger="#e74c3c",
        success="#2ecc71",
        warn="#f1c40f",
    ),
    "midnight": _theme(
        bg="#0d1420",
        panel="#121b2b",
        panel2="#17223a",
        input_bg="#0a111c",
        border="#22304a",
        text="#dbe6f5",
        subtext="#7f92ad",
        accent="#2f81f7",
        accent2="#58a6ff",
        accent_text="#ffffff",
        hover="#1b2942",
        sel_bg="#1f3a5f",
        sel_text="#e8f1ff",
        header_bg="#16213a",
        header_text="#b9cbe4",
        tree_alt="#101828",
        scroll="#26344e",
        danger="#f0616d",
        success="#3ddc97",
        warn="#f5c542",
    ),
    "nord": _theme(
        bg="#2e3440",
        panel="#353c4a",
        panel2="#3b4252",
        input_bg="#2b303b",
        border="#4c566a",
        text="#e5e9f0",
        subtext="#9aa5b8",
        accent="#88c0d0",
        accent2="#8fbcbb",
        accent_text="#22303f",
        hover="#434c5e",
        sel_bg="#3f5a72",
        sel_text="#eceff4",
        header_bg="#3b4252",
        header_text="#d8dee9",
        tree_alt="#303743",
        scroll="#4c566a",
        danger="#bf616a",
        success="#a3be8c",
        warn="#ebcb8b",
    ),
    "cyber": _theme(
        bg="#0b0f14",
        panel="#101720",
        panel2="#151f2b",
        input_bg="#0a0e13",
        border="#1f3345",
        text="#d6f7ff",
        subtext="#6f93a6",
        accent="#00e5ff",
        accent2="#ff3fc4",
        accent_text="#04161b",
        hover="#17242f",
        sel_bg="#0f3d4a",
        sel_text="#baffff",
        header_bg="#0f1922",
        header_text="#7fe6f5",
        tree_alt="#0d141c",
        scroll="#23414f",
        danger="#ff4d6d",
        success="#00ffa3",
        warn="#ffd166",
    ),
    "forest": _theme(
        bg="#101a15",
        panel="#16221c",
        panel2="#1d2c24",
        input_bg="#0d1511",
        border="#2a3d32",
        text="#dfeee6",
        subtext="#86a494",
        accent="#34c27e",
        accent2="#5ddb9b",
        accent_text="#06120c",
        hover="#22352a",
        sel_bg="#1f4735",
        sel_text="#d8ffe9",
        header_bg="#18251e",
        header_text="#b7d6c5",
        tree_alt="#131e18",
        scroll="#2c4438",
        danger="#e5675f",
        success="#5ddb9b",
        warn="#e8c15a",
    ),
    # ---------------- 浅色系 ----------------
    "light": _theme(
        bg="#f2f4f7",
        panel="#ffffff",
        panel2="#f7f8fa",
        input_bg="#ffffff",
        border="#d9dee6",
        text="#1f2430",
        subtext="#6b7480",
        accent="#2f6fed",
        accent2="#5b8def",
        accent_text="#ffffff",
        hover="#eef1f6",
        sel_bg="#dce8ff",
        sel_text="#14356b",
        header_bg="#f4f6f9",
        header_text="#3c4350",
        tree_alt="#fafbfc",
        scroll="#c7cdd8",
        danger="#d64545",
        success="#1f9d63",
        warn="#c98a12",
    ),
    "sakura": _theme(
        bg="#fdf3f6",
        panel="#ffffff",
        panel2="#fff7fa",
        input_bg="#ffffff",
        border="#f0d4de",
        text="#3a2a33",
        subtext="#8d6d7b",
        accent="#e0669a",
        accent2="#f08cb8",
        accent_text="#ffffff",
        hover="#fbe9f0",
        sel_bg="#fbdbe8",
        sel_text="#7a2247",
        header_bg="#fdeef4",
        header_text="#6b3a4f",
        tree_alt="#fffafc",
        scroll="#ecc3d3",
        danger="#d64545",
        success="#1f9d63",
        warn="#c98a12",
    ),
}

THEME_ORDER = ["dark", "midnight", "nord", "cyber", "forest", "light", "sakura"]

THEME_LABELS = {
    "dark": "🌙 深空黑",
    "midnight": "🌌 午夜蓝",
    "nord": "❄ 北境灰蓝",
    "cyber": "⚡ 赛博霓虹",
    "forest": "🌿 森野绿",
    "light": "☀ 简约白",
    "sakura": "🌸 樱花粉",
}


def theme_names():
    """[(id, 中文名), ...]，供下拉框使用"""
    return [(tid, THEME_LABELS[tid]) for tid in THEME_ORDER]


def normalize_theme(tid):
    return tid if tid in THEMES else DEFAULT_THEME


def colors(tid):
    return dict(THEMES[normalize_theme(tid)])


def _make_palette(c):
    """让 delegate / 原生绘制的文字颜色也跟随主题"""
    p = QPalette()
    for role, key in (
        (QPalette.Window, "bg"),
        (QPalette.WindowText, "text"),
        (QPalette.Base, "panel"),
        (QPalette.AlternateBase, "tree_alt"),
        (QPalette.Text, "text"),
        (QPalette.Button, "panel2"),
        (QPalette.ButtonText, "text"),
        (QPalette.ToolTipBase, "panel2"),
        (QPalette.ToolTipText, "text"),
        (QPalette.Highlight, "sel_bg"),
        (QPalette.HighlightedText, "sel_text"),
        (QPalette.Link, "accent"),
    ):
        p.setColor(role, QColor(c[key]))

    try:  # Qt 5.12+
        p.setColor(QPalette.PlaceholderText, QColor(c["subtext"]))
    except AttributeError:
        pass

    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(c["subtext"]))
    p.setColor(QPalette.Disabled, QPalette.Highlight, QColor(c["hover"]))
    p.setColor(QPalette.Disabled, QPalette.HighlightedText, QColor(c["subtext"]))
    return p


QSS_TEMPLATE = """
* { outline: none; }

QWidget {
    background-color: %(bg)s;
    color: %(text)s;
}
QMainWindow, QDialog { background-color: %(bg)s; }

QLabel { background: transparent; color: %(text)s; }
QLabel#hint { color: %(subtext)s; }
QLabel#panelTitle { color: %(text)s; font-weight: 700; font-size: 14px; padding: 2px 4px; }

QWidget#toolbar { background-color: %(panel)s; border-bottom: 1px solid %(border)s; }
QWidget#topBar { background-color: %(panel)s; border-bottom: 1px solid %(border)s; }
QWidget#titleRow { background-color: %(panel)s; border-bottom: 1px solid %(border)s; }

QPushButton {
    background-color: %(panel2)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(radius)spx;
    padding: 5px 12px;
}
QPushButton:hover { background-color: %(hover)s; border-color: %(accent)s; }
QPushButton:pressed { background-color: %(accent)s; color: %(accent_text)s; }
QPushButton:checked { background-color: %(accent)s; color: %(accent_text)s; border-color: %(accent)s; }
QPushButton:disabled { color: %(subtext)s; background-color: %(panel)s; }

QPushButton#accentBtn {
    background-color: %(accent)s;
    color: %(accent_text)s;
    border: 1px solid %(accent)s;
    font-weight: 600;
}
QPushButton#accentBtn:hover { background-color: %(accent2)s; border-color: %(accent2)s; }

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: %(input_bg)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(radius)spx;
    padding: 4px 8px;
    selection-background-color: %(accent)s;
    selection-color: %(accent_text)s;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid %(accent)s;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: %(subtext)s; }

QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background-color: %(panel)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    outline: 0;
    selection-background-color: %(sel_bg)s;
    selection-color: %(sel_text)s;
}
QComboBox QAbstractItemView::item { padding: 5px 8px; }

QCheckBox { spacing: 8px; background: transparent; color: %(text)s; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1px solid %(border)s;
    border-radius: 4px;
    background-color: %(input_bg)s;
}
QCheckBox::indicator:hover { border-color: %(accent)s; }
QCheckBox::indicator:checked { background-color: %(accent)s; border-color: %(accent)s; }

QSlider::groove:horizontal { height: 6px; background: %(panel2)s; border-radius: 3px; }
QSlider::sub-page:horizontal { background: %(accent)s; border-radius: 3px; }
QSlider::handle:horizontal {
    width: 14px; margin: -5px 0;
    border-radius: 7px; border: none; background: %(accent)s;
}
QSlider::handle:horizontal:hover { background: %(accent2)s; }

QTreeWidget, QTreeView {
    background-color: %(panel)s;
    alternate-background-color: %(tree_alt)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(radius)spx;
    show-decoration-selected: 1;
}
QTreeWidget::item { padding: 2px 0; border: none; }
QTreeWidget::item:hover { background-color: %(hover)s; }
QTreeWidget::item:selected { background-color: %(sel_bg)s; color: %(sel_text)s; }

QHeaderView::section {
    background-color: %(header_bg)s;
    color: %(header_text)s;
    border: none;
    border-right: 1px solid %(border)s;
    border-bottom: 1px solid %(border)s;
    padding: 6px 8px;
    font-weight: 600;
}

QTabWidget::pane {
    border: 1px solid %(border)s;
    border-radius: %(radius)spx;
    background-color: %(panel)s;
}
QTabBar::tab {
    background: transparent;
    color: %(subtext)s;
    padding: 7px 14px;
    margin-right: 3px;
    border: 1px solid transparent;
    border-top-left-radius: %(radius)spx;
    border-top-right-radius: %(radius)spx;
}
QTabBar::tab:hover { color: %(text)s; background: %(hover)s; }
QTabBar::tab:selected {
    color: %(accent)s;
    background: %(panel)s;
    border: 1px solid %(border)s;
    border-bottom: 2px solid %(accent)s;
}

QTextEdit {
    background-color: %(panel)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(radius)spx;
    padding: 6px;
    selection-background-color: %(accent)s;
    selection-color: %(accent_text)s;
}

QSplitter::handle { background-color: %(border)s; }
QSplitter::handle:horizontal { width: 3px; }
QSplitter::handle:vertical { height: 3px; }
QSplitter::handle:hover { background-color: %(accent)s; }

QStatusBar {
    background-color: %(panel)s;
    color: %(subtext)s;
    border-top: 1px solid %(border)s;
}
QStatusBar::item { border: none; }
QStatusBar QLabel { color: %(subtext)s; }

QScrollBar:vertical { background: transparent; width: 12px; margin: 0; }
QScrollBar::handle:vertical { background: %(scroll)s; min-height: 28px; border-radius: 6px; }
QScrollBar::handle:vertical:hover { background: %(accent)s; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 0; }
QScrollBar::handle:horizontal { background: %(scroll)s; min-width: 28px; border-radius: 6px; }
QScrollBar::handle:horizontal:hover { background: %(accent)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; background: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QMenu {
    background-color: %(panel)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(radius)spx;
    padding: 6px;
}
QMenu::item { padding: 6px 28px 6px 14px; border-radius: 6px; }
QMenu::item:selected { background-color: %(sel_bg)s; color: %(sel_text)s; }
QMenu::item:disabled { color: %(subtext)s; }
QMenu::separator { height: 1px; background: %(border)s; margin: 4px 8px; }

QToolTip {
    background-color: %(panel2)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: 4px;
    padding: 4px 6px;
}
"""


def build_qss(c):
    return QSS_TEMPLATE % c


def apply_theme(app, tid=None):
    """应用主题，返回实际生效的主题 id"""
    tid = normalize_theme(tid)
    if app is None:
        return tid
    c = THEMES[tid]
    app.setStyle("Fusion")  # QSS 在 Fusion 下表现最一致
    app.setFont(QFont("Microsoft YaHei UI", 9))
    app.setPalette(_make_palette(c))
    app.setStyleSheet(build_qss(c))
    return tid

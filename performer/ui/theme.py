"""Temas claro e escuro. Cores definidas uma única vez como tokens."""
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette

DARK = {
    "bg": "#111317",
    "sidebar": "#0b0d10",
    "surface": "#1a1d23",
    "surface_hover": "#232730",
    "border": "#2a2f38",
    "text": "#e7e9ec",
    "muted": "#959ca6",
    "accent": "#e5484d",
    "accent_hover": "#f05a5f",
    "accent_text": "#ffffff",
    "ok": "#3dd68c",
    "warn": "#f5a524",
}

LIGHT = {
    "bg": "#f6f7f9",
    "sidebar": "#ffffff",
    "surface": "#ffffff",
    "surface_hover": "#eef0f3",
    "border": "#dde1e6",
    "text": "#16181d",
    "muted": "#5f6773",
    "accent": "#d4343a",
    "accent_hover": "#bb2a30",
    "accent_text": "#ffffff",
    "ok": "#18794e",
    "warn": "#ad5700",
}


def system_is_dark() -> bool:
    return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


def resolve(theme: str) -> dict:
    if theme == "dark":
        return DARK
    if theme == "light":
        return LIGHT
    return DARK if system_is_dark() else LIGHT


def stylesheet(c: dict) -> str:
    return f"""
    QWidget {{ background: {c['bg']}; color: {c['text']}; font-size: 10pt; }}
    QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px; }}

    #sidebar {{ background: {c['sidebar']}; border-right: 1px solid {c['border']}; }}
    #sidebar QLabel, #sidebar QListWidget {{ background: transparent; }}
    #brand {{ font-size: 13pt; font-weight: 700; }}
    #brandSub {{ color: {c['accent']}; font-size: 9pt; font-weight: 600; letter-spacing: 2px; }}

    #nav {{ border: none; outline: none; }}
    #nav::item {{ padding: 9px 12px; border-radius: 6px; margin: 1px 0; color: {c['muted']}; }}
    #nav::item:hover {{ background: {c['surface_hover']}; color: {c['text']}; }}
    #nav::item:selected {{ background: {c['surface_hover']}; color: {c['text']};
                           border-left: 3px solid {c['accent']}; }}

    #updateBar {{ background: {c['surface']}; border-bottom: 2px solid {c['accent']}; }}
    #updateBar QLabel {{ background: transparent; font-weight: 600; }}
    #bigValue {{ font-size: 20pt; font-weight: 700; background: transparent; }}
    QLabel#banner {{ padding: 10px 14px; }}
    #pageTitle {{ font-size: 18pt; font-weight: 700; }}
    #muted {{ color: {c['muted']}; }}
    #badgeAdmin {{ color: {c['ok']}; font-weight: 600; }}
    #badgeUser {{ color: {c['warn']}; font-weight: 600; }}

    #card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; }}
    #card QLabel, #cardRow {{ background: transparent; }}
    #banner {{ background: {c['surface']}; border: 1px solid {c['ok']}; border-radius: 8px; }}
    #banner QLabel {{ background: transparent; }}
    #cardTitle {{ font-size: 11pt; font-weight: 600; }}

    QPushButton {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px;
                   padding: 7px 14px; }}
    QPushButton:hover {{ background: {c['surface_hover']}; }}
    QPushButton#newMode {{ background: transparent; border: 2px dashed {c['border']}; border-radius: 10px;
                           color: {c['muted']}; font-size: 11pt; }}
    QPushButton#newMode:hover {{ border-color: {c['accent']}; color: {c['text']}; }}
    QToolButton#cardMenu {{ background: transparent; border: none; color: {c['muted']}; font-size: 14pt;
                            padding: 0 6px; }}
    QToolButton#cardMenu:hover {{ color: {c['text']}; }}
    QToolButton#cardMenu::menu-indicator {{ image: none; }}
    QPushButton#primary {{ background: {c['accent']}; color: {c['accent_text']}; border: none; font-weight: 600; }}
    QPushButton#primary:hover {{ background: {c['accent_hover']}; }}

    QComboBox {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px;
                 padding: 6px 10px; min-width: 180px; }}
    QComboBox:hover {{ border-color: {c['accent']}; }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['border']};
                                   selection-background-color: {c['accent']};
                                   selection-color: {c['accent_text']}; }}
    QLineEdit {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px;
                 padding: 7px 10px; }}
    QLineEdit:focus {{ border-color: {c['accent']}; }}

    QTableView {{ background: {c['surface']}; alternate-background-color: {c['bg']};
                  border: 1px solid {c['border']}; border-radius: 8px;
                  selection-background-color: {c['accent']}; selection-color: {c['accent_text']}; }}
    QTableView::item {{ padding: 4px 8px; border: none; }}
    QHeaderView::section {{ background: {c['surface']}; color: {c['muted']}; border: none;
                            border-bottom: 1px solid {c['border']}; padding: 8px; font-weight: 600; }}
    QHeaderView::section:hover {{ color: {c['text']}; }}
    QTableCornerButton::section {{ background: {c['surface']}; border: none; }}

    QListWidget {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 4px; }}
    QListWidget::item {{ padding: 5px 6px; border-radius: 4px; }}
    QListWidget::item:hover {{ background: {c['surface_hover']}; }}
    QCheckBox {{ spacing: 8px; background: transparent; }}
    QCheckBox::indicator, QListWidget::indicator, QTableView::indicator, QTreeWidget::indicator {{
        width: 16px; height: 16px; border-radius: 4px; border: 1px solid {c['muted']}; background: {c['bg']}; }}
    QCheckBox::indicator:checked, QListWidget::indicator:checked, QTableView::indicator:checked,
    QTreeWidget::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
    QRadioButton {{ spacing: 8px; background: transparent; }}
    QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px; border: 1px solid {c['muted']};
                               background: {c['bg']}; }}
    QRadioButton::indicator:checked {{ background: {c['accent']}; border: 3px solid {c['bg']};
                                       outline: none; }}
    QRadioButton::indicator:checked:!disabled {{ border: 1px solid {c['accent']};
                                                 background: qradialgradient(cx:0.5, cy:0.5, radius:0.5,
                                                 fx:0.5, fy:0.5, stop:0 {c['accent']}, stop:0.55 {c['accent']},
                                                 stop:0.6 {c['bg']}, stop:1 {c['bg']}); }}
    QRadioButton:disabled {{ color: {c['muted']}; }}
    QSlider::groove:horizontal {{ height: 4px; background: {c['border']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 14px; margin: -6px 0; border-radius: 7px; background: {c['accent']}; }}
    QPushButton#chip {{ border-radius: 14px; padding: 5px 14px; color: {c['muted']}; }}
    QPushButton#chip:checked {{ background: {c['accent']}; color: {c['accent_text']}; border-color: {c['accent']};
                                font-weight: 600; }}
    QPushButton#linkButton {{ background: transparent; border: none; color: {c['muted']}; padding: 4px 8px;
                               text-decoration: underline; }}
    QPushButton#linkButton:hover {{ color: {c['text']}; }}
    #tile {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; }}
    #tile QLabel {{ background: transparent; }}
    #heroOk {{ font-size: 16pt; font-weight: 700; color: {c['ok']}; }}
    #heroWarn {{ font-size: 16pt; font-weight: 700; color: {c['warn']}; }}
    QTreeWidget::indicator:indeterminate {{ background: {c['surface_hover']}; border-color: {c['accent']}; }}
    QTreeWidget::indicator:disabled {{ background: {c['surface']}; border: 1px dashed {c['border']}; }}
    QTreeWidget {{ background: {c['surface']}; alternate-background-color: {c['bg']};
                   border: 1px solid {c['border']}; border-radius: 8px; }}
    QTreeWidget::item {{ padding: 3px 4px; }}
    QTreeWidget::item:disabled {{ color: {c['muted']}; }}
    QPlainTextEdit {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px; }}
    QProgressBar#busyBar {{ background: {c['surface']}; border: none; border-radius: 2px; }}
    QProgressBar#busyBar::chunk {{ background: {c['accent']}; border-radius: 2px; }}
    QCheckBox::indicator:disabled, QCheckBox::indicator:checked:disabled {{ background: {c['surface']};
                                                                            border: 1px dashed {c['border']}; }}
    QCheckBox:disabled {{ color: {c['muted']}; }}
    QTabWidget::pane {{ border: none; }}
    QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 8px 16px; margin-right: 4px;
                    border-bottom: 2px solid transparent; font-weight: 600; }}
    QTabBar::tab:hover {{ color: {c['text']}; }}
    QTabBar::tab:selected {{ color: {c['text']}; border-bottom: 2px solid {c['accent']}; }}
    QScrollArea {{ background: transparent; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}

    QMenu {{ background: {c['surface']}; border: 1px solid {c['border']}; padding: 4px; }}
    QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {c['accent']}; color: {c['accent_text']}; }}
    QMenu::item:disabled {{ color: {c['muted']}; }}
    QPushButton:disabled {{ color: {c['muted']}; }}
    QPushButton#primary:disabled {{ background: {c['border']}; color: {c['muted']}; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; }}
    QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 5px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    """


current = DARK  # paleta em uso, para widgets que pintam cores próprias
SCALES = {"normal": 1.0, "large": 1.15, "xlarge": 1.3}
scale = 1.0  # tamanho do texto escolhido em Configurações
_last = "system"


def scaled(css: str, factor: float) -> str:
    """Multiplica todos os tamanhos de fonte (em pt) da folha de estilo."""
    if factor == 1.0:
        return css
    return re.sub(r"(\d+(?:\.\d+)?)pt", lambda m: f"{float(m.group(1)) * factor:.1f}pt", css)


def set_text_size(app, size: str):
    global scale
    scale = SCALES.get(size, 1.0)
    apply(app, _last)


def apply(app, theme: str):
    global current, _last
    _last = theme
    c = current = resolve(theme)
    pal = QPalette()
    for role, key in (
        (QPalette.Window, "bg"), (QPalette.Base, "surface"), (QPalette.AlternateBase, "surface_hover"),
        (QPalette.Text, "text"), (QPalette.WindowText, "text"), (QPalette.Button, "surface"),
        (QPalette.ButtonText, "text"), (QPalette.Highlight, "accent"),
        (QPalette.HighlightedText, "accent_text"), (QPalette.ToolTipBase, "surface"),
        (QPalette.ToolTipText, "text"), (QPalette.PlaceholderText, "muted"),
    ):
        pal.setColor(role, QColor(c[key]))
    app.setPalette(pal)
    app.setStyleSheet(scaled(stylesheet(c), scale))

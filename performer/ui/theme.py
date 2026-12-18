"""Temas claro e escuro. Cores definidas uma única vez como tokens.

Estilo "painel de dados" (Data-Dense Dashboard): superfícies neutras em ardósia, bordas finas de 1 px,
vermelho da marca só onde importa e destaques em tons suaves. Contraste de texto ≥ 4,5:1 nos dois temas
(inclusive texto branco sobre o vermelho dos botões).
"""
import os
import re
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette

DARK = {
    "bg": "#0f1217",
    "sidebar": "#0b0e12",
    "surface": "#161a21",
    "surface_hover": "#1e232c",
    "border": "#262c36",
    "border_strong": "#363e4b",
    "text": "#e6eaf0",
    "muted": "#9aa4b2",
    "accent": "#d63a40",        # fundo dos botões (texto branco 4,6:1)
    "accent_hover": "#c93338",
    "accent_fg": "#f26468",     # vermelho usado como texto sobre os cartões (5,7:1)
    "accent_soft": "rgba(214, 58, 64, 0.16)",
    "accent_text": "#ffffff",
    "ok": "#3dd68c",
    "warn": "#f5a524",
}

LIGHT = {
    "bg": "#f5f7fa",
    "sidebar": "#ffffff",
    "surface": "#ffffff",
    "surface_hover": "#eef1f5",
    "border": "#dde2e8",
    "border_strong": "#c3cad4",
    "text": "#141a22",
    "muted": "#5b6573",
    "accent": "#d4343a",
    "accent_hover": "#bb2a30",
    "accent_fg": "#c42f35",
    "accent_soft": "rgba(212, 52, 58, 0.10)",
    "accent_text": "#ffffff",
    "ok": "#18794e",
    "warn": "#ad5700",
}

ASSETS = Path(os.environ.get("LOCALAPPDATA", ".")) / "StrikerCSBR" / "Performer" / "ui-assets"


def system_is_dark() -> bool:
    return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


def resolve(theme: str) -> dict:
    if theme == "dark":
        return DARK
    if theme == "light":
        return LIGHT
    return DARK if system_is_dark() else LIGHT


def fonts() -> tuple[str, str]:
    """(texto, títulos): Segoe UI Variable no Windows 11 (build 22000+, que sempre a traz); Segoe UI no 10.
    Decide pela versão do Windows: listar todas as fontes instaladas custava ~0,6 s ao abrir."""
    try:
        win11 = sys.getwindowsversion().build >= 22000
    except AttributeError:
        win11 = False
    if win11:
        return "Segoe UI Variable Text", "Segoe UI Variable Display"
    return "Segoe UI", "Segoe UI"


def stylesheet(c: dict) -> str:
    from performer.ui.glyphs import asset_file
    check = asset_file("check", c["accent_text"], ASSETS)
    _, display = fonts()
    return f"""
    QWidget {{ background: {c['bg']}; color: {c['text']}; font-size: 10pt; }}
    QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border_strong']};
                padding: 6px 8px; border-radius: 6px; }}

    /* ---------- menu lateral ---------- */
    #sidebar {{ background: {c['sidebar']}; border-right: 1px solid {c['border']}; }}
    #sidebar QLabel, #sidebar QListWidget {{ background: transparent; }}
    #brand {{ font-family: "{display}"; font-size: 14pt; font-weight: 700; }}
    #brandSub {{ color: {c['accent_fg']}; font-size: 8.5pt; font-weight: 700; letter-spacing: 3px; }}
    #nav {{ border: none; outline: none; }}
    #nav::item {{ padding: 9px 10px; border-radius: 8px; margin: 1px 0; color: {c['muted']};
                  border-left: 3px solid transparent; }}
    #nav::item:hover {{ background: {c['surface_hover']}; color: {c['text']}; }}
    #nav::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; font-weight: 600;
                           border-left: 3px solid {c['accent']}; }}
    #badgeAdmin {{ color: {c['ok']}; font-weight: 600; }}
    #badgeUser {{ color: {c['warn']}; font-weight: 600; }}

    /* ---------- cabeçalho das abas e textos ---------- */
    #pageTitle {{ font-family: "{display}"; font-size: 20pt; font-weight: 600; }}
    #cardTitle {{ font-family: "{display}"; font-size: 11.5pt; font-weight: 600; }}
    #bigValue {{ font-family: "{display}"; font-size: 22pt; font-weight: 600; background: transparent; }}
    #muted {{ color: {c['muted']}; }}
    #updateBar {{ background: {c['surface']}; border-bottom: 2px solid {c['accent']}; }}
    #updateBar QLabel {{ background: transparent; font-weight: 600; }}

    /* ---------- cartões ---------- */
    #card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px; }}
    #card QLabel, #cardRow {{ background: transparent; }}
    #tile {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px; }}
    #tile:hover {{ border-color: {c['border_strong']}; }}
    #tile QLabel {{ background: transparent; }}
    #banner {{ background: {c['surface']}; border: 1px solid {c['border']}; border-left: 3px solid {c['ok']};
               border-radius: 10px; }}
    #banner QLabel {{ background: transparent; }}
    QLabel#banner {{ padding: 10px 14px; }}
    #heroOk {{ font-family: "{display}"; font-size: 17pt; font-weight: 600; color: {c['ok']}; }}
    #heroWait {{ font-family: "{display}"; font-size: 17pt; font-weight: 600; color: {c['muted']}; }}
    #heroWarn {{ font-family: "{display}"; font-size: 17pt; font-weight: 600; color: {c['warn']}; }}

    /* ---------- botões ---------- */
    QPushButton {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px;
                   padding: 7px 14px; }}
    QPushButton:hover {{ background: {c['surface_hover']}; border-color: {c['border_strong']}; }}
    QPushButton:pressed {{ background: {c['border']}; }}
    QPushButton:focus {{ border: 2px solid {c['accent_fg']}; padding: 6px 13px; }}
    QPushButton:disabled {{ color: {c['muted']}; background: {c['surface']}; border-color: {c['border']}; }}
    QPushButton#primary {{ background: {c['accent']}; color: {c['accent_text']}; border: 1px solid {c['accent']};
                           font-weight: 600; }}
    QPushButton#primary:hover {{ background: {c['accent_hover']}; border-color: {c['accent_hover']}; }}
    QPushButton#primary:focus {{ border: 2px solid {c['text']}; }}
    QPushButton#primary:disabled {{ background: {c['border']}; border-color: {c['border']}; color: {c['muted']}; }}
    QPushButton#chip {{ border-radius: 15px; padding: 5px 14px; color: {c['muted']}; background: transparent; }}
    QPushButton#chip:hover {{ color: {c['text']}; border-color: {c['border_strong']}; }}
    QPushButton#chip:checked {{ background: {c['accent_soft']}; color: {c['accent_fg']};
                                border: 1px solid {c['accent']}; font-weight: 600; }}
    QPushButton#linkButton {{ background: transparent; border: none; color: {c['muted']}; padding: 4px 8px;
                              text-decoration: underline; }}
    QPushButton#linkButton:hover {{ color: {c['text']}; }}
    QPushButton#linkButton:focus {{ border: none; color: {c['accent_fg']}; }}
    QPushButton#newMode {{ background: transparent; border: 2px dashed {c['border_strong']}; border-radius: 12px;
                           color: {c['muted']}; font-size: 11pt; }}
    QPushButton#newMode:hover {{ border-color: {c['accent']}; color: {c['text']}; }}
    QToolButton#cardMenu {{ background: transparent; border: none; color: {c['muted']}; font-size: 14pt;
                            padding: 0 6px; }}
    QToolButton#cardMenu:hover {{ color: {c['text']}; }}
    QToolButton#cardMenu::menu-indicator {{ image: none; }}

    /* ---------- campos ---------- */
    QComboBox {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px;
                 padding: 6px 10px; min-width: 180px; }}
    QComboBox:hover {{ border-color: {c['border_strong']}; }}
    QComboBox:focus {{ border: 1px solid {c['accent_fg']}; }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['border_strong']};
                                   outline: none; selection-background-color: {c['accent_soft']};
                                   selection-color: {c['text']}; }}
    QLineEdit {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px;
                 padding: 7px 10px; }}
    QLineEdit:hover {{ border-color: {c['border_strong']}; }}
    QLineEdit:focus {{ border-color: {c['accent_fg']}; }}

    /* ---------- tabelas e listas ---------- */
    QTableView {{ background: {c['surface']}; alternate-background-color: {c['bg']};
                  border: 1px solid {c['border']}; border-radius: 10px; outline: none;
                  selection-background-color: {c['accent_soft']}; selection-color: {c['text']}; }}
    QTableView::item {{ padding: 4px 8px; border: none; }}
    QTableView::item:hover {{ background: {c['surface_hover']}; }}
    QTableView::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
    QHeaderView::section {{ background: {c['surface']}; color: {c['muted']}; border: none;
                            border-bottom: 1px solid {c['border']}; padding: 9px 8px; font-weight: 600;
                            font-size: 9pt; }}
    QHeaderView::section:hover {{ color: {c['text']}; }}
    QTableCornerButton::section {{ background: {c['surface']}; border: none; }}
    QListWidget {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 4px;
                   outline: none; }}
    QListWidget::item {{ padding: 5px 6px; border-radius: 6px; }}
    QListWidget::item:hover {{ background: {c['surface_hover']}; }}
    QTreeWidget {{ background: {c['surface']}; alternate-background-color: {c['bg']};
                   border: 1px solid {c['border']}; border-radius: 10px; outline: none; }}
    QTreeWidget::item {{ padding: 3px 4px; }}
    QTreeWidget::item:hover {{ background: {c['surface_hover']}; }}
    QTreeWidget::item:disabled {{ color: {c['muted']}; }}
    QPlainTextEdit {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; }}

    /* ---------- caixas de marcar e opções ---------- */
    QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
    QCheckBox::indicator, QListWidget::indicator, QTableView::indicator, QTreeWidget::indicator {{
        width: 16px; height: 16px; border-radius: 5px; border: 1px solid {c['border_strong']};
        background: {c['bg']}; }}
    QCheckBox::indicator:hover, QTableView::indicator:hover {{ border-color: {c['muted']}; }}
    QCheckBox::indicator:checked, QListWidget::indicator:checked, QTableView::indicator:checked,
    QTreeWidget::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']};
                                      image: url("{check}"); }}
    QTreeWidget::indicator:indeterminate {{ background: {c['accent_soft']}; border-color: {c['accent']}; }}
    QTreeWidget::indicator:disabled, QCheckBox::indicator:disabled, QCheckBox::indicator:checked:disabled {{
        background: {c['surface']}; border: 1px dashed {c['border']}; image: none; }}
    QCheckBox:disabled, QRadioButton:disabled {{ color: {c['muted']}; }}
    QCheckBox:focus, QRadioButton:focus {{ color: {c['accent_fg']}; }}
    QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px; border: 1px solid {c['border_strong']};
                               background: {c['bg']}; }}
    QRadioButton::indicator:checked {{ border: 1px solid {c['accent']};
                                       background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                                       stop:0 {c['accent']}, stop:0.5 {c['accent']}, stop:0.56 {c['bg']},
                                       stop:1 {c['bg']}); }}
    QSlider::groove:horizontal {{ height: 4px; background: {c['border']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 16px; margin: -6px 0; border-radius: 8px; background: {c['text']};
                                  border: 2px solid {c['accent']}; }}

    /* ---------- abas internas, barras de progresso, menus, rolagem ---------- */
    QTabWidget::pane {{ border: none; }}
    QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 8px 16px; margin-right: 4px;
                    border-bottom: 2px solid transparent; font-weight: 600; }}
    QTabBar::tab:hover {{ color: {c['text']}; }}
    QTabBar::tab:selected {{ color: {c['text']}; border-bottom: 2px solid {c['accent']}; }}
    QProgressBar {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px;
                    text-align: center; color: {c['text']}; }}
    QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}
    QProgressBar#busyBar {{ background: {c['surface']}; border: none; border-radius: 2px; }}
    QProgressBar#busyBar::chunk {{ background: {c['accent']}; border-radius: 2px; }}
    QScrollArea {{ background: transparent; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QMenu {{ background: {c['surface']}; border: 1px solid {c['border_strong']}; padding: 4px; border-radius: 8px; }}
    QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
    QMenu::item:disabled {{ color: {c['muted']}; }}
    QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 8px; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle {{ background: {c['border_strong']}; border-radius: 4px; min-height: 30px; min-width: 30px; }}
    QScrollBar::handle:hover {{ background: {c['muted']}; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
        height: 0; width: 0; background: transparent; }}
    """


class _Notifier(QObject):
    changed = Signal()


notifier = _Notifier()  # quem pinta cores próprias (ícones) se repinta quando o tema muda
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
    text_font, _ = fonts()
    font = QFont(text_font)
    font.setPointSizeF(10)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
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
    notifier.changed.emit()

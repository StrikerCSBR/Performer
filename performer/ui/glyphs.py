"""Ícones de contorno em SVG (traço 1.75, cantos arredondados), desenhados para o Performer.

Substituem emojis na interface: ficam nítidos em qualquer escala do Windows e assumem a cor do tema.
"""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

# Só o "miolo" de cada ícone (24x24). O contorno, a cor e a espessura vêm de _svg().
PATHS = {
    # menu lateral
    "home": '<path d="M3.5 10.5 12 3.8l8.5 6.7V19a1.5 1.5 0 0 1-1.5 1.5h-4.2v-5.8H9.2v5.8H5A1.5 1.5 0 0 1 3.5 19z"/>',
    "programs": '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/>'
                '<rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>',
    "modes": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2.2"/><circle cx="9" cy="17" r="2.2"/>',
    "health": '<path d="M12 20.2s-7.5-4.6-7.5-10.4A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 7.5 2.8c0 5.8-7.5 10.4-7.5 10.4z"/>'
              '<path d="M7.8 12.5h2.4l1.2-2.4 1.9 4.6 1.3-2.2h1.6"/>',
    "hardware": '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/>'
                '<path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>',
    "startup": '<path d="M12 3.5v7.5"/><path d="M6.6 6.9a7.5 7.5 0 1 0 10.8 0"/>',
    "monitor": '<path d="M3 12.5h3.6l2.6-6.5 4.4 12 2.6-5.5H21"/>',
    "cleanup": '<path d="M12 3.5l1.7 4.8 4.8 1.7-4.8 1.7L12 16.5l-1.7-4.8L5.5 10l4.8-1.7z"/>'
               '<path d="M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z"/>',
    "settings": '<circle cx="12" cy="12" r="3.2"/>'
                '<path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.8 1.8M16.7 16.7l1.8 1.8'
                'M5.5 18.5l1.8-1.8M16.7 7.3l1.8-1.8"/><circle cx="12" cy="12" r="6.6"/>',
    # estados
    "ok": '<circle cx="12" cy="12" r="8.5"/><path d="M8.3 12.3l2.5 2.5 5-5.2"/>',
    "warn": '<path d="M12 4.2 21 19.5H3z"/><path d="M12 10v4.2M12 16.9v.1"/>',
    "bad": '<circle cx="12" cy="12" r="8.5"/><path d="M9.2 9.2l5.6 5.6M14.8 9.2l-5.6 5.6"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.1"/>',
    "wait": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "ignored": '<path d="M6.5 17h11l-1.5-2.2V11a4 4 0 0 0-1.4-3.1M9.2 6.6A4 4 0 0 0 8 9.5v5.3"/>'
               '<path d="M10.3 19.5a1.9 1.9 0 0 0 3.4 0M4 4l16 16"/>',
    "shield": '<path d="M12 3.5 19 6v5.6c0 4.4-3 7.6-7 8.9-4-1.3-7-4.5-7-8.9V6z"/>',
    # atalhos
    "screen": '<rect x="3" y="4.5" width="18" height="12" rx="1.8"/><path d="M8.5 20h7M12 16.5V20"/>',
    "broom": '<path d="M14.5 3.5l-4 8"/><path d="M6 11.5h9l1.2 8.5H4.8z"/><path d="M8.5 15v4.5M12.5 15v4.5"/>',
    "stethoscope": '<path d="M6 3.5v5a4.5 4.5 0 0 0 9 0v-5"/><path d="M10.5 13v2.5a4 4 0 0 0 8 0V13"/>'
                   '<circle cx="18.5" cy="11" r="2"/>',
    "check": '<path d="M5.5 12.5l4.2 4.2 8.8-9"/>',
}


def _svg(name: str, color: str, stroke: float = 1.75) -> bytes:
    body = PATHS[name]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>').encode()


@lru_cache(maxsize=512)
def pixmap(name: str, color: str, size: int = 18, stroke: float = 1.75) -> QPixmap:
    """Ícone desenhado na resolução real da tela (nítido em 100%, 150%, 200%...)."""
    app = QApplication.instance()
    ratio = app.devicePixelRatio() if app else 1.0
    px = QPixmap(round(size * ratio), round(size * ratio))
    px.fill(Qt.transparent)
    renderer = QSvgRenderer(QByteArray(_svg(name, color, stroke)))
    painter = QPainter(px)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter, QRectF(0, 0, px.width(), px.height()))
    painter.end()
    px.setDevicePixelRatio(ratio)
    return px


def icon(name: str, color: str, selected: str | None = None, size: int = 18) -> QIcon:
    """QIcon com uma cor normal e (opcional) outra quando o item está selecionado."""
    ic = QIcon()
    ic.addPixmap(pixmap(name, color, size), QIcon.Normal)
    if selected:
        ic.addPixmap(pixmap(name, selected, size), QIcon.Selected)
        ic.addPixmap(pixmap(name, selected, size), QIcon.Active)
    return ic


def asset_file(name: str, color: str, folder: Path) -> str:
    """Grava o SVG num arquivo (a folha de estilo do Qt só aceita imagens por caminho) e devolve o caminho."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}-{color.lstrip('#')}.svg"
    if not path.exists():
        path.write_bytes(_svg(name, color, 2.4))
    return path.as_posix()

"""Ícones de programas carregados aos poucos, sem travar a janela.

O Windows extrai o ícone de cada .exe na hora de desenhar a lista — dezenas de uma vez travavam a
troca de abas. Aqui a lista aparece na hora com um ícone padrão e os ícones reais chegam em lotes
pequenos, nos momentos ociosos. O cache é compartilhado entre as abas (Programas, Inicialização...).
"""
import os

from PySide6.QtCore import QFileInfo, QObject, QSize, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QFileIconProvider

PER_TICK = 3


class IconLoader(QObject):
    loaded = Signal()

    def __init__(self):
        super().__init__()
        self.provider = QFileIconProvider()
        self.cache: dict[str, QIcon] = {}
        self.queue: list[str] = []
        self.queued: set[str] = set()
        self.timer = QTimer(self, interval=15)
        self.timer.timeout.connect(self._tick)
        self._placeholders: dict[str, QIcon] = {}

    def placeholder(self, kind: str = "file") -> QIcon:
        if kind not in self._placeholders:
            kinds = {"file": QFileIconProvider.IconType.File, "computer": QFileIconProvider.IconType.Computer}
            self._placeholders[kind] = self.provider.icon(kinds.get(kind, QFileIconProvider.IconType.File))
        return self._placeholders[kind]

    def get(self, path: str, fallback: str = "file") -> QIcon:
        """Ícone do arquivo, se já carregado; senão, o padrão agora e o real em seguida."""
        if not path:
            return self.placeholder(fallback)
        icon = self.cache.get(path)
        if icon is not None:
            return icon
        if path not in self.queued:
            self.queued.add(path)
            self.queue.append(path)
            if not self.timer.isActive():
                self.timer.start()
        return self.placeholder(fallback)

    def _tick(self):
        ratio = QApplication.instance().devicePixelRatio() if QApplication.instance() else 1.0
        done = 0
        while self.queue and done < PER_TICK:
            path = self.queue.pop(0)
            if path.lower().endswith(".ico") and os.path.isfile(path):
                icon = QIcon(path)
            elif os.path.isfile(path):
                icon = self.provider.icon(QFileInfo(path))
            else:
                icon = self.placeholder()
            icon.pixmap(QSize(16, 16), ratio)  # extrai agora (aos poucos), não na hora de desenhar
            self.cache[path] = icon
            done += 1
        if done:
            self.loaded.emit()
        if not self.queue:
            self.timer.stop()


_loader: IconLoader | None = None


def loader() -> IconLoader:
    global _loader
    if _loader is None:
        _loader = IconLoader()
    return _loader

"""Ícones de programas carregados em segundo plano, sem travar a janela.

O Windows extrai o ícone de cada .exe (alguns demoram centenas de ms). Aqui a extração roda numa thread
própria com a função nativa (SHGetFileInfo); a janela recebe só a imagem pronta. Enquanto isso, a lista
mostra um ícone padrão. O cache é compartilhado entre as abas (Programas, Inicialização...).
"""
import ctypes
import os
import queue
import threading
from ctypes import wintypes

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QFileIconProvider

SHGFI_ICON, SHGFI_LARGEICON = 0x100, 0x0


class _SHFileInfo(ctypes.Structure):
    _fields_ = [("hIcon", wintypes.HICON), ("iIcon", ctypes.c_int), ("dwAttributes", wintypes.DWORD),
                ("szDisplayName", wintypes.WCHAR * 260), ("szTypeName", wintypes.WCHAR * 80)]


def _extract(path: str) -> QImage | None:
    """Ícone do arquivo como imagem (seguro fora da thread da janela)."""
    if path.lower().endswith(".ico"):
        img = QImage(path)
        return None if img.isNull() else img
    info = _SHFileInfo()
    shell32 = ctypes.windll.shell32
    shell32.SHGetFileInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(_SHFileInfo),
                                       wintypes.UINT, wintypes.UINT]
    shell32.SHGetFileInfoW.restype = ctypes.c_void_p
    if not shell32.SHGetFileInfoW(path, 0, ctypes.byref(info), ctypes.sizeof(info), SHGFI_ICON | SHGFI_LARGEICON):
        return None
    if not info.hIcon:
        return None
    try:
        img = QImage.fromHICON(info.hIcon)
    finally:
        ctypes.windll.user32.DestroyIcon(info.hIcon)
    return None if img.isNull() else img


class IconLoader(QObject):
    loaded = Signal()
    _ready = Signal(str, object)  # caminho, QImage (da thread para a janela)

    def __init__(self):
        super().__init__()
        self.provider = QFileIconProvider()
        self.cache: dict[str, QIcon] = {}
        self.queued: set[str] = set()
        self._jobs: queue.Queue = queue.Queue()
        self._placeholders: dict[str, QIcon] = {}
        self._ready.connect(self._store, Qt.QueuedConnection)
        self._batch = QTimer(self, singleShot=True, interval=60)  # junta avisos: a lista repinta uma vez
        self._batch.timeout.connect(self.loaded.emit)
        threading.Thread(target=self._work, daemon=True).start()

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
            self._jobs.put(path)
        return self.placeholder(fallback)

    def _work(self):
        ctypes.windll.ole32.CoInitialize(None)  # a função de ícones do Windows usa COM
        while True:
            path = self._jobs.get()
            try:
                img = _extract(path) if os.path.isfile(path) else None
            except OSError:
                img = None
            self._ready.emit(path, img)

    def _store(self, path: str, img):
        self.cache[path] = QIcon(QPixmap.fromImage(img)) if img is not None else self.placeholder()
        if not self._batch.isActive():
            self._batch.start()


_loader: IconLoader | None = None


def loader() -> IconLoader:
    global _loader
    if _loader is None:
        _loader = IconLoader()
    return _loader

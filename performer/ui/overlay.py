"""Monitor compacto (overlay): janelinha sempre visível com FPS, CPU, GPU, temperaturas e memória.

Aparece por cima de jogos em janela ou "tela cheia sem bordas" (o padrão da maioria dos jogos atuais).
Nada é injetado no jogo. Travado, os cliques passam através dele; destravado, dá para arrastar.
Atalho global: Ctrl+Shift+O mostra/esconde.
"""
import ctypes
import time
from ctypes import wintypes

import psutil
from PySide6.QtCore import QAbstractNativeEventFilter, QPoint, Qt, QThread, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QVBoxLayout, QWidget,
)

from performer.core import fps as fpsmod
from performer.core import monitor, sensors
from performer.core.i18n import tr
from performer.core.settings import OVERLAY_CORNERS, OVERLAY_ITEMS, TEXT_SIZES
from performer.core.tasks import track

HOTKEY_ID = 0x5046  # "PF"
MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x2, 0x4, 0x4000
VK_O = 0x4F
WM_HOTKEY = 0x0312
SIZES = {"normal": 11, "large": 14, "xlarge": 18}


class OverlayWorker(QThread):
    """Coleta leve, uma vez por segundo, só do que está marcado para exibir."""
    sampled = Signal(dict)

    def __init__(self, items):
        super().__init__()
        self.items = set(items)
        self._stop = False
        self.sampler = monitor.Sampler()
        need_sensors = self.items & {"cpu_temp", "gpu_temp", "gpu_clock", "gpu_power"}
        self.reader = sensors.SensorReader() if need_sensors else None
        self.fps = fpsmod.FpsReader() if "fps" in self.items else None

    def stop(self):
        self._stop = True

    def run(self):
        if self.reader:
            self.reader.start()
        if self.fps:
            self.fps.start()
        psutil.cpu_percent(None)
        try:
            while not self._stop:
                for _ in range(10):
                    if self._stop:
                        return
                    time.sleep(0.1)
                d = {"cpu": psutil.cpu_percent(None)}
                vm = psutil.virtual_memory()
                d["ram"] = (vm.used, vm.total)
                if self.items & {"gpu", "gpu_temp", "gpu_clock", "gpu_power", "vram"}:
                    g = self.sampler.gpu() or {}
                    if self.reader:
                        for k, v in sensors.gpu_extras(self.reader.latest).items():
                            if g.get(k) is None and v is not None:
                                g[k] = v
                    d["gpu"] = g
                if self.reader:
                    temps = [t for g in sensors.organize(self.reader.latest) if g["group"] == "cpu"
                             for _, t, _ in g["temps"]]
                    d["cpu_temp"] = max(temps) if temps else None
                if self.fps:
                    d["fps"], d["app"] = self.fps.fps()
                d["fps_state"] = fpsmod.state()
                self.sampled.emit(d)
        finally:
            if self.reader:
                self.reader.stop()
            if self.fps:
                self.fps.stop()


class OverlayWindow(QWidget):
    def __init__(self, settings):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus)
        self.settings = settings
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.worker = None
        self._drag = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.box = QLabel()
        self.box.setTextFormat(Qt.RichText)
        lay.addWidget(self.box)
        self.apply_settings()

    # ------------------------------------------------------------ aparência e posição

    def apply_settings(self):
        s = self.settings
        pt = SIZES.get(s.overlay_size, 11)
        self.box.setStyleSheet(
            f"background: rgba(12, 14, 18, 200); color: #f3f4f6; border-radius: 8px; padding: 8px 12px; "
            f"font-family: 'Segoe UI'; font-size: {pt}pt;")
        self.setWindowOpacity(s.overlay_opacity / 100)
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowTransparentForInput, s.overlay_locked)
        if was_visible:
            self.show()
        self.box.setText(self._html({}))
        self.adjustSize()
        self.place()
        if self.worker and set(self.worker.items) != set(s.overlay_items):
            self.stop_worker()
            self.start_worker()

    def place(self):
        corner = self.settings.overlay_corner
        geo = (QGuiApplication.primaryScreen() or QGuiApplication.screens()[0]).availableGeometry()
        self.adjustSize()
        m = 16
        if corner == "custom" and self.settings.overlay_pos is not None:
            pos = self.settings.overlay_pos
            if isinstance(pos, QPoint):
                self.move(pos)
                return
        x = geo.left() + m if "left" in corner or corner == "custom" else geo.right() - self.width() - m
        y = geo.top() + m if "top" in corner or corner == "custom" else geo.bottom() - self.height() - m
        self.move(x, y)

    # ------------------------------------------------------------ dados

    def start_worker(self):
        if self.worker:
            return
        self.worker = OverlayWorker(self.settings.overlay_items)
        self.worker.sampled.connect(self._update)
        track(self.worker).start()

    def stop_worker(self):
        if self.worker:
            self.worker.stop()
            self.worker.wait(3000)
            self.worker = None

    def showEvent(self, e):
        super().showEvent(e)
        self.start_worker()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.stop_worker()

    def toggle(self):
        self.setVisible(not self.isVisible())

    def _update(self, d):
        self.box.setText(self._html(d))
        old = self.size()
        self.adjustSize()
        if self.size() != old and self.settings.overlay_corner in ("top_right", "bottom_right", "bottom_left"):
            self.place()

    def _html(self, d: dict) -> str:
        items = self.settings.overlay_items
        lab = "color:#f87171; font-weight:700"
        warn = "color:#fbbf24"

        def val(text, hot=False):
            return f"<span style='{warn if hot else 'color:#f3f4f6'}; font-weight:600'>{text}</span>"

        rows = []
        if "fps" in items:
            f = d.get("fps")
            if d.get("fps_state") == "missing":
                shown = "n/d"
            elif d.get("fps_state") == "need_admin":
                shown = "adm"
            else:
                shown = f"{f:.0f}" if f else "—"
            rows.append(f"<span style='{lab}'>FPS</span> <span style='font-size:150%; font-weight:700'>{shown}</span>")
        cpu = []
        if "cpu" in items:
            cpu.append(val(f"{d['cpu']:.0f}%" if "cpu" in d else "—"))
        if "cpu_temp" in items:
            t = d.get("cpu_temp")
            cpu.append(val(f"{t:.0f} °C" if t else "— °C", bool(t and t >= 85)))
        if cpu:
            rows.append(f"<span style='{lab}'>CPU</span> " + " ".join(cpu))
        g = d.get("gpu") or {}
        gpu = []
        if "gpu" in items:
            gpu.append(val(f"{g['util']:.0f}%" if g.get("util") is not None else "—"))
        if "gpu_temp" in items:
            gpu.append(val(f"{g['temp']:.0f} °C" if g.get("temp") is not None else "— °C",
                           bool(g.get("temp") and g["temp"] >= 83)))
        if "gpu_clock" in items:
            gpu.append(val(f"{g['clock']:.0f} MHz" if g.get("clock") is not None else "— MHz"))
        if "gpu_power" in items:
            gpu.append(val(f"{g['power']:.0f} W" if g.get("power") is not None else "— W"))
        if gpu:
            rows.append(f"<span style='{lab}'>GPU</span> " + " ".join(gpu))
        if "vram" in items:
            used, total = g.get("vram_used"), g.get("vram_total")
            if g.get("shared") and used is not None:
                text = f"{used / 1024:.1f} GB"
            else:
                text = f"{used / 1024:.1f} / {total / 1024:.0f} GB" if used is not None and total else "—"
            rows.append(f"<span style='{lab}'>VRAM</span> {val(text)}")
        if "ram" in items:
            used, total = d.get("ram", (None, None))
            text = f"{used / 1024 ** 3:.1f} / {total / 1024 ** 3:.0f} GB" if used else "—"
            rows.append(f"<span style='{lab}'>RAM</span> {val(text)}")
        if "clock" in items:
            rows.append(val(time.strftime("%H:%M")))
        return "<br>".join(rows) if rows else f"<span style='{lab}'>Performer</span>"

    # ------------------------------------------------------------ arrastar (só destravado)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.settings.overlay_corner = "custom"
            self.settings.overlay_pos = self.pos()


class HotkeyFilter(QAbstractNativeEventFilter):
    """Recebe o atalho global (Ctrl+Shift+O), mesmo com o jogo em primeiro plano."""

    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.callback()
                return True, 0
        return False, 0


def register_hotkey(hwnd: int) -> bool:
    return bool(ctypes.windll.user32.RegisterHotKey(wintypes.HWND(hwnd), HOTKEY_ID,
                                                    MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, VK_O))


def unregister_hotkey(hwnd: int):
    ctypes.windll.user32.UnregisterHotKey(wintypes.HWND(hwnd), HOTKEY_ID)


class OverlayDialog(QDialog):
    """Escolha do que aparece no monitor compacto."""

    def __init__(self, parent, settings, overlay: OverlayWindow):
        super().__init__(parent)
        self.settings, self.overlay = settings, overlay
        self.setWindowTitle(tr("ovl.title"))
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(QLabel(tr("ovl.title"), objectName="cardTitle"))
        lay.addWidget(QLabel(tr("ovl.desc"), objectName="muted", wordWrap=True))

        lay.addWidget(QLabel(f"<b>{tr('ovl.show_what')}</b>"))
        grid = QGridLayout()
        self.boxes = {}
        chosen = settings.overlay_items
        for i, key in enumerate(OVERLAY_ITEMS):
            box = QCheckBox(tr(f"ovl.item.{key}"))
            box.setChecked(key in chosen)
            box.toggled.connect(self._save)
            self.boxes[key] = box
            grid.addWidget(box, i // 2, i % 2)
        lay.addLayout(grid)
        state = fpsmod.state()
        if state != "ok":
            lay.addWidget(QLabel("ℹ " + tr(f"ovl.fps.{state}"), objectName="muted", wordWrap=True))

        form = QFormLayout()
        self.corner = QComboBox()
        for c in OVERLAY_CORNERS:
            self.corner.addItem(tr(f"ovl.corner.{c}"), c)
        self.corner.setCurrentIndex(OVERLAY_CORNERS.index(settings.overlay_corner))
        self.size = QComboBox()
        for sz in TEXT_SIZES:
            self.size.addItem(tr(f"set.text.{sz}"), sz)
        self.size.setCurrentIndex(TEXT_SIZES.index(settings.overlay_size))
        self.opacity = QSlider(Qt.Horizontal)
        self.opacity.setRange(30, 100)
        self.opacity.setValue(settings.overlay_opacity)
        self.locked = QCheckBox(tr("ovl.locked"))
        self.locked.setChecked(settings.overlay_locked)
        self.locked.setToolTip(tr("ovl.locked.tip"))
        form.addRow(tr("ovl.corner"), self.corner)
        form.addRow(tr("ovl.size"), self.size)
        form.addRow(tr("ovl.opacity"), self.opacity)
        form.addRow("", self.locked)
        lay.addLayout(form)
        for w, sig in ((self.corner, self.corner.currentIndexChanged), (self.size, self.size.currentIndexChanged),
                       (self.opacity, self.opacity.valueChanged), (self.locked, self.locked.toggled)):
            sig.connect(self._save)
        lay.addWidget(QLabel("⌨ " + tr("ovl.hotkey"), objectName="muted", wordWrap=True))

        foot = QHBoxLayout()
        self.toggle_btn = QPushButton(objectName="primary")
        self.toggle_btn.clicked.connect(self._toggle)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.button(QDialogButtonBox.Close).setText(tr("common.close"))
        close.rejected.connect(self.reject)
        foot.addWidget(self.toggle_btn)
        foot.addStretch(1)
        foot.addWidget(close)
        lay.addLayout(foot)
        self._refresh_btn()

    def _save(self, *_):
        s = self.settings
        s.overlay_items = [k for k, b in self.boxes.items() if b.isChecked()]
        s.overlay_corner = self.corner.currentData()
        s.overlay_size = self.size.currentData()
        s.overlay_opacity = self.opacity.value()
        s.overlay_locked = self.locked.isChecked()
        self.overlay.apply_settings()

    def _toggle(self):
        self.overlay.toggle()
        self._refresh_btn()

    def _refresh_btn(self):
        self.toggle_btn.setText(tr("ovl.hide") if self.overlay.isVisible() else tr("ovl.show"))

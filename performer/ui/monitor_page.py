"""Aba Monitor: uso do sistema ao vivo, com gráficos simples e os processos que mais consomem."""
from collections import deque

from PySide6.QtCore import QPointF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    QHeaderView, QAbstractItemView,
)

from performer.core import monitor as mon
from performer.core.tasks import track
from performer.core.i18n import tr
from performer.ui import theme
from performer.ui.pages import BasePage
from performer.ui.programs_page import fixed_rows, human_size

HISTORY = 60  # segundos no gráfico


def rate(n: float) -> str:
    return f"{human_size(int(n))}/s" if n >= 1024 else f"{n:.0f} B/s"


class Sparkline(QWidget):
    """Gráfico de linha das últimas medições (0–100% ou escala automática)."""

    def __init__(self, fixed_max: float | None = 100.0):
        super().__init__()
        self.values = deque(maxlen=HISTORY)
        self.fixed_max = fixed_max
        self.setMinimumHeight(54)

    def push(self, v: float):
        self.values.append(max(0.0, float(v or 0)))
        self.update()

    def paintEvent(self, _):
        if len(self.values) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height() - 2
        top = self.fixed_max or max(max(self.values) * 1.2, 1.0)
        step = w / (HISTORY - 1)
        x0 = w - step * (len(self.values) - 1)
        pts = [QPointF(x0 + i * step, 1 + h - min(v, top) / top * h) for i, v in enumerate(self.values)]
        accent = QColor(theme.current["accent"])
        fill = QColor(accent)
        fill.setAlpha(45)
        path = QPainterPath(QPointF(pts[0].x(), h + 1))
        for pt in pts:
            path.lineTo(pt)
        path.lineTo(QPointF(pts[-1].x(), h + 1))
        p.fillPath(path, fill)
        p.setPen(QPen(accent, 1.6))
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)


class Tile(QFrame):
    def __init__(self, fixed_max=100.0):
        super().__init__(objectName="card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(4)
        self.title = QLabel(objectName="muted")
        self.value = QLabel(objectName="bigValue")
        self.detail = QLabel(objectName="muted", wordWrap=True)
        self.detail.setTextFormat(Qt.RichText)
        self.chart = Sparkline(fixed_max)
        for w in (self.title, self.value, self.detail, self.chart):
            lay.addWidget(w)


class MonitorWorker(QThread):
    sampled = Signal(dict)

    def __init__(self):
        super().__init__()
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        sampler = mon.Sampler()
        while not self._stop:
            start = mon.time.monotonic()
            try:
                self.sampled.emit(sampler.sample())
            except Exception:  # noqa: BLE001 — uma leitura falha não derruba o monitor
                pass
            while not self._stop and mon.time.monotonic() - start < 1.0:
                self.msleep(50)


class MonitorPage(BasePage):
    def __init__(self):
        super().__init__("monitor")
        self.worker = None

        grid = QGridLayout()
        grid.setSpacing(12)
        self.cpu = Tile()
        self.gpu = Tile()
        self.ram = Tile()
        self.disk = Tile(fixed_max=None)
        self.net = Tile(fixed_max=None)
        self.temps = Tile(fixed_max=None)
        for i, t in enumerate((self.cpu, self.gpu, self.ram, self.disk, self.net, self.temps)):
            grid.addWidget(t, i // 3, i % 3)
        for c in range(3):
            grid.setColumnStretch(c, 1)
        self.body.addLayout(grid)

        self.hint = QLabel(wordWrap=True, objectName="banner")
        self.hint.setContentsMargins(14, 10, 14, 10)
        self.hint.hide()
        self.body.addSpacing(10)
        self.body.addWidget(self.hint)

        self.procs_title = QLabel(objectName="cardTitle")
        self.body.addSpacing(10)
        self.body.addWidget(self.procs_title)
        self.procs = QTableWidget(0, 3)
        self.procs.verticalHeader().hide()
        self.procs.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.procs.setSelectionMode(QAbstractItemView.NoSelection)
        self.procs.setShowGrid(False)
        self.procs.setAlternatingRowColors(True)
        fixed_rows(self.procs, 28)
        h = self.procs.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.Fixed)
        h.setSectionResizeMode(2, QHeaderView.Fixed)
        h.resizeSection(1, 110)
        h.resizeSection(2, 130)
        self.body.addWidget(self.procs, 1)
        self.gpu_idle_hot = 0
        self._retranslate()

    # Só coleta com a aba visível: o Monitor não pesa no PC quando você não está olhando
    def showEvent(self, event):
        super().showEvent(event)
        if not self.worker:
            self.worker = MonitorWorker()
            self.worker.sampled.connect(self._update)
            track(self.worker).start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.shutdown()

    def shutdown(self):
        if self.worker:
            self.worker.stop()
            self.worker.wait(3000)
            self.worker = None

    def _update(self, d: dict):
        self.cpu.value.setText(f"{d['cpu']:.0f}%")
        busiest = max(d["cores"]) if d["cores"] else 0
        self.cpu.detail.setText(tr("mon.cpu.detail", n=len(d["cores"]), busiest=f"{busiest:.0f}"))
        self.cpu.chart.push(d["cpu"])

        g = d.get("gpu")
        if g:
            self.gpu.value.setText(f"{g['util']:.0f}%")
            vram = f"{(g['vram_used'] or 0) / 1024:.1f} / {(g['vram_total'] or 0) / 1024:.0f} GB"
            self.gpu.detail.setText(tr("mon.gpu.detail", temp=f"{g['temp']:.0f}", power=f"{g['power']:.0f}",
                                       clock=f"{g['clock']:.0f}", vram=vram))
            self.gpu.chart.push(g["util"])
            # Dica: placa no clock máximo mesmo parada (desperdício de energia e calor)
            idle_hot = (g["util"] or 0) < 15 and (g["clock"] or 0) > 1500
            self.gpu_idle_hot = self.gpu_idle_hot + 1 if idle_hot else 0
            self.hint.setVisible(self.gpu_idle_hot >= 10)
        else:
            self.gpu.value.setText("—")
            self.gpu.detail.setText(tr("mon.gpu.none"))

        self.ram.value.setText(f"{d['ram_pct']:.0f}%")
        self.ram.detail.setText(tr("mon.ram.detail", used=human_size(d["ram_used"]), total=human_size(d["ram_total"])))
        self.ram.chart.push(d["ram_pct"])

        self.disk.value.setText(rate(d["disk_read"] + d["disk_write"]))
        self.disk.detail.setText(tr("mon.disk.detail", r=rate(d["disk_read"]), w=rate(d["disk_write"])))
        self.disk.chart.push(d["disk_read"] + d["disk_write"])

        self.net.value.setText(rate(d["net_down"]))
        self.net.detail.setText(tr("mon.net.detail", down=rate(d["net_down"]), up=rate(d["net_up"])))
        self.net.chart.push(d["net_down"] + d["net_up"])

        temps = []
        if g and g.get("temp") is not None:
            temps.append(tr("mon.temp.gpu", t=f"{g['temp']:.0f}"))
        if d.get("acpi") is not None:
            temps.append(tr("mon.temp.acpi", t=f"{d['acpi']:.0f}"))
        main_temp = g["temp"] if g and g.get("temp") is not None else d.get("acpi")
        self.temps.value.setText(f"{main_temp:.0f} °C" if main_temp is not None else "—")
        self.temps.detail.setText("<br>".join(temps + [f"<i>{tr('mon.temp.cpu_note')}</i>"]))
        if main_temp is not None:
            self.temps.chart.push(main_temp)

        if d.get("procs") is not None:
            procs = d["procs"]
            self.procs.setRowCount(len(procs))
            for r, p in enumerate(procs):
                name = p["name"] + (f"  ×{p['count']}" if p["count"] > 1 else "")
                cells = (name, f"{p['cpu']:.1f}%", human_size(p["mem"]))
                for c, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    if c:
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.procs.setItem(r, c, item)

    def retranslate(self):
        self.cpu.title.setText(tr("mon.cpu"))
        self.gpu.title.setText(tr("mon.gpu"))
        self.ram.title.setText(tr("mon.ram"))
        self.disk.title.setText(tr("mon.disk"))
        self.net.title.setText(tr("mon.net"))
        self.temps.title.setText(tr("mon.temps"))
        self.procs_title.setText(tr("mon.procs"))
        self.procs.setHorizontalHeaderLabels([tr("mon.col.proc"), tr("mon.col.cpu"), tr("mon.col.ram")])
        self.hint.setText(tr("mon.gpu.idle_hint"))

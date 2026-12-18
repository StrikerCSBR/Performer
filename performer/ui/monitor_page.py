"""Aba Monitor: uso do sistema ao vivo, com gráficos simples e os processos que mais consomem."""
from collections import deque

from PySide6.QtCore import QPointF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from performer import APP_NAME

from performer.core import monitor as mon
from performer.core import components
from performer.core import sensors as sens
from performer.core.winapi import Cancelled
from performer.core.tasks import run_async, track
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


def with_model(title: str, model: str) -> str:
    return f"{title} · {model}" if model else title


def gpu_detail(g: dict) -> str:
    """'60 °C · 52 W · 1807 MHz<br>Memória de vídeo: 2.1 / 12 GB' — só com o que a placa informa."""
    parts = []
    if g.get("temp") is not None:
        parts.append(f"{g['temp']:.0f} °C")
    if g.get("power") is not None:
        parts.append(f"{g['power']:.0f} W")
    if g.get("clock") is not None:
        parts.append(f"{g['clock']:.0f} MHz")
    used, total = g.get("vram_used"), g.get("vram_total")
    if g.get("shared"):
        vram = tr("mon.gpu.shared", used=f"{(used or 0) / 1024:.1f}")
    else:
        vram = f"{(used or 0) / 1024:.1f} / {(total or 0) / 1024:.0f} GB"
    return (" · ".join(parts) + "<br>" if parts else "") + tr("mon.gpu.vram", vram=vram)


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
        self.tiles_grid = grid
        self.tile_cols = 0
        self._arrange_tiles(3)
        self.body.addLayout(grid)

        self.hint_box = QFrame(objectName="banner")
        hb = QHBoxLayout(self.hint_box)
        hb.setContentsMargins(14, 10, 10, 10)
        self.hint = QLabel(wordWrap=True)
        self.hint_dismiss = QPushButton(objectName="linkButton")
        self.hint_dismiss.setCursor(Qt.PointingHandCursor)
        self.hint_dismiss.clicked.connect(self._dismiss_hint)
        hb.addWidget(self.hint, 1)
        hb.addWidget(self.hint_dismiss, 0, Qt.AlignVCenter)
        self.hint_box.hide()
        self.body.addSpacing(10)
        self.body.addWidget(self.hint_box)

        bottom = QHBoxLayout()
        self.bottom = bottom
        bottom.setSpacing(12)
        # --- Painel de sensores (todos os componentes)
        self.sensors_card = QFrame(objectName="card")
        sl = QVBoxLayout(self.sensors_card)
        sl.setContentsMargins(16, 14, 16, 14)
        self.sensors_title = QLabel(objectName="cardTitle")
        self.sensors_text = QLabel(wordWrap=True)
        self.sensors_text.setTextFormat(Qt.RichText)
        self.sensors_text.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.adv_note = QLabel(objectName="muted", wordWrap=True)
        self.adv_btn = QPushButton(objectName="primary")
        self.adv_btn.clicked.connect(self._advanced)
        sl.addWidget(self.sensors_title)
        sl.addWidget(self.sensors_text, 1)
        sl.addWidget(self.adv_note)
        sl.addWidget(self.adv_btn, 0, Qt.AlignLeft)
        bottom.addWidget(self.sensors_card, 1)
        # --- Processos
        procs_box = QVBoxLayout()
        self.procs_title = QLabel(objectName="cardTitle")
        procs_box.addWidget(self.procs_title)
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
        procs_box.addWidget(self.procs, 1)
        bottom.addLayout(procs_box, 1)
        self.body.addSpacing(10)
        self.body.addLayout(bottom, 1)
        self.gpu_idle_hot = 0
        self.reader = sens.SensorReader()
        # Monitor compacto (overlay) — abre a janelinha de configuração
        self.overlay_btn = QPushButton(objectName="primary")
        self.overlay_btn.clicked.connect(lambda: self.window().open_overlay())
        self.body.insertWidget(2, self.overlay_btn, 0, Qt.AlignLeft)
        self._retranslate()

    # Só coleta com a aba visível: o Monitor não pesa no PC quando você não está olhando
    def _arrange_tiles(self, cols: int):
        """3 quadros por linha em janelas largas; 2 ou 1 em janelas estreitas (sem rolagem lateral)."""
        if cols == self.tile_cols:
            return
        self.tile_cols = cols
        tiles = (self.cpu, self.gpu, self.ram, self.disk, self.net, self.temps)
        for t in tiles:
            self.tiles_grid.removeWidget(t)
        for i, t in enumerate(tiles):
            self.tiles_grid.addWidget(t, i // cols, i % cols)
        for c in range(3):
            self.tiles_grid.setColumnStretch(c, 1 if c < cols else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.width()
        self._arrange_tiles(3 if w >= 1000 else (2 if w >= 640 else 1))
        self.bottom.setDirection(QHBoxLayout.LeftToRight if w >= 900 else QHBoxLayout.TopToBottom)

    def showEvent(self, event):
        super().showEvent(event)
        self.reader.start()
        self._update_advanced()
        if not self.worker:
            self.worker = MonitorWorker()
            self.worker.sampled.connect(self._update)
            track(self.worker).start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._stop_collecting(wait=False)  # trocar de aba não pode travar a janela

    def shutdown(self):
        self._stop_collecting(wait=True)   # fechando o programa: aí sim espera terminar

    def _stop_collecting(self, wait: bool):
        self.reader.stop(wait=wait)
        if self.worker:
            self.worker.stop()
            if wait:
                self.worker.wait(3000)
            self.worker = None

    def _update(self, d: dict):
        self.cpu.value.setText(f"{d['cpu']:.0f}%")
        busiest = max(d["cores"]) if d["cores"] else 0
        self.cpu.detail.setText(tr("mon.cpu.detail", n=len(d["cores"]), busiest=f"{busiest:.0f}"))
        self.cpu.chart.push(d["cpu"])

        g = d.get("gpu")
        if g:
            extras = sens.gpu_extras(self.reader.latest)
            for k in ("temp", "power", "clock", "util"):
                if g.get(k) is None and extras.get(k) is not None:
                    g[k] = extras[k]
            self.gpu.value.setText(f"{g['util']:.0f}%" if g.get("util") is not None else "—")
            self.gpu.detail.setText(gpu_detail(g))
            self.gpu.chart.push(g.get("util") or 0)
            # Dica (NVIDIA): placa no clock máximo mesmo parada (desperdício de energia e calor)
            idle_hot = (g.get("vendor") == "nvidia" and (g.get("util") or 0) < 15
                        and (g.get("clock") or 0) > 1500)
            self.gpu_idle_hot = self.gpu_idle_hot + 1 if idle_hot else 0
            dismissed = "gpu_idle_hint" in self._settings().ignored
            self.hint_box.setVisible(self.gpu_idle_hot >= 10 and not dismissed)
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

        groups = sens.organize(self.reader.latest)
        hottest = None  # (valor, componente) — o mais quente agora, considerando todos os sensores
        for gr in groups:
            for name, value, _ in gr["temps"]:
                if not hottest or value > hottest[0]:
                    hottest = (value, gr["hw"])
        if not hottest and g and g.get("temp") is not None:
            hottest = (g["temp"], tr("mon.gpu"))
        for name, t in d.get("disks") or []:
            if not any(gr["group"] == "disk" for gr in groups) and (not hottest or t > hottest[0]):
                hottest = (t, name)
        if hottest:
            self.temps.value.setText(f"{hottest[0]:.0f} °C")
            self.temps.detail.setText(tr("mon.temp.hottest", hw=hottest[1]))
            self.temps.chart.push(hottest[0])
        else:
            self.temps.value.setText("—")
        self._render_sensors(groups, d.get("disks"))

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

    def _render_sensors(self, groups, disk_fallback):
        warn_color = theme.current["warn"]
        muted = theme.current["muted"]
        rows = []
        for gr in groups:
            parts = []
            for name, value, hot in gr["temps"]:
                style = f" style='color:{warn_color}'" if hot else ""
                parts.append(f"{name} <b{style}>{value:.0f} °C</b>")
            for name, rpm in gr["fans"]:
                parts.append(f"{name} <b>{rpm:.0f} RPM</b>" if rpm > 0 else f"{name} <b>{tr('mon.fan.stopped')}</b>")
            label = tr(f"mon.grp.{gr['group']}") if gr["group"] != "other" else ""
            head = f"<b>{gr['hw']}</b>" + (f" <span style='color:{muted}'>· {label}</span>" if label else "")
            rows.append(head + "<br>" + " &nbsp;·&nbsp; ".join(parts))
        # Discos pelo Windows (como administrador) quando o leitor não trouxe os discos
        if not any(gr["group"] == "disk" for gr in groups):
            for name, t in disk_fallback or []:
                rows.append(f"<b>{name}</b> <span style='color:{muted}'>· {tr('mon.grp.disk')}</span><br>"
                            f"{tr('mon.temp.word')} <b>{t:.0f} °C</b>")
        if not rows:
            rows.append(f"<span style='color:{muted}'>{tr('mon.sensors.none')}</span>")
        self.sensors_text.setText("<br><br>".join(rows))

    def _settings(self):
        if not hasattr(self, "_prefs"):
            from performer.core.settings import Settings
            self._prefs = Settings()
        return self._prefs

    def _dismiss_hint(self):
        self._settings().ignore("gpu_idle_hint", "info")
        self.hint_box.hide()

    def _update_advanced(self):
        if not sens.available():
            self.adv_note.setText(tr("mon.adv.missing"))
            self.adv_btn.hide()
            return
        state = sens.advanced_state()
        self.adv_note.setText(tr(f"mon.adv.{state}"))
        self.adv_note.setVisible(state != "ok")
        self.adv_btn.setVisible(state != "ok")
        self.adv_btn.setText(tr("mon.adv.btn") if state == "need_driver" else tr("btn.elevate"))

    def _advanced(self):
        state = sens.advanced_state()
        if state == "need_admin":
            self.window()._elevate()
            return
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Question)
        box.setText(tr("mon.adv.confirm.title"))
        box.setInformativeText(tr("mon.adv.confirm.text"))
        yes = box.addButton(tr("mon.adv.btn"), QMessageBox.AcceptRole)
        box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        self.adv_btn.setEnabled(False)
        self.busy(True)
        run_async(sens.install_pawnio, on_done=self._installed, on_error=self._install_failed)

    def _install_failed(self, exc):
        self.busy(False)
        self.adv_btn.setEnabled(True)
        if isinstance(exc, Cancelled):
            QMessageBox.information(self, APP_NAME, tr("prog.uac_denied"))
        else:
            QMessageBox.warning(self, APP_NAME, tr("mon.adv.failed", e=exc))

    def _installed(self, code):
        self.busy(False)
        self.adv_btn.setEnabled(True)
        if sens.pawnio_installed():
            self.reader.stop()
            self.reader.start()
            msg = tr("mon.adv.done") if sens.advanced_state() == "ok" else tr("mon.adv.done_admin")
            QMessageBox.information(self, APP_NAME, msg)
        else:
            QMessageBox.warning(self, APP_NAME, tr("mon.adv.failed", e=f"código {code}"))
        self._update_advanced()

    def retranslate(self):
        self.cpu.title.setText(with_model(tr("mon.cpu"), components.cpu()))
        self.gpu.title.setText(with_model(tr("mon.gpu"), components.main_gpu()))
        ram_gb = round(components.ram_total() / 1024 ** 3)
        self.ram.title.setText(with_model(tr("mon.ram"), f"{ram_gb} GB"))
        self.disk.title.setText(tr("mon.disk"))
        self.net.title.setText(tr("mon.net"))
        self.temps.title.setText(tr("mon.temps"))
        self.procs_title.setText(tr("mon.procs"))
        self.sensors_title.setText(tr("mon.sensors"))
        self.overlay_btn.setText(tr("ovl.open"))
        from performer.ui import glyphs
        self.overlay_btn.setIcon(glyphs.icon("screen", theme.current["accent_text"]))
        self._update_advanced()
        self.procs.setHorizontalHeaderLabels([tr("mon.col.proc"), tr("mon.col.cpu"), tr("mon.col.ram")])
        self.hint.setText(tr("mon.gpu.idle_hint"))
        self.hint_dismiss.setText(tr("home.dismiss"))

"""Cartão "Discos" da aba Saúde: SMART (como o CrystalDiskInfo) e teste de superfície (como o HDDScan)."""
from PySide6.QtCore import QRectF, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QRadioButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from performer import APP_NAME
from performer.core import admin, alerts
from performer.core import disks as dk
from performer.core import erase as er
from performer.core import speed as sp
from performer.core.i18n import tr
from performer.core.tasks import run_async, track
from performer.ui import theme
from performer.ui.programs_page import fixed_rows, human_size
from performer.ui.ux import mode

STATUS_COLOR = {"good": "ok", "caution": "warn", "bad": "accent_fg", "unknown": "muted"}
NOTE_ICON = {"bad": "✗", "warn": "⚠", "info": "•"}
# Cores das faixas do teste de superfície (rápido → lento → erro), no espírito do HDDScan
BAND_COLORS = ("#4b5563", "#6b7280", "#22c55e", "#eab308", "#f97316", "#ef4444", "#7f1d1d")


def _hours(h: int) -> str:
    days = h / 24
    if days >= 365:
        return tr("disk.hours.years", h=f"{h:,}".replace(",", "."), y=f"{days / 365:.1f}")
    return tr("disk.hours.days", h=f"{h:,}".replace(",", "."), d=f"{days:.0f}")


def _tb(gb) -> str:
    if gb is None:
        return "—"
    return f"{gb / 1000:.1f} TB" if gb >= 1000 else f"{gb} GB"


class DisksCard(QFrame):
    def __init__(self, on_elevate):
        super().__init__(objectName="card")
        self.on_elevate = on_elevate
        self.disks: list[dk.Disk] = []
        self.loaded = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)
        head = QHBoxLayout()
        self.title = QLabel(objectName="cardTitle")
        self.refresh_btn = QPushButton()
        self.refresh_btn.clicked.connect(self.reload)
        head.addWidget(self.title, 1)
        head.addWidget(self.refresh_btn)
        lay.addLayout(head)
        self.desc = QLabel(objectName="muted", wordWrap=True)
        lay.addWidget(self.desc)
        admin_row = QHBoxLayout()
        self.admin_note = QLabel(wordWrap=True)
        self.elevate_btn = QPushButton(objectName="primary")
        self.elevate_btn.clicked.connect(self.on_elevate)
        admin_row.addWidget(self.admin_note, 1)
        admin_row.addWidget(self.elevate_btn)
        lay.addLayout(admin_row)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(12)
        self.grid.setColumnStretch(1, 1)
        lay.addLayout(self.grid)
        self._rows: list[QWidget] = []
        mode.changed.connect(lambda: self.loaded and self._render())
        self.retranslate()

    def ensure_loaded(self):
        if not self.loaded:
            self.loaded = True
            self.reload()

    def reload(self):
        if not admin.is_admin():
            self._render()
            return
        self.refresh_btn.setEnabled(False)
        self.admin_note.setText(tr("disk.reading"))
        self.admin_note.show()
        run_async(dk.read_disks, on_done=self._loaded, on_error=lambda exc: self._loaded([], str(exc)))

    def _loaded(self, disks, error=""):
        self.refresh_btn.setEnabled(True)
        self.disks = disks
        self._render(error)

    def _clear(self):
        for w in self._rows:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self._rows = []

    def _render(self, error=""):
        self._clear()
        is_admin = admin.is_admin()
        self.elevate_btn.setVisible(not is_admin)
        self.refresh_btn.setVisible(is_admin)
        if not is_admin:
            self.admin_note.setText("🛡 " + tr("disk.need_admin"))
            self.admin_note.show()
            return
        if error or not self.disks:
            self.admin_note.setText(tr("disk.none", e=error) if error else tr("disk.none", e="—"))
            self.admin_note.show()
            return
        self.admin_note.hide()
        c = theme.current
        for r, d in enumerate(self.disks):
            shown_status = alerts.disk_status(d)  # avisos que pesam e foram ignorados não mudam a cor
            status = QLabel(f"● {tr(f'disk.status.{shown_status}')}")
            status.setStyleSheet(f"color: {c[STATUS_COLOR[shown_status]]}; font-weight: 700; font-size: 11pt;")
            status.setMinimumWidth(110)
            status.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            info = QLabel(wordWrap=True)
            info.setTextFormat(Qt.RichText)
            info.setText(self._info_html(d))
            info.linkActivated.connect(lambda link, disk=d: self._note_link(disk, link))
            btns = QWidget()
            bl = QVBoxLayout(btns)
            bl.setContentsMargins(0, 0, 0, 0)
            smart = QPushButton(tr("disk.smart"))
            smart.setVisible(mode.advanced)
            smart.clicked.connect(lambda _=False, disk=d: SmartDialog(self, disk).exec())
            surf = QPushButton(tr("disk.surface"))
            surf.clicked.connect(lambda _=False, disk=d: SurfaceDialog(self, disk).exec())
            spd = QPushButton(tr("speed.btn"))
            spd.clicked.connect(lambda _=False, disk=d: SpeedDialog(self, disk).exec())
            bl.addWidget(spd)
            bl.addWidget(smart)
            bl.addWidget(surf)
            # Apagar o disco inteiro: só no modo Avançado (evita clique por engano)
            wipe = QPushButton("⚠ " + tr("erase.open"))
            wipe.setStyleSheet(f"color: {theme.current['accent_fg']};")
            wipe.setVisible(mode.advanced)
            wipe.clicked.connect(lambda _=False, disk=d: EraseDialog(self, disk).exec())
            bl.addWidget(wipe)
            bl.addStretch(1)
            for col, w in enumerate((status, info, btns)):
                self.grid.addWidget(w, r, col, Qt.AlignTop)
                self._rows.append(w)

    def _info_html(self, d: dk.Disk) -> str:
        c = theme.current
        muted = c["muted"]
        parts = [tr(f"disk.kind.{d.kind}"), human_size(d.size)]
        line1 = f"<b>{d.model}</b> <span style='color:{muted}'>· {' · '.join(parts)} · {tr('disk.number', n=d.n)}</span>"
        facts = []
        if d.temp is not None:
            facts.append(f"{tr('disk.temp')} <b>{d.temp:.0f} °C</b>")
        if d.life is not None and d.ssd:
            facts.append(f"{tr('disk.life')} <b>{d.life}%</b>")
        if d.poh:
            facts.append(f"{tr('disk.poh')} <b>{_hours(d.poh)}</b>")
        if d.cycles:
            facts.append(f"{tr('disk.cycles')} <b>{d.cycles:,}</b>".replace(",", "."))
        if d.writes_gb is not None:
            facts.append(f"{tr('disk.written')} <b>{_tb(d.writes_gb)}</b>")
        html = line1 + "<br>" + " &nbsp;·&nbsp; ".join(facts)
        colors = {"bad": c["accent_fg"], "warn": c["warn"], "info": muted}
        shown, hidden = alerts.split_disk_notes(d)
        link = f"color:{muted}"
        for level, key, values in shown:
            html += (f"<br><span style='color:{colors[level]}'>{NOTE_ICON[level]} {tr(key, **values)}</span>"
                     f" &nbsp;<a href='ignore|{key}|{alerts.note_value(values)}' style='{link}'>{tr('home.ignore')}</a>")
        if hidden:
            keys = ",".join(k for _, k, _ in hidden)
            html += (f"<br><span style='color:{muted}'>🔕 {tr('disk.ignored', n=len(hidden))}</span>"
                     f" &nbsp;<a href='unignore|{keys}' style='{link}'>{tr('home.unignore')}</a>")
        if d.status == "good" and not shown:
            html += f"<br><span style='color:{c['ok']}'>✓ {tr('disk.all_ok')}</span>"
        return html

    def _note_link(self, d: dk.Disk, link: str):
        """'Ignorar' guarda o valor atual: o aviso volta se o número subir (ex.: mais erros de cabo)."""
        parts = link.split("|")
        if parts[0] == "ignore":
            alerts.ignore(alerts.disk_key(d.model, parts[1]), {"count": float(parts[2])})
        elif parts[0] == "unignore":
            for key in parts[1].split(","):
                alerts.unignore(alerts.disk_key(d.model, key))
        self._render()

    def retranslate(self):
        self.title.setText(tr("disk.title"))
        self.desc.setText(tr("disk.desc"))
        self.refresh_btn.setText(tr("disk.refresh"))
        self.elevate_btn.setText(tr("btn.elevate"))
        if self.loaded or not admin.is_admin():
            self._render()


class SmartDialog(QDialog):
    """Tabela SMART completa, como no CrystalDiskInfo."""

    def __init__(self, parent, d: dk.Disk):
        super().__init__(parent)
        self.setWindowTitle(f"SMART — {d.model}")
        self.setMinimumSize(820, 560)
        lay = QVBoxLayout(self)
        c = theme.current
        status = QLabel(f"● {tr(f'disk.status.{d.status}')} — {d.model}  ·  {tr('disk.fw')} {d.fw or '—'}")
        status.setStyleSheet(f"color: {c[STATUS_COLOR[d.status]]}; font-weight: 700; font-size: 11pt;")
        lay.addWidget(status)
        lay.addWidget(QLabel(tr("disk.smart.nvme_hint") if d.nvme else tr("disk.smart.ata_hint"),
                             objectName="muted", wordWrap=True))
        cols = (["disk.col.attr", "disk.col.raw"] if d.nvme else
                ["disk.col.id", "disk.col.attr", "disk.col.cur", "disk.col.worst", "disk.col.thr", "disk.col.raw"])
        table = QTableWidget(len(d.attrs), len(cols))
        table.setHorizontalHeaderLabels([tr(k) for k in cols])
        table.verticalHeader().hide()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        fixed_rows(table, 28)
        h = table.horizontalHeader()
        name_col = 0 if d.nvme else 1
        for i in range(len(cols)):
            h.setSectionResizeMode(i, QHeaderView.Stretch if i == name_col else QHeaderView.Fixed)
            if i != name_col:
                h.resizeSection(i, 170 if cols[i] == "disk.col.raw" else 70)
        for r, a in enumerate(d.attrs):
            failing = not d.nvme and a["thr"] and a["cur"] and a["cur"] <= a["thr"]
            watched = not d.nvme and a["id"] in dk.WATCH and dk._low32(a["raw"]) > 0
            raw = f"{a['raw']:,}".replace(",", ".")
            values = ([a["name"], raw] if d.nvme else
                      [f"{a['id']:02X}", a["name"], str(a["cur"]), str(a["worst"]), str(a["thr"]), raw])
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                if col != name_col:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if failing or watched:
                    item.setForeground(QColor(c["accent_fg"] if failing else c["warn"]))
                table.setItem(r, col, item)
        lay.addWidget(table, 1)
        ok = QDialogButtonBox(QDialogButtonBox.Close)
        ok.button(QDialogButtonBox.Close).setText(tr("common.close"))
        ok.rejected.connect(self.reject)
        lay.addWidget(ok)


class SurfaceMap(QWidget):
    """Grade de blocos do disco, colorida pela leitura mais lenta de cada pedaço."""

    def __init__(self):
        super().__init__()
        self.cells = [-1] * dk.CELLS
        self.setMinimumHeight(240)

    def sizeHint(self):
        return QSize(760, 300)

    def set_cells(self, cells):
        self.cells = cells
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        n = len(self.cells)
        w, h = self.width(), self.height()
        cols = 60
        rows = (n + cols - 1) // cols
        cw, ch = w / cols, h / rows
        empty = QColor(theme.current["surface"])
        border = QColor(theme.current["bg"])
        for i, band in enumerate(self.cells):
            x, y = (i % cols) * cw, (i // cols) * ch
            p.fillRect(QRectF(x + 1, y + 1, cw - 2, ch - 2), empty if band < 0 else QColor(BAND_COLORS[band]))
        p.setPen(border)
        p.end()


class SurfaceWorker(QThread):
    progressed = Signal(object, object, object, float, str)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, disk: dk.Disk, full: bool, write: tuple | None = None):
        super().__init__()
        self.disk, self.full = disk, full
        self.write = write  # (letra, tamanho em bytes) para o teste de escrita
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            if self.write:
                res = dk.write_test(self.write[0], self.write[1],
                                    lambda c, k, f, s, ph: self.progressed.emit(c, k, f, s, ph),
                                    cancelled=lambda: self._stop)
            else:
                res = dk.surface_scan(self.disk.n, self.disk.size, self.full,
                                      lambda c, k, f, s: self.progressed.emit(c, k, f, s, "read"),
                                      cancelled=lambda: self._stop)
            self.finished_ok.emit(res)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class SurfaceDialog(QDialog):
    """Teste de superfície SOMENTE LEITURA: nada é gravado no disco."""

    def __init__(self, parent, d: dk.Disk):
        super().__init__(parent)
        self.disk = d
        self.worker = None
        self.setWindowTitle(tr("disk.surface.title", model=d.model))
        self.setMinimumSize(820, 620)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(QLabel(f"<b>{d.model}</b> · {human_size(d.size)} · {tr(f'disk.kind.{d.kind}')}"))
        lay.addWidget(QLabel(tr("disk.surface.desc"), objectName="muted", wordWrap=True))
        modes = QHBoxLayout()
        self.quick = QRadioButton(tr("disk.surface.quick"))
        self.full = QRadioButton(tr("disk.surface.full", t=self._estimate()))
        self.quick.setChecked(True)
        modes.addWidget(self.quick)
        modes.addWidget(self.full)
        modes.addStretch(1)
        lay.addLayout(modes)
        # Escrita + verificação num arquivo temporário (não apaga nada do disco)
        wrow = QHBoxLayout()
        self.write = QRadioButton(tr("disk.write.mode"))
        self.write.setEnabled(False)
        self.vol = QComboBox()
        self.vol.setEnabled(False)
        self.wsize = QComboBox()
        self.wsize.setEnabled(False)
        self.vol.currentIndexChanged.connect(self._fill_sizes)
        self.write.toggled.connect(self._mode_changed)
        wrow.addWidget(self.write)
        wrow.addWidget(self.vol)
        wrow.addWidget(self.wsize)
        wrow.addStretch(1)
        lay.addLayout(wrow)
        self.write_note = QLabel(tr("disk.write.loading"), objectName="muted", wordWrap=True)
        lay.addWidget(self.write_note)
        self.volumes = []
        run_async(dk.volumes_of, d.n, on_done=self._volumes, on_error=lambda _e: self._volumes([]))
        if d.ssd:
            lay.addWidget(QLabel("ℹ " + tr("disk.surface.ssd"), objectName="muted", wordWrap=True))
        self.map = SurfaceMap()
        lay.addWidget(self.map, 1)
        legend = QGridLayout()
        self.counts = []
        labels = [f"< {b} ms" for b in dk.BANDS] + [f"≥ {dk.BANDS[-1]} ms", tr("disk.surface.error")]
        for i, text in enumerate(labels):
            sw = QLabel()
            sw.setFixedSize(14, 14)
            sw.setStyleSheet(f"background: {BAND_COLORS[i]}; border-radius: 3px;")
            lbl = QLabel(text)
            cnt = QLabel("0")
            cnt.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            cnt.setMinimumWidth(90)
            self.counts.append(cnt)
            r, c0 = i % 4, (i // 4) * 4
            legend.addWidget(sw, r, c0)
            legend.addWidget(lbl, r, c0 + 1)
            legend.addWidget(cnt, r, c0 + 2)
        legend.setColumnStretch(3, 1)
        legend.setColumnStretch(7, 1)
        lay.addLayout(legend)
        self.bar = QProgressBar(textVisible=True)
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.status = QLabel(objectName="muted", wordWrap=True)
        lay.addWidget(self.bar)
        lay.addWidget(self.status)
        foot = QHBoxLayout()
        self.start_btn = QPushButton(tr("disk.surface.start"), objectName="primary")
        self.start_btn.clicked.connect(self._start)
        self.stop_btn = QPushButton(tr("disk.surface.stop"))
        self.stop_btn.clicked.connect(self._stop)
        self.stop_btn.setEnabled(False)
        close = QPushButton(tr("common.close"))
        close.clicked.connect(self.reject)
        foot.addStretch(1)
        foot.addWidget(self.start_btn)
        foot.addWidget(self.stop_btn)
        foot.addWidget(close)
        lay.addLayout(foot)

    def _estimate(self) -> str:
        speed = 1500e6 if self.disk.nvme else (400e6 if self.disk.ssd else 120e6)
        minutes = self.disk.size / speed / 60
        return tr("disk.surface.min", n=max(1, round(minutes))) if minutes < 90 else \
            tr("disk.surface.hours", n=f"{minutes / 60:.1f}")

    def _volumes(self, vols):
        try:
            self._fill_volumes(vols)
        except RuntimeError:
            pass  # a janela já foi fechada antes da leitura terminar

    def _fill_volumes(self, vols):
        self.volumes = vols
        self.vol.clear()
        for v in vols:
            self.vol.addItem(tr("disk.write.vol", l=v["letter"], free=human_size(v["free"])), v)
        usable = [v for v in vols if v["free"] > dk.FREE_MARGIN + dk.WRITE_SIZES_GB[0] * 1024 ** 3]
        self.write.setEnabled(bool(usable))
        self.write_note.setText(tr("disk.write.note") if usable else
                                tr("disk.write.no_space") if vols else tr("disk.write.no_volume"))
        self._fill_sizes()

    def _fill_sizes(self):
        self.wsize.clear()
        v = self.vol.currentData()
        if not v:
            return
        for gb in dk.WRITE_SIZES_GB:
            if v["free"] > dk.FREE_MARGIN + gb * 1024 ** 3:
                self.wsize.addItem(f"{gb} GB", gb)

    def _mode_changed(self, on):
        self.vol.setEnabled(on)
        self.wsize.setEnabled(on)

    def _start(self):
        write = None
        if self.write.isChecked():
            v, gb = self.vol.currentData(), self.wsize.currentData()
            if not v or not gb:
                return
            box = QMessageBox(self)
            box.setWindowTitle(APP_NAME)
            box.setIcon(QMessageBox.Question)
            box.setText(tr("disk.write.confirm.title", l=v["letter"], gb=gb))
            box.setInformativeText(tr("disk.write.confirm.text", folder=dk.write_test_folder(v["letter"])))
            yes = box.addButton(tr("disk.surface.start"), QMessageBox.AcceptRole)
            box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not yes:
                return
            write = (v["letter"], gb * 1024 ** 3)
        self.map.set_cells([-1] * dk.CELLS)
        self.bar.setValue(0)
        for c in self.counts:
            c.setText("0")
        self.worker = SurfaceWorker(self.disk, self.full.isChecked(), write)
        self.worker.progressed.connect(self._progress)
        self.worker.finished_ok.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.start_btn.setEnabled(False)
        for w in (self.quick, self.full, self.write, self.vol, self.wsize):
            w.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status.setText(tr("disk.surface.running"))
        track(self.worker).start()

    def _progress(self, cells, counts, fraction, mb_s, phase="read"):
        self.map.set_cells(cells)
        for lbl, n in zip(self.counts, counts):
            lbl.setText(f"{n:,}".replace(",", "."))
        if fraction is not None and phase != "done":
            self.bar.setValue(int(fraction * 1000))
            key = {"write": "disk.write.writing", "verify": "disk.write.verifying"}.get(phase, "disk.surface.progress")
            self.status.setText(tr(key, p=f"{fraction * 100:.1f}", s=f"{mb_s:.0f}"))

    def _done(self, res):
        self._idle()
        counts = res["counts"]
        slow, errors = counts[len(dk.BANDS)], counts[len(dk.BANDS) + 1]
        if "write_mb_s" in res:  # teste de escrita
            if res["cancelled"]:
                text = tr("disk.surface.stopped")
            elif res["mismatches"]:
                text = "✗ " + tr("disk.write.result.mismatch", n=res["mismatches"])
            elif errors:
                text = "✗ " + tr("disk.write.result.errors", n=errors)
            elif slow:
                text = "⚠ " + tr("disk.surface.result.slow", n=slow)
            else:
                text = "✓ " + tr("disk.write.result.ok")
            text += "  ·  " + tr("disk.write.summary", w=f"{res['write_mb_s']:.0f}", r=f"{res['read_mb_s']:.0f}")
            if res.get("leftover"):
                text += "  ·  " + tr("disk.write.leftover")
            self.status.setText(text)
            return
        if res["cancelled"]:
            text = tr("disk.surface.stopped")
        elif errors:
            text = "✗ " + tr("disk.surface.result.errors", n=errors)
        elif slow:
            text = "⚠ " + tr("disk.surface.result.slow", n=slow)
        else:
            text = "✓ " + tr("disk.surface.result.ok")
        self.status.setText(text + "  ·  " + tr("disk.surface.summary", t=f"{res['seconds']:.0f}",
                                                s=f"{res['mb_s']:.0f}"))

    def _failed(self, msg):
        self._idle()
        self.status.setText(tr("disk.surface.failed", e=msg))

    def _idle(self):
        self.start_btn.setEnabled(True)
        self.quick.setEnabled(True)
        self.full.setEnabled(True)
        self.write.setEnabled(self.vol.count() > 0 and self.wsize.count() > 0)
        self._mode_changed(self.write.isChecked())
        self.stop_btn.setEnabled(False)
        self.worker = None

    def _stop(self):
        if self.worker:
            self.worker.stop()
            self.stop_btn.setEnabled(False)

    def reject(self):
        if self.worker:
            self.worker.stop()
            self.worker.wait(5000)
        super().reject()


class SpeedWorker(QThread):
    progressed = Signal(str, float)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, letter, raw_disk):
        super().__init__()
        self.letter, self.raw_disk = letter, raw_disk
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            res = sp.measure(self.letter, lambda ph, v: self.progressed.emit(ph, float(v)),
                             cancelled=lambda: self._stop, raw_disk=self.raw_disk)
            self.finished_ok.emit(res)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class SpeedDialog(QDialog):
    """Velocidade medida como os fabricantes medem, comparada com o anunciado (ou com a categoria)."""

    def __init__(self, parent, d: dk.Disk):
        super().__init__(parent)
        self.disk = d
        self.ref = sp.reference(d)
        self.worker = None
        self.setWindowTitle(tr("speed.title", model=d.model))
        self.setMinimumWidth(680)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        link = f" · {d.link.replace('Sata', 'SATA ')}" if getattr(d, "link", "") else ""
        lay.addWidget(QLabel(f"<b>{d.model}</b> · {human_size(d.size)} · {tr(f'disk.kind.{d.kind}')}{link}"))
        lay.addWidget(QLabel(tr("speed.desc"), objectName="muted", wordWrap=True))
        ref = QLabel(wordWrap=True)
        ref.setTextFormat(Qt.RichText)
        if self.ref.source == "spec":
            ref.setText("📋 " + tr("speed.ref.spec", name=self.ref.label, r=self.ref.read, w=self.ref.write))
        else:
            ref.setText("📋 " + tr("speed.ref.category", kind=tr(f"disk.kind.{d.kind}"), low=self.ref.read,
                                   top=self.ref.top))
        lay.addWidget(ref)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("speed.where")))
        self.vol = QComboBox()
        self.vol.setEnabled(False)
        row.addWidget(self.vol)
        row.addStretch(1)
        lay.addLayout(row)
        self.note = QLabel(tr("disk.write.loading"), objectName="muted", wordWrap=True)
        lay.addWidget(self.note)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        self.bars, self.values = {}, {}
        for r, key in enumerate(("read", "write")):
            grid.addWidget(QLabel(f"<b>{tr(f'speed.{key}')}</b>"), r, 0)
            bar = QProgressBar(textVisible=False)
            bar.setRange(0, 1000)
            bar.setFixedHeight(14)
            self.bars[key] = bar
            val = QLabel("—")
            val.setMinimumWidth(260)
            self.values[key] = val
            grid.addWidget(bar, r, 1)
            grid.addWidget(val, r, 2)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        self.verdict = QLabel(wordWrap=True)
        self.verdict.setTextFormat(Qt.RichText)
        lay.addWidget(self.verdict)
        self.status = QLabel(objectName="muted", wordWrap=True)
        lay.addWidget(self.status)
        foot = QHBoxLayout()
        self.start_btn = QPushButton(tr("speed.start"), objectName="primary")
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self._start)
        self.stop_btn = QPushButton(tr("disk.surface.stop"))
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(lambda: self.worker and self.worker.stop())
        close = QPushButton(tr("common.close"))
        close.clicked.connect(self.reject)
        foot.addStretch(1)
        for b in (self.start_btn, self.stop_btn, close):
            foot.addWidget(b)
        lay.addLayout(foot)
        run_async(dk.volumes_of, d.n, on_done=self._volumes, on_error=lambda _e: self._volumes([]))

    def _volumes(self, vols):
        try:
            ok = [v for v in vols if v["free"] > dk.FREE_MARGIN + sp.TEST_SIZE]
            for v in ok:
                self.vol.addItem(tr("disk.write.vol", l=v["letter"], free=human_size(v["free"])), v)
            self.vol.setEnabled(bool(ok))
            self.start_btn.setEnabled(bool(ok))
            self.note.setText(tr("speed.note") if ok else
                              (tr("disk.write.no_space") if vols else tr("disk.write.no_volume")))
        except RuntimeError:
            pass  # janela já fechada

    def _expected(self, key) -> float:
        limit = self.ref.link_limit
        value = self.ref.read if key == "read" else self.ref.write
        return min(value, limit) if limit else value

    def _start(self):
        v = self.vol.currentData()
        if not v:
            return
        for key in ("read", "write"):
            self.bars[key].setValue(0)
            self.values[key].setText("—")
        self.verdict.clear()
        raw = self.disk.n if not self.disk.ssd else None
        self.worker = SpeedWorker(v["letter"], raw)
        self.worker.progressed.connect(self._progress)
        self.worker.finished_ok.connect(self._done)
        self.worker.failed.connect(lambda e: (self._idle(), self.status.setText(tr("disk.surface.failed", e=e))))
        self.start_btn.setEnabled(False)
        self.vol.setEnabled(False)
        self.stop_btn.setEnabled(True)
        track(self.worker).start()

    def _scale(self) -> float:
        top = self.ref.top if self.ref.source == "category" else max(self.ref.read, self.ref.write)
        return max(top, 1) * 1.25

    def _progress(self, phase, value):
        if phase == "prepare":
            self.status.setText(tr("speed.preparing", p=f"{value * 100:.0f}"))
            return
        self.status.setText(tr(f"speed.measuring.{phase}"))
        self.bars[phase].setValue(int(min(1.0, value / self._scale()) * 1000))
        self.values[phase].setText(f"{value:,.0f} MB/s".replace(",", "."))

    def _done(self, res):
        self._idle()
        if not res:
            self.status.setText(tr("disk.surface.stopped"))
            return
        vol = self.vol.currentData() or {}
        free_pct = 100 * vol.get("free", 0) / self.disk.size if self.disk.size else None
        v = sp.compare(self.disk, self.ref, res, free_pct)
        c = theme.current
        for key, pct in (("read", v.read_pct), ("write", v.write_pct)):
            mb = res[key]
            self.bars[key].setValue(int(min(1.0, mb / self._scale()) * 1000))
            text = f"<b>{mb:,.0f} MB/s</b>".replace(",", ".")
            if self.ref.source == "spec":
                text += " — " + tr("speed.pct", p=f"{pct:.0f}")
            self.values[key].setTextFormat(Qt.RichText)
            self.values[key].setText(text)
        color = c[{"ok": "ok", "warn": "warn", "bad": "accent_fg"}[v.level]]
        head = tr(f"speed.verdict.{v.level}.{self.ref.source}")
        html = f"<span style='color:{color}; font-weight:700; font-size:12pt'>{head}</span>"
        for key, values in v.reasons:
            html += f"<br>• {tr(key, **values)}"
        self.verdict.setText(html)
        self.status.setText(tr("speed.done"))

    def _idle(self):
        self.start_btn.setEnabled(self.vol.count() > 0)
        self.vol.setEnabled(self.vol.count() > 0)
        self.stop_btn.setEnabled(False)
        self.worker = None

    def reject(self):
        if self.worker:
            self.worker.stop()
            self.worker.wait(10000)
        super().reject()


class EraseWorker(QThread):
    progressed = Signal(object, object, object, float)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, n, name, size):
        super().__init__()
        self.n, self.name, self.size = n, name, size
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            res = er.erase(self.n, self.name, self.size, lambda c, k, f, s: self.progressed.emit(c, k, f, s),
                           cancelled=lambda: self._stop)
            self.finished_ok.emit(res)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class EraseDialog(QDialog):
    """APAGAR O DISCO INTEIRO. Várias travas para não acontecer por engano."""

    def __init__(self, parent, d: dk.Disk):
        super().__init__(parent)
        self.disk = d
        self.info = None
        self.worker = None
        self.setWindowTitle(tr("erase.title", model=d.model))
        self.setMinimumSize(760, 640)
        c = theme.current
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(QLabel(f"<b>{d.model}</b> · {human_size(d.size)} · {tr(f'disk.kind.{d.kind}')} · "
                             f"{tr('disk.number', n=d.n)}"))
        self.warning = QLabel(wordWrap=True)
        self.warning.setTextFormat(Qt.RichText)
        self.warning.setStyleSheet(f"background: {c['surface']}; border: 2px solid {c['accent']}; "
                                   f"border-radius: 8px; padding: 12px;")
        self.warning.setText(f"<span style='color:{c['accent_fg']}; font-size:13pt; font-weight:800'>"
                             f"⚠ {tr('erase.warn.title')}</span><br><br>{tr('erase.warn.text')}")
        lay.addWidget(self.warning)
        self.contents = QLabel(tr("erase.reading"), wordWrap=True)
        self.contents.setTextFormat(Qt.RichText)
        lay.addWidget(self.contents)
        # Caixa + texto que quebra linha (o aviso de responsabilidade precisa aparecer inteiro)
        self.agree = QCheckBox()
        self.agree.setEnabled(False)
        agree_text = QLabel(tr("erase.agree"), wordWrap=True)
        agree_text.setStyleSheet("font-weight: 600;")
        agree_text.mousePressEvent = lambda _e: self.agree.isEnabled() and self.agree.toggle()
        agree_row = QHBoxLayout()
        agree_row.addWidget(self.agree, 0, Qt.AlignTop)
        agree_row.addWidget(agree_text, 1, Qt.AlignTop)
        lay.addLayout(agree_row)
        self.type_label = QLabel(tr("erase.type", model=d.model), wordWrap=True)
        self.type_label.setTextFormat(Qt.RichText)
        self.typed = QLineEdit(placeholderText=d.model)
        self.typed.setEnabled(False)
        lay.addWidget(self.type_label)
        lay.addWidget(self.typed)
        self.map = SurfaceMap()
        self.map.setMinimumHeight(140)
        self.map.hide()
        lay.addWidget(self.map, 1)
        self.bar = QProgressBar(textVisible=True)
        self.bar.setRange(0, 1000)
        self.bar.hide()
        lay.addWidget(self.bar)
        self.status = QLabel(objectName="muted", wordWrap=True)
        lay.addWidget(self.status)
        foot = QHBoxLayout()
        self.prepare_btn = QPushButton(tr("erase.prepare"))
        self.prepare_btn.hide()
        self.prepare_btn.clicked.connect(self._prepare)
        self.erase_btn = QPushButton(tr("erase.btn"))
        self.erase_btn.setEnabled(False)
        self.erase_btn.setStyleSheet(f"QPushButton {{ background: {c['accent']}; color: white; font-weight: 800; "
                                     f"border: none; padding: 8px 18px; }} QPushButton:disabled {{ "
                                     f"background: {c['border']}; color: {c['muted']}; }}")
        self.erase_btn.clicked.connect(self._confirm)
        self.stop_btn = QPushButton(tr("disk.surface.stop"))
        self.stop_btn.hide()
        self.stop_btn.clicked.connect(lambda: self.worker and self.worker.stop())
        self.close_btn = QPushButton(tr("common.cancel"))
        self.close_btn.setDefault(True)  # Enter = Cancelar, nunca Apagar
        self.close_btn.clicked.connect(self.reject)
        foot.addWidget(self.prepare_btn)
        foot.addStretch(1)
        foot.addWidget(self.erase_btn)
        foot.addWidget(self.stop_btn)
        foot.addWidget(self.close_btn)
        lay.addLayout(foot)
        self.agree.toggled.connect(self._check)
        self.typed.textChanged.connect(self._check)
        run_async(er.disk_info, d.n, on_done=self._loaded, on_error=lambda e: self._loaded(None, str(e)))

    def _loaded(self, info, error=""):
        try:
            if info is None:
                self.contents.setText(tr("erase.error", e=error))
                return
            self.info = info
            vols = info.get("Volumes") or []
            if vols:
                rows = "".join(f"<li><b>{v['Letter']}:</b> {v.get('Label') or ''} — "
                               f"{tr('erase.used', used=human_size(int(v['Size']) - int(v['Free'])), size=human_size(int(v['Size'])))}"
                               f"</li>" for v in vols)
                text = tr("erase.contents") + f"<ul>{rows}</ul>"
            else:
                text = tr("erase.contents.none")
            reason = er.blocked_reason(info)
            if reason:
                c = theme.current
                text += f"<br><span style='color:{c['accent_fg']}; font-weight:700'>{tr(reason)}</span>"
            self.contents.setText(text)
            allowed = reason is None
            self.agree.setEnabled(allowed)
            self.typed.setEnabled(allowed)
        except RuntimeError:
            pass  # janela fechada

    def _check(self, *_):
        ok = (self.info is not None and er.blocked_reason(self.info) is None and self.agree.isChecked()
              and self.typed.text().strip() == self.disk.model.strip())
        self.erase_btn.setEnabled(ok)

    def _confirm(self):
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Critical)
        box.setText(tr("erase.final.title", model=self.disk.model))
        box.setInformativeText(tr("erase.final.text"))
        yes = box.addButton(tr("erase.final.yes"), QMessageBox.DestructiveRole)
        no = box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(no)
        box.setEscapeButton(no)
        yes.setEnabled(False)
        remaining = [5]

        def tick():
            remaining[0] -= 1
            if remaining[0] <= 0:
                yes.setText(tr("erase.final.yes"))
                yes.setEnabled(True)
                timer.stop()
            else:
                yes.setText(f"{tr('erase.final.yes')} ({remaining[0]})")

        timer = QTimer(box)
        timer.timeout.connect(tick)
        yes.setText(f"{tr('erase.final.yes')} (5)")
        timer.start(1000)
        box.exec()
        timer.stop()
        if box.clickedButton() is not yes:
            return
        self._start()

    def _start(self):
        for w in (self.agree, self.typed, self.erase_btn):
            w.setEnabled(False)
        self.erase_btn.hide()
        self.close_btn.setEnabled(False)
        self.stop_btn.show()
        self.map.show()
        self.bar.show()
        self.status.setText(tr("erase.running"))
        self.worker = EraseWorker(self.disk.n, self.info["Name"], int(self.info["Size"]))
        self.worker.progressed.connect(self._progress)
        self.worker.finished_ok.connect(self._done)
        self.worker.failed.connect(self._failed)
        track(self.worker).start()

    def _progress(self, cells, counts, fraction, mb_s):
        self.map.set_cells(cells)
        if fraction is not None:
            self.bar.setValue(int(fraction * 1000))
            self.status.setText(tr("erase.progress", p=f"{fraction * 100:.1f}", s=f"{mb_s:.0f}"))

    def _done(self, res):
        self.worker = None
        self.stop_btn.hide()
        self.close_btn.setEnabled(True)
        self.close_btn.setText(tr("common.close"))
        errors = res["counts"][-1]
        if res["cancelled"]:
            self.status.setText(tr("erase.stopped"))
        elif errors:
            self.status.setText("✗ " + tr("erase.done.errors", n=errors))
        else:
            self.status.setText("✓ " + tr("erase.done", t=f"{res['seconds'] / 60:.0f}", s=f"{res['mb_s']:.0f}"))
        self.prepare_btn.show()

    def _failed(self, msg):
        self.worker = None
        self.stop_btn.hide()
        self.close_btn.setEnabled(True)
        self.close_btn.setText(tr("common.close"))
        self.status.setText(tr("erase.error", e=tr(msg) if msg.startswith("erase.") else msg))

    def _prepare(self):
        self.prepare_btn.setEnabled(False)
        self.status.setText(tr("erase.preparing"))
        run_async(er.prepare, self.disk.n, on_done=lambda letter: self.status.setText("✓ " + tr("erase.prepared", l=letter)),
                  on_error=lambda e: (self.prepare_btn.setEnabled(True), self.status.setText(tr("erase.error", e=e))))

    def reject(self):
        if self.worker:  # durante a gravação só dá para sair pelo "Parar"
            return
        super().reject()

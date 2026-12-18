"""Aba Hardware e drivers: inventário, drivers e verificação de atualizações (nada é instalado)."""
import urllib.parse

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QTableView, QTabWidget, QVBoxLayout,
    QWidget,
)

from performer.core import hardware as hw
from performer.core.i18n import i18n, tr
from performer.core.tasks import run_async
from performer.ui import theme
from performer.ui.pages import BasePage
from performer.ui.programs_page import fixed_rows, fold, human_size

MONITOR_MAKERS = {"AUS": "ASUS", "SAM": "Samsung", "LGD": "LG", "GSM": "LG", "DEL": "Dell", "ACR": "Acer",
                  "AOC": "AOC", "BNQ": "BenQ", "HWP": "HP", "PHL": "Philips", "MSI": "MSI", "LEN": "Lenovo",
                  "VSC": "ViewSonic", "GBT": "Gigabyte"}
DISK_HEALTH = {"Healthy": "hw.disk.healthy", "Warning": "hw.disk.warning", "Unhealthy": "hw.disk.unhealthy"}
STATUS_COLOR = {"ok": "muted", "old": "warn", "update": "warn", "error": "accent_fg", "disabled": "muted"}
STATUS_ORDER = {"error": 0, "update": 1, "old": 2, "disabled": 3, "ok": 4}
DRIVER_COLUMNS = ("device", "class", "provider", "version", "date", "status")
DRIVER_FILTERS = ("vendors", "alerts", "all")


def fmt_date(d) -> str:
    if not d:
        return "—"
    if isinstance(d, str):  # "aaaa-mm-dd" ou "aaaa-mm-dd hh:mm"
        day, _, clock = d.partition(" ")
        y, m, dd = day.split("-")
        text = f"{dd}/{m}/{y}" if i18n.lang == "pt" else day
        return f"{text} {clock}".strip()
    return d.strftime("%d/%m/%Y") if i18n.lang == "pt" else d.isoformat()


def info_card(title: str, rows: list[tuple[str, str]], extra: QWidget | None = None) -> QFrame:
    frame = QFrame(objectName="card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(6)
    lay.addWidget(QLabel(title, objectName="cardTitle"))
    grid = QGridLayout()
    grid.setHorizontalSpacing(16)
    grid.setVerticalSpacing(4)
    for r, (label, value) in enumerate(rows):
        lbl = QLabel(label, objectName="muted")
        val = QLabel(value, wordWrap=True)
        val.setTextInteractionFlags(Qt.TextSelectableByMouse)
        grid.addWidget(lbl, r, 0, Qt.AlignTop)
        grid.addWidget(val, r, 1)
    grid.setColumnStretch(1, 1)
    lay.addLayout(grid)
    if extra:
        lay.addWidget(extra)
    lay.addStretch()
    return frame


# ================================================================== tabela de drivers

class DriversModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.items: list[hw.Driver] = []

    def set_items(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()

    def refresh(self):
        if self.items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.items) - 1, len(DRIVER_COLUMNS) - 1))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return len(DRIVER_COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return tr(f"hw.col.{DRIVER_COLUMNS[section]}")
        return None

    def _status_text(self, d: hw.Driver) -> str:
        if d.status == "error":
            meaning = hw.ERROR_CODES.get(d.error)
            return tr("hw.status.error", text=meaning[0 if i18n.lang == "pt" else 1] if meaning else f"#{d.error}")
        return tr(f"hw.status.{d.status}")

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        d = self.items[index.row()]
        col = DRIVER_COLUMNS[index.column()]
        if role == Qt.DisplayRole:
            return {"device": d.device, "class": d.dev_class, "provider": d.provider or "—",
                    "version": d.version or "—", "date": fmt_date(d.date),
                    "status": self._status_text(d)}[col]
        if role == Qt.UserRole:
            return {"device": fold(d.device), "class": fold(d.dev_class), "provider": fold(d.provider),
                    "version": d.version, "date": d.date.toordinal() if d.date else 0,
                    "status": STATUS_ORDER[d.status]}[col]
        if role == Qt.ForegroundRole and col == "status":
            return QColor(theme.current[STATUS_COLOR[d.status]])
        if role == Qt.ToolTipRole:
            if col == "status":
                if d.update:
                    return d.update
                return tr(f"hw.tip.{d.status}", years=hw.OLD_DRIVER_YEARS)
            return f"{d.device}\n{d.maker}\n{d.inf}"
        return None


class DriversProxy(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.mode, self.text = "vendors", ""
        self.setSortRole(Qt.UserRole)

    def set_filter(self, mode=None, text=None):
        if mode is not None:
            self.mode = mode
        if text is not None:
            self.text = text.strip().lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        d = self.sourceModel().items[row]
        if self.mode == "vendors" and d.is_microsoft and d.status == "ok":
            return False
        if self.mode == "alerts" and d.status == "ok":
            return False
        return not self.text or fold(self.text) in fold(f"{d.device} {d.provider} {d.dev_class}")


# ================================================================== página

class HardwarePage(BasePage):
    def __init__(self):
        super().__init__("hardware")
        self.inv = None
        self.nvidia = {}  # pnp_id -> resultado da consulta (ou exceção)
        self.loaded = False
        self.wu_running = False
        self.wu_result = None  # lista de atualizações ou exceção

        self.tabs = QTabWidget()
        self.body.addWidget(self.tabs, 1)

        # --- Resumo
        self.summary_scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        self.summary = QWidget()
        self.summary_grid = QGridLayout(self.summary)
        self.summary_grid.setContentsMargins(0, 12, 6, 0)
        self.summary_grid.setSpacing(12)
        self.summary_scroll.setWidget(self.summary)
        self.tabs.addTab(self.summary_scroll, "")

        # --- Drivers
        drv = QWidget()
        dlay = QVBoxLayout(drv)
        dlay.setContentsMargins(0, 12, 0, 0)
        dlay.setSpacing(8)

        self.check_card = QFrame(objectName="card")
        clay = QVBoxLayout(self.check_card)
        clay.setContentsMargins(18, 14, 18, 14)
        self.check_summary = QLabel(wordWrap=True)
        self.check_summary.setTextFormat(Qt.RichText)
        self.check_summary.linkActivated.connect(self._summary_link)  # "Ignorar" / "Mostrar de novo"
        self.wu_label = QLabel(objectName="muted", wordWrap=True)
        self.wu_label.setTextFormat(Qt.RichText)
        btns = QHBoxLayout()
        self.wu_btn = QPushButton(objectName="primary")
        self.optional_btn = QPushButton()
        btns.addWidget(self.wu_btn)
        btns.addWidget(self.optional_btn)
        btns.addStretch()
        for w in (self.check_summary, self.wu_label):
            clay.addWidget(w)
        clay.addLayout(btns)
        dlay.addWidget(self.check_card)

        bar = QHBoxLayout()
        self.search = QLineEdit(clearButtonEnabled=True)
        self.mode = QComboBox()
        self.mode.setFixedWidth(250)
        bar.addWidget(self.search, 1)
        bar.addWidget(self.mode)
        dlay.addLayout(bar)

        self.model, self.proxy = DriversModel(), DriversProxy()
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(DRIVER_COLUMNS.index("status"), Qt.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        fixed_rows(self.table)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, len(DRIVER_COLUMNS)):
            header.setSectionResizeMode(col, QHeaderView.Interactive)
        for key, width in (("class", 130), ("provider", 190), ("version", 120), ("date", 100), ("status", 190)):
            header.resizeSection(DRIVER_COLUMNS.index(key), width)
        dlay.addWidget(self.table, 1)
        self.count = QLabel(objectName="muted")
        dlay.addWidget(self.count)
        self.tabs.addTab(drv, "")

        self.wu_btn.clicked.connect(self._check_windows_update)
        self.optional_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("ms-settings:windowsupdate-optionalupdates")))
        self.search.textChanged.connect(lambda t: (self.proxy.set_filter(text=t), self._update_count()))
        self.mode.currentIndexChanged.connect(
            lambda: (self.proxy.set_filter(mode=self.mode.currentData()), self._update_count()))
        self.table.customContextMenuRequested.connect(self._context_menu)

        self._retranslate()

    # ------------------------------------------------------------ carregamento

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded:
            self.loaded = True
            self._set_loading()
            self.busy(True)
            self.busy(True)
            run_async(hw.inventory, on_done=self._inventory_loaded, on_error=self._inventory_failed)
            run_async(hw.drivers, on_done=self._drivers_loaded, on_error=self._drivers_failed)

    def _set_loading(self):
        self._clear_summary()
        self.summary_grid.addWidget(QLabel(tr("hw.loading"), objectName="muted"), 0, 0)
        self.count.setText(tr("hw.loading"))

    def _inventory_loaded(self, inv):
        self.busy(False)
        self.inv = inv
        self._build_summary()
        for gpu in inv.get("Gpus") or []:
            if "VEN_10DE" in (gpu.get("PnpId") or "").upper():
                pnp = gpu["PnpId"]
                self.busy(True)
                run_async(hw.nvidia_latest, pnp, i18n.lang,
                          on_done=lambda res, p=pnp: self._nvidia_done(p, res),
                          on_error=lambda exc, p=pnp: self._nvidia_done(p, exc))

    def _inventory_failed(self, exc):
        self.busy(False)
        self._clear_summary()
        self.summary_grid.addWidget(QLabel(tr("hw.error", e=exc), wordWrap=True), 0, 0)

    def _nvidia_done(self, pnp, result):
        self.busy(False)
        self.nvidia[pnp] = result
        self._build_summary()
        self._update_check_summary()

    def _drivers_loaded(self, items):
        self.busy(False)
        if self.wu_result and not isinstance(self.wu_result, Exception):
            hw.attach_updates(items, self.wu_result)
        self.model.set_items(items)
        self._update_count()
        self._update_check_summary()

    def _drivers_failed(self, exc):
        self.busy(False)
        self.count.setText(tr("hw.error", e=exc))

    # ------------------------------------------------------------ resumo

    def _clear_summary(self):
        while self.summary_grid.count():
            item = self.summary_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _gpu_status(self, gpu) -> tuple[str, str, str]:
        """(texto, cor, link) da comparação com o driver mais recente da NVIDIA."""
        res = self.nvidia.get(gpu.get("PnpId"))
        pnp = (gpu.get("PnpId") or "").upper()
        if res is None:
            if "VEN_10DE" in pnp:
                return tr("hw.nv.checking"), "muted", ""
            if "VEN_1002" in pnp:
                return tr("hw.gpu.amd"), "muted", "https://www.amd.com/en/support/download/drivers.html"
            if "VEN_8086" in pnp:
                return tr("hw.gpu.intel"), "muted", "https://www.intel.com/content/www/us/en/support/detect.html"
            return tr("hw.gpu.other"), "muted", ""
        if isinstance(res, Exception):
            return tr("hw.nv.fail"), "muted", "https://www.nvidia.com/drivers"
        local = hw.nvidia_version(gpu.get("Driver") or "")
        if local and hw.compare_versions(local, res["version"]) >= 0:
            return tr("hw.nv.ok", v=res["version"]), "ok", ""
        return tr("hw.nv.new", v=res["version"], d=fmt_date(res["date"])), "warn", res["details"]

    def _build_summary(self):
        inv = self.inv
        if not inv:
            return
        self._clear_summary()
        cards = []
        osi = inv["OS"]
        cards.append(info_card(tr("hw.card.system"), [
            (tr("hw.windows"), f"{osi['Caption'].replace('Microsoft ', '')} {osi.get('Version') or ''}"),
            (tr("hw.build"), f"{osi['Build']} · {osi['Arch']}"),
            (tr("hw.installed"), fmt_date(osi["Installed"])),
            (tr("hw.lastboot"), fmt_date(osi["LastBoot"])),
        ]))
        cpu = inv["Cpu"]
        cards.append(info_card(tr("hw.card.cpu"), [
            (tr("hw.model"), cpu["Name"]),
            (tr("hw.cores"), tr("hw.cores.value", c=cpu["Cores"], t=cpu["Threads"])),
            (tr("hw.clock"), f"{cpu['Mhz'] / 1000:.1f} GHz"),
        ]))
        for gpu in inv.get("Gpus") or []:
            text, color, link = self._gpu_status(gpu)
            is_nv = "VEN_10DE" in (gpu.get("PnpId") or "").upper()
            local = (hw.nvidia_version(gpu.get("Driver") or "") if is_nv else "") or gpu.get("Driver")
            status = QWidget(objectName="cardRow")
            slay = QHBoxLayout(status)
            slay.setContentsMargins(0, 6, 0, 0)
            lbl = QLabel(text, wordWrap=True)
            lbl.setStyleSheet(f"color: {theme.current[color]}; font-weight: 600;")
            slay.addWidget(lbl, 1)
            if link:
                b = QPushButton(tr("hw.nv.open") if is_nv else tr("hw.gpu.open"))
                b.clicked.connect(lambda _=False, u=link: QDesktopServices.openUrl(QUrl(u)))
                slay.addWidget(b)
            rows = [(tr("hw.model"), gpu["Name"])]
            if gpu.get("Vram"):
                rows.append((tr("hw.vram"), human_size(gpu["Vram"])))
            if gpu.get("Hz"):
                rows.append((tr("hw.display"), f"{gpu['Res']} @ {gpu['Hz']} Hz"))
            rows.append((tr("hw.driver"), f"{local} ({fmt_date(gpu.get('DriverDate'))})"))
            cards.append(info_card(tr("hw.card.gpu"), rows, status))
        ram = inv.get("Ram") or []
        installed = sum(m.get("Size") or 0 for m in ram) or inv["Computer"]["Ram"]
        cards.append(info_card(tr("hw.card.ram"), [
            (tr("hw.total"), human_size(installed).replace(".0 ", " ")),
            *[(m.get("Slot") or "—", f"{m['Maker']} {m['Part']} · {human_size(m['Size'])} · {m['Speed']} MHz")
              for m in ram],
        ]))
        cards.append(info_card(tr("hw.card.disks"), [
            (d["Name"], f"{d['Media'] if d['Media'] not in ('Unspecified', '') else ''} {d['Bus']} · "
                        f"{human_size(d['Size'])} · {tr(DISK_HEALTH.get(d['Health'], 'hw.disk.unknown'))}".strip())
            for d in inv.get("Disks") or []
        ]))
        b = inv["Board"]
        cards.append(info_card(tr("hw.card.board"), [
            (tr("hw.maker"), b["Maker"]), (tr("hw.model"), b["Product"]),
            (tr("hw.bios"), f"{b['Bios']} ({fmt_date(b['BiosDate'])})"),
        ]))
        monitors = inv.get("Monitors") or []
        if monitors:
            cards.append(info_card(tr("hw.card.monitors"), [
                (MONITOR_MAKERS.get(m["Maker"], m["Maker"]), m["Name"] or "—") for m in monitors]))
        net = inv.get("Network") or []
        audio = inv.get("Audio") or []
        cards.append(info_card(tr("hw.card.netaudio"), [
            *[(tr("hw.network"), f"{n['Name']} · " + (tr("hw.connected", s=int((n.get('Speed') or 0) / 1e6))
                                                     if n["Connected"] else tr("hw.disconnected"))) for n in net],
            *[(tr("hw.audio"), a) for a in audio],
        ]))
        for i, card in enumerate(cards):
            self.summary_grid.addWidget(card, i // 2, i % 2)
        self.summary_grid.setRowStretch(len(cards) // 2 + 1, 1)

    # ------------------------------------------------------------ drivers

    def _update_count(self):
        if not self.model.items:
            return
        self.count.setText(tr("hw.count", shown=self.proxy.rowCount(), total=len(self.model.items)))

    def _update_check_summary(self):
        items = self.model.items
        if not items:
            return
        from performer.core import alerts
        errors = sum(d.status == "error" for d in items)
        old = sum(d.status == "old" for d in items)

        def ign(key, value):
            return f" &nbsp;<a href='ignore|{key}|{value}' style='color:{theme.current['muted']}'>{tr('home.ignore')}</a>"

        def unign(key):
            return f" &nbsp;<a href='unignore|{key}' style='color:{theme.current['muted']}'>{tr('home.unignore')}</a>"

        parts = [tr("hw.sum.errors", n=errors) if errors else tr("hw.sum.noerrors")]
        if old and alerts.over("hw.old", old):
            parts.append(tr("hw.sum.old", n=old, years=hw.OLD_DRIVER_YEARS) + ign("hw.old", old))
        elif old:
            parts.append(tr("hw.sum.old.ignored", n=old) + unign("hw.old"))
        else:
            parts.append(tr("hw.sum.noold"))
        for gpu in (self.inv or {}).get("Gpus") or []:
            if gpu.get("PnpId") in self.nvidia:
                parts.append(f"{gpu['Name']}: {self._gpu_status(gpu)[0]}")
        if any(d.is_old and ("advanced micro devices" in d.provider.lower() or "amd" in d.provider.lower().split())
               for d in items) and not alerts.is_ignored("hw.amdchipset"):
            parts.append(tr("hw.sum.amdchipset") + ign("hw.amdchipset", 1))
        self.check_summary.setText("<br>".join("• " + p for p in parts))

    def _summary_link(self, link: str):
        from performer.core import alerts
        parts = link.split("|")
        if parts[0] == "ignore":
            alerts.ignore(parts[1], {"count": float(parts[2])})
        elif parts[0] == "unignore":
            alerts.unignore(parts[1])
        self._update_check_summary()
        self._update_wu_label()

    def _update_wu_label(self):
        if self.wu_running:
            self.wu_label.setText(tr("hw.wu.running"))
        elif self.wu_result is None:
            self.wu_label.setText(tr("hw.wu.hint"))
        elif isinstance(self.wu_result, Exception):
            self.wu_label.setText(tr("hw.wu.fail", e=self.wu_result))
        elif not self.wu_result:
            self.wu_label.setText(tr("hw.wu.none"))
        else:
            lines = "".join(f"<br>&nbsp;&nbsp;– {u.get('Title')}" for u in self.wu_result)
            self.wu_label.setText(tr("hw.wu.found", n=len(self.wu_result)) + lines)

    def _check_windows_update(self):
        if self.wu_running:
            return
        self.wu_running = True
        self.busy(True)
        self.wu_btn.setEnabled(False)
        self._update_wu_label()
        run_async(hw.windows_update_drivers, on_done=self._wu_done, on_error=self._wu_done)

    def _wu_done(self, result):
        self.wu_running = False
        self.busy(False)
        self.wu_btn.setEnabled(True)
        self.wu_result = result
        if not isinstance(result, Exception):
            hw.attach_updates(self.model.items, result)
            self.model.refresh()
            self.proxy.invalidate()
        self._update_wu_label()
        self._update_count()

    def _context_menu(self, pos):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        d = self.model.items[self.proxy.mapToSource(rows[0]).row()]
        menu = QMenu(self)
        search = menu.addAction(tr("hw.menu.search"))
        copy = menu.addAction(tr("prog.copy"))
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == search:
            q = urllib.parse.quote_plus(f"{d.device} {d.provider} driver download")
            QDesktopServices.openUrl(QUrl(f"https://www.google.com/search?q={q}"))
        elif chosen == copy:
            QApplication.clipboard().setText(d.device)

    # ------------------------------------------------------------ idioma

    def retranslate(self):
        self.tabs.setTabText(0, tr("hw.tab.summary"))
        self.tabs.setTabText(1, tr("hw.tab.drivers"))
        self.wu_btn.setText(tr("hw.wu.btn"))
        self.optional_btn.setText(tr("hw.wu.optional"))
        self.search.setPlaceholderText(tr("hw.search"))
        current = self.mode.currentData() or "vendors"
        self.mode.blockSignals(True)
        self.mode.clear()
        for m in DRIVER_FILTERS:
            self.mode.addItem(tr(f"hw.filter.{m}"), m)
        self.mode.setCurrentIndex(DRIVER_FILTERS.index(current))
        self.mode.blockSignals(False)
        self.model.headerDataChanged.emit(Qt.Horizontal, 0, len(DRIVER_COLUMNS) - 1)
        self.model.refresh()
        self._build_summary()
        self._update_check_summary()
        self._update_wu_label()
        self._update_count()

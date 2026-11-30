"""Aba Programas: lista, busca, tamanhos e desinstalação com confirmação."""
import os
import unicodedata

from PySide6.QtCore import (
    QAbstractTableModel, QFileInfo, QModelIndex, QSortFilterProxyModel, Qt, QThread, QUrl, Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileIconProvider, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QTableView,
)

from performer import APP_NAME
from performer.core import programs as prog
from performer.core.i18n import i18n, tr
from performer.core.tasks import run_async, track
from performer.core.winapi import Cancelled
from performer.ui import theme
from performer.ui.pages import BasePage

COLUMNS = ("name", "advice", "publisher", "version", "size", "installed", "source")
FILTERS = ("all", "safe", "optional", "keep", "desktop", "store")
ADVICE_ORDER = {"safe": 0, "optional": 1, "keep": 2}
ADVICE_COLOR = {"safe": "ok", "optional": "warn", "keep": "muted"}


def fixed_rows(table: QTableView, height: int = 30):
    """Altura de linha fixa: o Qt não precisa medir cada linha (bem mais rápido)."""
    vh = table.verticalHeader()
    vh.setSectionResizeMode(QHeaderView.Fixed)
    vh.setDefaultSectionSize(height)


def fold(text: str) -> str:
    """Chave de ordenação sem acentos e sem maiúsculas: 'Câmera' fica junto de 'Camera'."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def human_size(n: int) -> str:
    if n <= 0:
        return "—"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def fmt_date(d) -> str:
    if not d:
        return "—"
    return d.strftime("%d/%m/%Y") if i18n.lang == "pt" else d.strftime("%Y-%m-%d")


class ProgramsModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.items: list[prog.Program] = []
        self._icons: dict[str, QIcon] = {}
        self._provider = QFileIconProvider()

    def set_items(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()

    def set_size(self, row, size):
        if 0 <= row < len(self.items):
            self.items[row].size = size
            idx = self.index(row, COLUMNS.index("size"))
            self.dataChanged.emit(idx, idx)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return tr(f"prog.col.{COLUMNS[section]}")
        return None

    def _icon(self, p: prog.Program) -> QIcon:
        path = p.icon if p.kind == "desktop" else ""
        if path not in self._icons:
            if path.lower().endswith(".ico") and os.path.isfile(path):
                icon = QIcon(path)
            elif path and os.path.isfile(path):
                icon = self._provider.icon(QFileInfo(path))
            else:
                icon = self._provider.icon(QFileIconProvider.IconType.Computer
                                           if p.kind == "store" else QFileIconProvider.IconType.File)
            self._icons[path] = icon
        return self._icons[path]

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        p = self.items[index.row()]
        col = COLUMNS[index.column()]
        advice = p.advice
        if col == "advice":
            if role == Qt.DisplayRole:
                return tr(f"prog.advice.{advice.level}")
            if role == Qt.UserRole:
                return ADVICE_ORDER[advice.level]
            if role == Qt.ForegroundRole:
                return QColor(theme.current[ADVICE_COLOR[advice.level]])
            if role == Qt.ToolTipRole:
                return advice.reason(i18n.lang)
            return None
        if role == Qt.DisplayRole:
            return {
                "name": p.name, "publisher": p.publisher, "version": p.version,
                "size": human_size(p.size), "installed": fmt_date(p.installed),
                "source": tr(f"prog.src.{p.kind}"),
            }[col]
        if role == Qt.UserRole:  # chave de ordenação
            return {
                "name": fold(p.name), "publisher": fold(p.publisher), "version": p.version,
                "size": p.size, "installed": p.installed.toordinal() if p.installed else 0,
                "source": p.kind,
            }[col]
        if role == Qt.DecorationRole and col == "name":
            return self._icon(p)
        if role == Qt.ToolTipRole and col == "name":
            return f"{p.location or p.name}\n\n{advice.reason(i18n.lang)}"
        if role == Qt.TextAlignmentRole and col == "size":
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None


class ProgramsProxy(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.text, self.kind = "", "all"
        self.setSortRole(Qt.UserRole)

    def set_filter(self, text=None, kind=None):
        if text is not None:
            self.text = text.strip().lower()
        if kind is not None:
            self.kind = kind
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        p = self.sourceModel().items[row]
        if self.kind in ADVICE_ORDER:
            if p.advice.level != self.kind:
                return False
        elif self.kind != "all" and p.kind != self.kind:
            return False
        return not self.text or fold(self.text) in fold(f"{p.name} {p.publisher}")


class SizeWorker(QThread):
    """Calcula o tamanho das pastas dos programas que não informam tamanho ao Windows."""
    sized = Signal(int, object)  # object: tamanhos passam de 2 GB (limite do int do Qt)

    def __init__(self, items):
        super().__init__()
        self.jobs = [(i, p.location) for i, p in enumerate(items) if p.size == 0 and p.location]
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        for row, path in self.jobs:
            if self._stop:
                return
            size = prog.folder_size(path, cancelled=lambda: self._stop)
            if size and not self._stop:
                self.sized.emit(row, size)


class ProgramsPage(BasePage):
    def __init__(self):
        super().__init__("programs")
        self.loading = False
        self.size_worker = None
        self.uninstalling = None  # programa cujo desinstalador está aberto
        self._uninstall_token = 0

        bar = QHBoxLayout()
        self.search = QLineEdit(clearButtonEnabled=True)
        self.kind = QComboBox()
        self.kind.setFixedWidth(250)
        self.refresh_btn = QPushButton()
        bar.addWidget(self.search, 1)
        bar.addWidget(self.kind)
        bar.addWidget(self.refresh_btn)
        self.body.addLayout(bar)
        self.body.addSpacing(8)

        # Aviso de recomendações
        self.banner = QFrame(objectName="banner")
        blay = QHBoxLayout(self.banner)
        blay.setContentsMargins(14, 10, 10, 10)
        self.banner_text = QLabel(wordWrap=True)
        self.banner_btn = QPushButton()
        self.banner_btn.clicked.connect(lambda: self.kind.setCurrentIndex(FILTERS.index("safe")))
        blay.addWidget(self.banner_text, 1)
        blay.addWidget(self.banner_btn)
        self.banner.hide()
        self.body.addWidget(self.banner)
        self.body.addSpacing(8)

        self.model, self.proxy = ProgramsModel(), ProgramsProxy()
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.setWordWrap(False)
        fixed_rows(self.table)
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(60)
        # Nome ocupa o espaço livre. As demais têm largura fixa, ajustada uma vez após carregar
        # (ajuste automático contínuo mede todas as linhas a cada mudança e trava a janela).
        for col, key in enumerate(COLUMNS):
            header.setSectionResizeMode(col, QHeaderView.Stretch if key == "name" else QHeaderView.Interactive)
        for key, width in (("advice", 140), ("publisher", 170), ("version", 110), ("size", 90),
                           ("installed", 105), ("source", 120)):
            header.resizeSection(COLUMNS.index(key), width)
        self.body.addWidget(self.table, 1)

        foot = QHBoxLayout()
        self.status = QLabel(objectName="muted", wordWrap=True)
        self.open_btn = QPushButton()
        self.uninstall_btn = QPushButton(objectName="primary")
        foot.addWidget(self.status, 1)
        self.stop_wait_btn = QPushButton()
        self.stop_wait_btn.setVisible(False)
        self.stop_wait_btn.clicked.connect(self._stop_waiting)
        foot.addWidget(self.stop_wait_btn)
        foot.addWidget(self.open_btn)
        foot.addWidget(self.uninstall_btn)
        self.body.addSpacing(8)
        self.body.addLayout(foot)

        self.search.textChanged.connect(lambda t: (self.proxy.set_filter(text=t), self._update_status()))
        self.kind.currentIndexChanged.connect(
            lambda: (self.proxy.set_filter(kind=self.kind.currentData()), self._update_status()))
        self.refresh_btn.clicked.connect(self.reload)
        self.uninstall_btn.clicked.connect(self._uninstall_selected)
        self.open_btn.clicked.connect(self._open_selected)
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)
        self.table.doubleClicked.connect(self._open_selected)
        self.table.customContextMenuRequested.connect(self._context_menu)

        self._retranslate()
        self._update_buttons()

    # ------------------------------------------------------------ carregamento

    def showEvent(self, event):
        super().showEvent(event)
        if not self.model.items and not self.loading:
            self.reload()

    def shutdown(self):
        """Chamado ao fechar o programa: interrompe o cálculo de tamanhos."""
        if self.size_worker:
            self.size_worker.stop()
            self.size_worker.wait(3000)

    def reload(self):
        if self.loading:
            return
        if self.size_worker:
            self.size_worker.stop()
        self.loading = True
        self.refresh_btn.setEnabled(False)
        self.status.setText(tr("prog.loading"))
        self.busy(True)
        run_async(prog.list_programs, on_done=self._loaded, on_error=self._load_failed)

    def _loaded(self, items):
        self.loading = False
        self.busy(False)
        self.refresh_btn.setEnabled(not self.uninstalling)
        self.model.set_items(items)
        self._update_status()
        self._update_buttons()
        worker = SizeWorker(items)
        # Ignora resultados de um cálculo antigo, caso a lista tenha sido recarregada
        worker.sized.connect(lambda row, size: worker is self.size_worker and self.model.set_size(row, size))
        worker.finished.connect(self._update_status)
        worker.finished.connect(lambda: self.busy(False))
        self.size_worker = worker
        self.busy(True)
        track(worker).start()
        self._update_status()

    def _load_failed(self, exc):
        self.loading = False
        self.busy(False)
        self.refresh_btn.setEnabled(True)
        self.status.setText(tr("prog.load_error", e=exc))

    # ------------------------------------------------------------ interface

    def retranslate(self):
        self.search.setPlaceholderText(tr("prog.search"))
        self.refresh_btn.setText(tr("prog.refresh"))
        self.open_btn.setText(tr("prog.open"))
        self.stop_wait_btn.setText(tr("prog.stop_wait"))
        self.stop_wait_btn.setToolTip(tr("prog.stop_wait.tip"))
        self.uninstall_btn.setText(tr("prog.uninstall"))
        self.banner_btn.setText(tr("prog.banner.show"))
        current = self.kind.currentData() or "all"
        self.kind.blockSignals(True)
        self.kind.clear()
        for k in FILTERS:
            self.kind.addItem(tr(f"prog.filter.{k}"), k)
        self.kind.setCurrentIndex(FILTERS.index(current))
        self.kind.blockSignals(False)
        self.model.headerDataChanged.emit(Qt.Horizontal, 0, len(COLUMNS) - 1)
        if self.model.items:
            self.model.dataChanged.emit(self.model.index(0, 0),
                                        self.model.index(len(self.model.items) - 1, len(COLUMNS) - 1))
        self._update_status()

    def _update_status(self):
        if self.loading or not hasattr(self, "proxy"):
            return
        shown = self.proxy.rowCount()
        total = sum(self.model.items[self.proxy.mapToSource(self.proxy.index(r, 0)).row()].size
                    for r in range(shown))
        text = tr("prog.count", n=shown, size=human_size(total))
        if self.size_worker and self.size_worker.isRunning():
            text += "  ·  " + tr("prog.sizing")
        if self.uninstalling:
            text = tr("prog.waiting", name=self.uninstalling.name) + "  " + tr("prog.waiting.hint")
        self.status.setText(text)
        counts = {level: 0 for level in ADVICE_ORDER}
        for p in self.model.items:
            counts[p.advice.level] += 1
        self.banner_text.setText(tr("prog.banner", safe=counts["safe"], opt=counts["optional"],
                                    keep=counts["keep"]))
        self.banner.setVisible(bool(self.model.items) and self.kind.currentData() not in ADVICE_ORDER)

    def selected(self) -> prog.Program | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self.model.items[self.proxy.mapToSource(rows[0]).row()]

    def _update_buttons(self):
        p = self.selected()
        self.uninstall_btn.setEnabled(bool(p and p.can_uninstall) and not self.uninstalling)
        self.open_btn.setEnabled(bool(p and p.location and os.path.isdir(p.location)))

    def _context_menu(self, pos):
        p = self.selected()
        if not p:
            return
        menu = QMenu(self)
        act_un = menu.addAction(tr("prog.uninstall"))
        act_un.setEnabled(p.can_uninstall and not self.uninstalling)
        act_open = menu.addAction(tr("prog.open"))
        act_open.setEnabled(bool(p.location and os.path.isdir(p.location)))
        act_copy = menu.addAction(tr("prog.copy"))
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_un:
            self._uninstall_selected()
        elif chosen == act_open:
            self._open_selected()
        elif chosen == act_copy:
            QApplication.clipboard().setText(p.name)

    def _open_selected(self, *_):
        p = self.selected()
        if p and p.location and os.path.isdir(p.location):
            QDesktopServices.openUrl(QUrl.fromLocalFile(p.location))

    # ------------------------------------------------------------ desinstalação

    def _uninstall_selected(self):
        p = self.selected()
        if not p or not p.can_uninstall or self.uninstalling:
            return
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Warning if p.sensitive else QMessageBox.Question)
        box.setText(tr("prog.confirm.title", name=p.name))
        details = [
            f"{tr('prog.col.publisher')}: {p.publisher or '—'}",
            f"{tr('prog.col.version')}: {p.version or '—'}",
            "",
            tr("prog.confirm.store") if p.kind == "store" else tr("prog.confirm.desktop"),
        ]
        details[2:2] = [f"{tr('prog.col.advice')}: {tr(f'prog.advice.{p.advice.level}')} — "
                        f"{p.advice.reason(i18n.lang)}", ""]
        if p.restarts_pc:
            details += ["", "⟳ " + tr("prog.confirm.restarts")]
        if p.sensitive:
            details += ["", "⚠ " + tr("prog.confirm.sensitive")]
        box.setInformativeText("\n".join(details))
        box.setDetailedText(tr("prog.confirm.cmd") + "\n" + prog.uninstall_preview(p))
        yes = box.addButton(tr("prog.uninstall"), QMessageBox.AcceptRole)
        box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(QMessageBox.NoButton)
        box.exec()
        if box.clickedButton() is not yes:
            return
        self._uninstall_token += 1
        token = self._uninstall_token
        self._set_uninstalling(p)
        run_async(prog.uninstall, p,
                  on_done=lambda _code: token == self._uninstall_token and self._check_removed(p, token),
                  on_error=lambda exc: token == self._uninstall_token and self._uninstall_failed(p, exc))

    def _check_removed(self, p, token):
        self.status.setText(tr("prog.checking"))
        run_async(prog.still_installed, p,
                  on_done=lambda still: token == self._uninstall_token and self._finish(p, still),
                  on_error=lambda exc: token == self._uninstall_token and self._finish(p, None))

    def _finish(self, p, still):
        self._set_uninstalling(None)
        if still is False:
            QMessageBox.information(self, APP_NAME, tr("prog.removed", name=p.name))
        elif still is True:
            QMessageBox.information(self, APP_NAME, tr("prog.not_removed", name=p.name))
        self.reload()

    def _uninstall_failed(self, p, exc):
        self._set_uninstalling(None)
        if isinstance(exc, Cancelled):
            QMessageBox.information(self, APP_NAME, tr("prog.uac_denied"))
        else:
            QMessageBox.warning(self, APP_NAME, tr("prog.failed", name=p.name, e=exc))

    def _stop_waiting(self):
        """O desinstalador continua por conta própria; o Performer só para de esperar por ele."""
        self._uninstall_token += 1
        self._set_uninstalling(None)
        self.reload()

    def _set_uninstalling(self, p):
        """Durante a desinstalação a lista continua usável; só as ações ficam bloqueadas."""
        was = self.uninstalling
        self.uninstalling = p
        if p and not was:
            self.busy(True)
        elif was and not p:
            self.busy(False)
        self.stop_wait_btn.setVisible(bool(p))
        self.refresh_btn.setEnabled(not p and not self.loading)
        self._update_buttons()
        self._update_status()

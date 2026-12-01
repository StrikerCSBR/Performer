"""Aba Programas: lista, busca, tamanhos e desinstalação (um ou vários de uma vez) com confirmação,
seguida da busca por restos — pastas, atalhos e registro que o desinstalador deixou para trás."""
import os
import time
import unicodedata

from PySide6.QtCore import (
    QAbstractTableModel, QFileInfo, QModelIndex, QSortFilterProxyModel, Qt, QThread, QUrl, Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QFileIconProvider, QFrame, QHBoxLayout, QHeaderView,
    QButtonGroup, QLabel, QLineEdit, QMenu, QMessageBox, QProgressBar, QPushButton, QTableView, QVBoxLayout,
    QWidget,
)

from performer import APP_NAME
from performer.core import leftovers as lo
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


def pkey(p: prog.Program) -> tuple:
    return p.kind, p.name, p.version, p.package


def removable(p: prog.Program) -> bool:
    return p.can_uninstall or p.broken


class FilterChips(QWidget):
    """Filtros como botões visíveis (no lugar de uma caixa de seleção): um clique e pronto."""
    currentIndexChanged = Signal(int)

    def __init__(self, keys):
        super().__init__()
        self.keys = list(keys)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for i, _ in enumerate(self.keys):
            b = QPushButton(objectName="chip", checkable=True)
            self.group.addButton(b, i)
            lay.addWidget(b)
        lay.addStretch(1)
        self.group.button(0).setChecked(True)
        self.group.idClicked.connect(self.currentIndexChanged.emit)

    def currentIndex(self) -> int:
        return max(0, self.group.checkedId())

    def currentData(self):
        return self.keys[self.currentIndex()]

    def setCurrentIndex(self, i: int):
        if i != self.currentIndex():
            self.group.button(i).setChecked(True)
            self.currentIndexChanged.emit(i)

    def set_labels(self, labels):
        for i, text in enumerate(labels):
            self.group.button(i).setText(text)


class ProgramsModel(QAbstractTableModel):
    checked_changed = Signal()

    def __init__(self):
        super().__init__()
        self.items: list[prog.Program] = []
        self.checked: set[tuple] = set()  # marcados para desinstalar (sobrevivem ao "Atualizar")
        self._icons: dict[str, QIcon] = {}
        self._provider = QFileIconProvider()

    def set_items(self, items):
        self.beginResetModel()
        self.items = items
        self.checked &= {pkey(p) for p in items if removable(p)}
        self.endResetModel()
        self.checked_changed.emit()

    def checked_items(self) -> list[prog.Program]:
        return [p for p in self.items if pkey(p) in self.checked]

    def set_checked(self, programs, on: bool):
        for p in programs:
            if not removable(p):
                continue
            (self.checked.add if on else self.checked.discard)(pkey(p))
        if self.items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.items) - 1, 0), [Qt.CheckStateRole])
        self.checked_changed.emit()

    def flags(self, index):
        f = super().flags(index)
        if index.isValid() and index.column() == 0 and removable(self.items[index.row()]):
            f |= Qt.ItemIsUserCheckable
        return f

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.CheckStateRole or not index.isValid() or index.column() != 0:
            return False
        p = self.items[index.row()]
        if not removable(p):
            return False
        on = Qt.CheckState(value) == Qt.Checked
        (self.checked.add if on else self.checked.discard)(pkey(p))
        self.dataChanged.emit(index, index, [Qt.CheckStateRole])
        self.checked_changed.emit()
        return True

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
        if role == Qt.CheckStateRole and col == "name" and removable(p):
            return Qt.Checked if pkey(p) in self.checked else Qt.Unchecked
        if role == Qt.DecorationRole and col == "name":
            return self._icon(p)
        if role == Qt.ToolTipRole and col == "name":
            extra = f"\n\n🧹 {tr('prog.broken.tip')}" if p.broken else ""
            return f"{p.location or p.name}\n\n{advice.reason(i18n.lang)}{extra}"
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


class BatchWorker(QThread):
    """Desinstala uma fila de programas, um de cada vez (o Windows não roda dois instaladores juntos)."""
    item_started = Signal(int)
    item_done = Signal(int, str, str)  # índice, resultado, detalhe

    def __init__(self, items: list[prog.Program], quick: bool):
        super().__init__()
        self.items, self.quick = items, quick
        self._skip = self._stop = self._abort = False

    def skip_current(self):
        self._skip = True

    def stop_after_current(self):
        self._stop = True

    def abort(self):
        self._abort = self._stop = True

    def _cancelled(self) -> bool:
        return self._skip or self._abort

    def run(self):
        for i, p in enumerate(self.items):
            if self._stop:
                break
            self._skip = False
            self.item_started.emit(i)
            if p.broken:  # desinstalador sumiu: só sobra limpar os restos
                self.item_done.emit(i, "broken", "")
                continue
            since = time.time()
            try:
                prog.uninstall(p, quick=self.quick and p.can_quick, cancelled=self._cancelled)
            except Cancelled:
                self.item_done.emit(i, "uac", "")
                continue
            except Exception as exc:  # noqa: BLE001 — qualquer falha vira uma linha do resumo
                self.item_done.emit(i, "error", str(exc))
                continue
            removed = prog.wait_removed(p, since, cancelled=self._cancelled)
            self.item_done.emit(i, "removed" if removed else ("skipped" if removed is None else "kept"), "")


def _scan_leftovers(candidates):
    return lo.scan(candidates, prog.list_programs())


RESULT_ICON = {"removed": "✔", "kept": "✖", "skipped": "⏭", "uac": "🛡", "error": "⚠", "broken": "🧹"}


class ProgramsPage(BasePage):
    def __init__(self):
        super().__init__("programs")
        self.loading = False
        self.size_worker = None
        self.batch: BatchWorker | None = None  # fila de desinstalação em andamento
        self.batch_results: dict[int, tuple[str, str]] = {}
        self.batch_scan = True
        self.cleaning = False  # buscando ou removendo restos

        bar = QHBoxLayout()
        self.search = QLineEdit(clearButtonEnabled=True)
        self.kind = FilterChips(FILTERS)
        self.refresh_btn = QPushButton()
        bar.addWidget(self.search, 1)
        bar.addWidget(self.refresh_btn)
        self.body.addLayout(bar)
        self.body.addSpacing(8)
        self.body.addWidget(self.kind)
        self.body.addSpacing(8)

        # Aviso de recomendações
        self.banner = QFrame(objectName="banner")
        blay = QHBoxLayout(self.banner)
        blay.setContentsMargins(14, 10, 10, 10)
        self.banner_text = QLabel(wordWrap=True)
        self.banner_btn = QPushButton()
        self.banner_btn.clicked.connect(self._banner_action)
        blay.addWidget(self.banner_text, 1)
        blay.addWidget(self.banner_btn)
        self.banner.hide()
        self.body.addWidget(self.banner)

        # Andamento da fila de desinstalação
        self.progress = QFrame(objectName="banner")
        play = QVBoxLayout(self.progress)
        play.setContentsMargins(14, 10, 10, 10)
        prow = QHBoxLayout()
        self.progress_text = QLabel(wordWrap=True)
        self.skip_btn, self.stop_btn = QPushButton(), QPushButton()
        self.skip_btn.clicked.connect(lambda: self.batch and self.batch.skip_current())
        self.stop_btn.clicked.connect(self._stop_batch)
        prow.addWidget(self.progress_text, 1)
        prow.addWidget(self.skip_btn)
        prow.addWidget(self.stop_btn)
        self.progress_bar = QProgressBar(textVisible=False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setObjectName("busyBar")
        self.progress_hint = QLabel(objectName="muted", wordWrap=True)
        play.addLayout(prow)
        play.addWidget(self.progress_bar)
        play.addWidget(self.progress_hint)
        self.progress.hide()
        self.body.addWidget(self.progress)
        self.body.addSpacing(8)

        self.model, self.proxy = ProgramsModel(), ProgramsProxy()
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)  # Ctrl/Shift para vários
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
        self.mark_btn = QPushButton()
        self.clear_btn = QPushButton()
        self.open_btn = QPushButton()
        self.uninstall_btn = QPushButton(objectName="primary")
        foot.addWidget(self.status, 1)
        foot.addWidget(self.mark_btn)
        foot.addWidget(self.clear_btn)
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
        self.mark_btn.clicked.connect(lambda: self.model.set_checked(self.visible_items(), True))
        self.clear_btn.clicked.connect(lambda: self.model.set_checked(self.model.items, False))
        self.model.checked_changed.connect(self._update_buttons)
        self.model.checked_changed.connect(self._update_status)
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
        """Chamado ao fechar o programa: interrompe o cálculo de tamanhos e a fila."""
        if self.size_worker:
            self.size_worker.stop()
            self.size_worker.wait(3000)
        if self.batch:
            self.batch.abort()  # os desinstaladores abertos continuam; o Performer só para de esperar
            self.batch.wait(3000)

    def is_working(self) -> bool:
        return bool(self.batch) or self.cleaning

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
        self.refresh_btn.setEnabled(not self.batch)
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
        self.mark_btn.setText(tr("prog.mark_visible"))
        self.mark_btn.setToolTip(tr("prog.mark_visible.tip"))
        self.clear_btn.setText(tr("prog.clear_marks"))
        self.skip_btn.setText(tr("prog.batch.skip"))
        self.skip_btn.setToolTip(tr("prog.batch.skip.tip"))
        self.stop_btn.setText(tr("prog.batch.stop"))
        self.stop_btn.setToolTip(tr("prog.batch.stop.tip"))
        self.progress_hint.setText(tr("prog.waiting.hint"))
        self.kind.set_labels([tr(f"prog.filter.{k}") for k in FILTERS])
        self.model.headerDataChanged.emit(Qt.Horizontal, 0, len(COLUMNS) - 1)
        if self.model.items:
            self.model.dataChanged.emit(self.model.index(0, 0),
                                        self.model.index(len(self.model.items) - 1, len(COLUMNS) - 1))
        self._update_status()
        self._update_buttons()

    def _update_status(self):
        if self.loading or not hasattr(self, "proxy"):
            return
        shown = self.proxy.rowCount()
        total = sum(self.model.items[self.proxy.mapToSource(self.proxy.index(r, 0)).row()].size
                    for r in range(shown))
        text = tr("prog.count", n=shown, size=human_size(total))
        marked = self.model.checked_items()
        if marked:
            text += "  ·  " + tr("prog.marked", n=len(marked), size=human_size(sum(p.size for p in marked)))
        if self.size_worker and self.size_worker.isRunning():
            text += "  ·  " + tr("prog.sizing")
        if self.cleaning:
            text = tr("prog.left.scanning")
        self.status.setText(text)
        counts = {level: 0 for level in ADVICE_ORDER}
        for p in self.model.items:
            counts[p.advice.level] += 1
        self.banner_text.setText(tr("prog.banner", safe=counts["safe"], opt=counts["optional"],
                                    keep=counts["keep"]))
        self.banner_counts = counts
        self.banner_btn.setText(tr("prog.banner.mark", n=counts["safe"]) if counts["safe"]
                                else tr("prog.banner.see_opt", n=counts["optional"]))
        self.banner_btn.setVisible(bool(counts["safe"] or counts["optional"]))
        self.banner.setVisible(bool(self.model.items) and self.kind.currentData() not in ADVICE_ORDER
                               and not self.batch)

    def show_filter(self, kind: str):
        """Abre a lista já filtrada (usado pelo Início)."""
        if kind in FILTERS:
            self.kind.setCurrentIndex(FILTERS.index(kind))

    def _banner_action(self):
        counts = getattr(self, "banner_counts", {})
        if counts.get("safe"):
            self.show_filter("safe")
            self.model.set_checked([p for p in self.model.items if p.advice.level == "safe"], True)
        else:
            self.show_filter("optional")

    def selected_items(self) -> list[prog.Program]:
        rows = self.table.selectionModel().selectedRows()
        return [self.model.items[self.proxy.mapToSource(r).row()] for r in rows]

    def selected(self) -> prog.Program | None:
        items = self.selected_items()
        return items[0] if len(items) == 1 else None

    def visible_items(self) -> list[prog.Program]:
        return [self.model.items[self.proxy.mapToSource(self.proxy.index(r, 0)).row()]
                for r in range(self.proxy.rowCount())]

    def targets(self) -> list[prog.Program]:
        """Os marcados; sem marcados, os selecionados na lista."""
        items = self.model.checked_items() or self.selected_items()
        return [p for p in items if removable(p)]

    def _update_buttons(self):
        busy = bool(self.batch) or self.cleaning
        n = len(self.targets())
        self.uninstall_btn.setEnabled(n > 0 and not busy)
        self.uninstall_btn.setText(tr("prog.uninstall") + (f" ({n})" if n > 1 else ""))
        self.clear_btn.setVisible(bool(self.model.checked))
        self.mark_btn.setEnabled(not busy)
        p = self.selected()
        self.open_btn.setEnabled(bool(p and p.location and os.path.isdir(p.location)))
        self.refresh_btn.setEnabled(not busy and not self.loading)

    def _context_menu(self, pos):
        items = self.selected_items()
        if not items:
            return
        busy = bool(self.batch) or self.cleaning
        menu = QMenu(self)
        n = len([p for p in items if removable(p)])
        act_un = menu.addAction(tr("prog.uninstall") + (f" ({n})" if n > 1 else ""))
        act_un.setEnabled(n > 0 and not busy)
        any_unmarked = any(pkey(p) not in self.model.checked for p in items if removable(p))
        act_mark = menu.addAction(tr("prog.mark") if any_unmarked else tr("prog.unmark"))
        act_mark.setEnabled(n > 0)
        menu.addSeparator()
        p = items[0]
        act_open = menu.addAction(tr("prog.open"))
        act_open.setEnabled(len(items) == 1 and bool(p.location and os.path.isdir(p.location)))
        act_copy = menu.addAction(tr("prog.copy"))
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_un:
            self._start_batch([q for q in items if removable(q)])
        elif chosen == act_mark:
            self.model.set_checked(items, any_unmarked)
        elif chosen == act_open:
            self._open_selected()
        elif chosen == act_copy:
            QApplication.clipboard().setText("\n".join(q.name for q in items))

    def _open_selected(self, *_):
        p = self.selected()
        if p and p.location and os.path.isdir(p.location):
            QDesktopServices.openUrl(QUrl.fromLocalFile(p.location))

    # ------------------------------------------------------------ desinstalação em lote

    def _uninstall_selected(self):
        self._start_batch(self.targets())

    def _start_batch(self, items):
        if not items or self.batch or self.cleaning:
            return
        from performer.ui.uninstall_dialogs import ConfirmUninstallDialog
        dlg = ConfirmUninstallDialog(self, items)
        accepted = dlg.exec()
        if dlg.elevate_wanted:
            self.window()._elevate()
            return
        if not accepted:
            return
        self.batch_results = {}
        self.batch_scan = dlg.scan.isChecked()
        worker = BatchWorker(dlg.items, dlg.quick.isChecked() and dlg.quick.isEnabled())
        worker.item_started.connect(self._item_started)
        worker.item_done.connect(self._item_done)
        worker.finished.connect(self._batch_finished)
        self.batch = worker
        self.progress_bar.setRange(0, len(dlg.items))
        self.progress_bar.setValue(0)
        self.progress.show()
        self.skip_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
        self.busy(True)
        self._update_buttons()
        self._update_status()
        track(worker).start()

    def _item_started(self, i):
        b = self.batch
        if not b:
            return
        p = b.items[i]
        key = "prog.batch.now.broken" if p.broken else "prog.batch.now"
        self.progress_text.setText(tr(key, i=i + 1, n=len(b.items), name=p.name))
        self.skip_btn.setEnabled(not p.broken)

    def _item_done(self, i, result, detail):
        self.batch_results[i] = (result, detail)
        self.progress_bar.setValue(len(self.batch_results))
        if self.batch and result in ("removed", "broken"):
            self.model.set_checked([self.batch.items[i]], False)

    def _stop_batch(self):
        if self.batch:
            self.batch.stop_after_current()
            self.stop_btn.setEnabled(False)
            self.progress_text.setText(self.progress_text.text() + "  ·  " + tr("prog.batch.stopping"))

    def _batch_finished(self):
        worker, self.batch = self.batch, None
        self.progress.hide()
        self.busy(False)
        items = worker.items if worker else []
        self.batch_items = items
        candidates = [items[i] for i, (r, _) in self.batch_results.items()
                      if r in ("removed", "broken") and items[i].kind == "desktop"]
        if self.batch_scan and candidates:
            self.cleaning = True
            self.busy(True)
            self._update_status()
            self._update_buttons()
            run_async(_scan_leftovers, candidates, on_done=self._leftovers_found,
                      on_error=lambda exc: self._leftovers_found([], error=str(exc)))
        else:
            self._show_results()

    def _leftovers_found(self, found, error=""):
        self.busy(False)
        self.cleaning = False
        self._update_buttons()
        if error or not found:
            self._show_results(tr("prog.left.error", e=error) if error else tr("prog.left.none_found"))
            return
        from performer.ui.uninstall_dialogs import LeftoversDialog
        dlg = LeftoversDialog(self, found)
        if dlg.exec() and dlg.chosen():
            self.cleaning = True
            self.busy(True)
            self._update_status()
            self._update_buttons()
            run_async(lo.remove, dlg.chosen(), on_done=self._leftovers_removed,
                      on_error=lambda exc: self._leftovers_removed(([], [], None), error=str(exc)))
        else:
            self._show_results(tr("prog.left.kept", n=len(found)))

    def _leftovers_removed(self, outcome, error=""):
        self.busy(False)
        self.cleaning = False
        self._update_buttons()
        done, failed, backup = outcome
        lines = [tr("prog.left.removed", n=len(done), size=human_size(sum(i.size for i in done)))]
        for item, why in failed:
            lines.append(f"   ✖ {item.path} — {why}")
        if error:
            lines.append(tr("prog.left.error", e=error))
        if done:
            lines.append(tr("prog.left.recycle"))
        if backup and any(i.kind == "registry" for i in done):
            lines.append(tr("prog.left.backup", path=str(backup)))
        self._show_results("\n".join(lines))

    def _show_results(self, extra: str = ""):
        from performer.ui.uninstall_dialogs import ResultsDialog
        items = getattr(self, "batch_items", [])
        lines = []
        for i, p in enumerate(items):
            result, detail = self.batch_results.get(i, ("notrun", ""))
            text = tr(f"prog.result.{result}", e=detail)
            lines.append(f"{RESULT_ICON.get(result, '·')}  {p.name} — {text}")
        if lines:
            ResultsDialog(self, lines, extra).exec()
        elif extra:
            QMessageBox.information(self, APP_NAME, extra)
        self.batch_results = {}
        self.reload()
